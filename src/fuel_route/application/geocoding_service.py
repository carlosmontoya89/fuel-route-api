from __future__ import annotations

import logging

from fuel_route.application.route_service import geocode_query
from fuel_route.models import FuelStation


logger = logging.getLogger(__name__)


def build_geocode_queries(station):
    full = ", ".join(
        [
            part
            for part in [
                station.name,
                station.address_line_1,
                station.address_line_2,
                station.city,
                station.state,
                station.postal_code,
                station.country_code,
            ]
            if part
        ]
    )
    city_state = ", ".join([part for part in [station.city, station.state, station.country_code] if part])
    return [
        (full, False),
        (", ".join([part for part in [station.address_line_1, station.city, station.state, station.postal_code, station.country_code] if part]), True),
        (city_state, True),
    ]


def geocode_station(station) -> bool:
    attempted_queries: list[str] = []
    last_exception: Exception | None = None
    for query, approximate in build_geocode_queries(station):
        if not query:
            continue
        attempted_queries.append(query)
        try:
            point, meta = geocode_query(query)
        except Exception as exc:
            last_exception = exc
            continue
        station.location = point
        station.latitude = point.y
        station.longitude = point.x
        station.geocode_status = "approximate" if approximate else "success"
        station.geocode_provider = meta["provider"]
        station.geocode_confidence = meta.get("confidence")
        station.is_active = True
        station.save(
            update_fields=[
                "location",
                "latitude",
                "longitude",
                "geocode_status",
                "geocode_provider",
                "geocode_confidence",
                "is_active",
                "updated_at",
            ]
        )
        return True

    station.geocode_status = "failed"
    station.is_active = False
    station.save(update_fields=["geocode_status", "is_active", "updated_at"])
    logger.error(
        "Unable to geocode station %s",
        station.opis_id,
        extra={
            "station_opis_id": station.opis_id,
            "attempted_queries": attempted_queries,
        },
        exc_info=(
            last_exception.__class__,
            last_exception,
            last_exception.__traceback__,
        )
        if last_exception is not None
        else None,
    )
    return False


def geocode_pending_stations(*, limit: int | None = None, retry_failed: bool = False) -> dict[str, int]:
    stations = FuelStation.objects.filter(is_active=True)
    if not retry_failed:
        stations = stations.exclude(geocode_status="failed")
    stations = stations.filter(location__isnull=True)
    if limit is not None:
        stations = stations[:limit]

    processed = successful = failed = 0
    for station in stations:
        processed += 1
        if geocode_station(station):
            successful += 1
        else:
            failed += 1

    logger.info(
        "geocode_batch_finished",
        extra={
            "event": "geocode_batch_finished",
            "processed": processed,
            "successful": successful,
            "failed": failed,
            "retry_failed": retry_failed,
        },
    )
    return {
        "processed": processed,
        "successful": successful,
        "failed": failed,
    }
