from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.contrib.gis.geos import LineString, Point
from django.db import transaction
from rest_framework.exceptions import APIException

from fuel_route.domain.cache_keys import location_cache_key, normalize_text, route_cache_key
from fuel_route.domain.optimizer import greedy_fuel_plan
from fuel_route.domain.station_matching import MatchedStation, match_stations_along_route
from fuel_route.infrastructure.ors import OpenRouteServiceError, OpenRouteServiceGeocoder, OpenRouteServiceRouter
from fuel_route.models import FuelRouteResult, FuelRouteStop, FuelStation, LocationCache, RouteCache


logger = logging.getLogger(__name__)


class FuelRoutePlanningError(APIException):
    status_code = 422
    default_detail = "The route cannot be completed within the available range."
    default_code = "route_not_feasible"


class FuelRouteUpstreamError(APIException):
    status_code = 502
    default_detail = "OpenRouteService request failed while building the route."
    default_code = "upstream_unavailable"

    def __init__(
        self,
        detail=None,
        *,
        provider_status: int | None = None,
        provider_message: str | None = None,
        operation: str | None = None,
        error_code: str | None = None,
        retryable: bool | None = None,
    ):
        super().__init__(detail)
        self.provider_status = provider_status
        self.provider_message = provider_message
        self.operation = operation
        self.error_code = error_code
        self.retryable = retryable


class FuelRouteQuotaExceededError(FuelRouteUpstreamError):
    status_code = 503
    default_detail = "OpenRouteService quota exceeded while geocoding."
    default_code = "quota_exceeded"


class FuelRouteAuthenticationError(FuelRouteUpstreamError):
    default_detail = "OpenRouteService authentication failed while geocoding."
    default_code = "authentication_failed"


class FuelRouteTimeoutError(FuelRouteUpstreamError):
    status_code = 504
    default_detail = "OpenRouteService request timed out while geocoding."
    default_code = "timeout"


def _raise_external_service_error(exc: OpenRouteServiceError) -> None:
    exception_map = {
        "quota_exceeded": FuelRouteQuotaExceededError,
        "rate_limited": FuelRouteQuotaExceededError,
        "authentication_failed": FuelRouteAuthenticationError,
        "timeout": FuelRouteTimeoutError,
    }
    exception_cls = exception_map.get(exc.error_code, FuelRouteUpstreamError)
    raise exception_cls(
        exc.detail,
        provider_status=exc.provider_status,
        provider_message=exc.provider_message,
        operation=exc.operation,
        error_code=exc.error_code,
        retryable=exc.retryable,
    ) from exc


def geocoder() -> OpenRouteServiceGeocoder:
    return OpenRouteServiceGeocoder(api_key=settings.ORS_API_KEY, base_url=settings.ORS_BASE_URL)


def router() -> OpenRouteServiceRouter:
    return OpenRouteServiceRouter(api_key=settings.ORS_API_KEY, base_url=settings.ORS_BASE_URL)


def build_optimizer_station_payloads(stations: list[MatchedStation]) -> list[dict[str, Any]]:
    return [
        {
            "station_id": station.station_id,
            "mile_marker": station.mile_marker,
            "price": Decimal(str(station.price)),
        }
        for station in stations
    ]


def build_route_input_payload(
    *,
    start: str,
    finish: str,
    mpg: Decimal,
    max_range_miles: Decimal,
    route_profile: str,
) -> dict[str, str]:
    return {
        "start": start,
        "finish": finish,
        "mpg": str(mpg),
        "max_range_miles": str(max_range_miles),
        "route_profile": route_profile,
    }


def build_route_metadata(
    *,
    start_meta: dict[str, Any],
    finish_meta: dict[str, Any],
    candidate_station_count: int,
    route_profile: str,
    exhausted_range: bool,
) -> dict[str, Any]:
    return {
        "start_geocode": start_meta,
        "finish_geocode": finish_meta,
        "candidate_station_count": candidate_station_count,
        "optimizer": {"exhausted_range": exhausted_range},
        "route_profile": route_profile,
    }


def geocode_query(query: str) -> tuple[Point, dict[str, Any]]:
    normalized_query = normalize_text(query)
    if not normalized_query:
        raise ValueError("Geocode query cannot be blank")

    key = location_cache_key(query, "openrouteservice")
    cached = LocationCache.objects.filter(query_hash=key).first()
    if cached:
        logger.info(
            "geocode_cache_hit",
            extra={"event": "geocode_cache_hit", "query_hash": key, "provider": cached.provider},
        )
        return cached.location, {"provider": cached.provider, "cached": True, "confidence": cached.confidence}

    result = geocoder().geocode(query)
    LocationCache.objects.update_or_create(
        query_hash=key,
        defaults={
            "normalized_query": normalized_query,
            "provider": result.provider,
            "latitude": result.latitude,
            "longitude": result.longitude,
            "location": result.point,
            "confidence": result.confidence,
            "raw_response": result.raw_response,
            "status": result.status,
        },
    )
    logger.info("geocode_cache_miss", extra={"event": "geocode_cache_miss", "query_hash": key, "provider": result.provider})
    return result.point, {"provider": result.provider, "cached": False, "confidence": result.confidence}


def _get_route_cache_key(start_point: Point, finish_point: Point, route_profile: str) -> str:
    return route_cache_key(
        {"lat": start_point.y, "lon": start_point.x},
        {"lat": finish_point.y, "lon": finish_point.x},
        {"profile": route_profile},
    )


def get_or_create_route_cache(
    start_point: Point,
    finish_point: Point,
    start_label: str,
    finish_label: str,
    *,
    route_profile: str = "driving-car",
) -> RouteCache:
    key = _get_route_cache_key(start_point, finish_point, route_profile)
    route_cache = RouteCache.objects.filter(cache_key=key).first()
    if route_cache:
        logger.info(
            "route_cache_hit",
            extra={"event": "route_cache_hit", "cache_key": key, "route_profile": route_profile},
        )
        return route_cache

    route_result = router().route((start_point.x, start_point.y), (finish_point.x, finish_point.y), profile=route_profile)
    route_line = LineString(*route_result.geometry)
    route_cache = RouteCache.objects.create(
        cache_key=key,
        start_label=start_label,
        finish_label=finish_label,
        start_location=start_point,
        finish_location=finish_point,
        route_geometry=route_line,
        route_geojson=route_result.geojson,
        distance_miles=route_result.distance_miles,
        duration_seconds=route_result.duration_seconds,
        provider=route_result.provider,
        raw_response=route_result.raw_response,
    )
    logger.info(
        "route_generated",
        extra={"event": "route_generated", "cache_key": key, "route_profile": route_profile, "provider": route_result.provider},
    )
    return route_cache


def _stations_by_public_id(public_ids: list[str]) -> dict[str, FuelStation]:
    if not public_ids:
        return {}
    stations = FuelStation.objects.filter(public_id__in=public_ids)
    return {str(station.public_id): station for station in stations}


def _persist_route_stops(result: FuelRouteResult, plan) -> None:
    station_map = _stations_by_public_id([stop.station_id for stop in plan.stops])
    for index, stop in enumerate(plan.stops, start=1):
        station = station_map.get(stop.station_id)
        if station is None:
            continue
        FuelRouteStop.objects.create(
            result=result,
            station=station,
            stop_order=index,
            mile_marker=stop.mile_marker,
            gallons_purchased=stop.gallons_purchased,
            fuel_price_per_gallon=stop.fuel_price_per_gallon,
            stop_cost=stop.stop_cost,
            location=station.location,
        )


def _create_route_result(
    *,
    route_cache: RouteCache,
    start: str,
    finish: str,
    mpg: Decimal,
    max_range_miles: Decimal,
    route_profile: str,
    plan,
    metadata: dict[str, Any],
) -> FuelRouteResult:
    with transaction.atomic():
        result = FuelRouteResult.objects.create(
            route_cache=route_cache,
            start_text=start,
            finish_text=finish,
            total_distance_miles=route_cache.distance_miles,
            total_fuel_cost=plan.total_fuel_cost,
            fuel_stops_count=len(plan.stops),
            input_payload=build_route_input_payload(
                start=start,
                finish=finish,
                mpg=mpg,
                max_range_miles=max_range_miles,
                route_profile=route_profile,
            ),
            metadata=metadata,
            route_geojson=route_cache.route_geojson,
        )
        _persist_route_stops(result, plan)
    return result


def build_route_result(
    *,
    start: str,
    finish: str,
    mpg: Decimal,
    max_range_miles: Decimal,
    route_profile: str = "driving-car",
) -> FuelRouteResult:
    try:
        start_point, start_meta = geocode_query(start)
        finish_point, finish_meta = geocode_query(finish)
        route_cache = get_or_create_route_cache(start_point, finish_point, start, finish, route_profile=route_profile)
    except OpenRouteServiceError as exc:
        _raise_external_service_error(exc)
    except (RuntimeError, LookupError) as exc:
        raise FuelRouteUpstreamError(str(exc)) from exc

    route_line = route_cache.route_geometry
    stations = match_stations_along_route(FuelStation.objects.all(), route_line, corridor_miles=25.0)
    plan = greedy_fuel_plan(
        total_distance_miles=route_cache.distance_miles,
        mpg=float(mpg),
        max_range_miles=float(max_range_miles),
        start_price=Decimal("0.00"),
        stations=build_optimizer_station_payloads(stations),
    )
    if plan.exhausted_range:
        raise FuelRoutePlanningError("Route cannot be completed within the available range")
    metadata = build_route_metadata(
        start_meta=start_meta,
        finish_meta=finish_meta,
        candidate_station_count=len(stations),
        route_profile=route_profile,
        exhausted_range=plan.exhausted_range,
    )
    result = _create_route_result(
        route_cache=route_cache,
        start=start,
        finish=finish,
        mpg=mpg,
        max_range_miles=max_range_miles,
        route_profile=route_profile,
        plan=plan,
        metadata=metadata,
    )
    logger.info(
        "fuel_route_result_created",
        extra={
            "event": "fuel_route_result_created",
            "result_id": str(getattr(result, "public_id", "")),
            "route_profile": route_profile,
            "candidate_station_count": len(stations),
            "fuel_stops_count": len(plan.stops),
            "exhausted_range": plan.exhausted_range,
        },
    )
    return result
