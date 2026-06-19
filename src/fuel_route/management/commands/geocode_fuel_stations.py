from django.core.management.base import BaseCommand

from fuel_route.models import FuelStation
from fuel_route.application.route_service import geocode_query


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


class Command(BaseCommand):
    help = "Geocode missing stations using OpenRouteService."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=None)
        parser.add_argument("--retry-failed", action="store_true")

    def handle(self, *args, **options):
        stations = FuelStation.objects.filter(is_active=True)
        if not options["retry_failed"]:
            stations = stations.exclude(geocode_status="failed")
        stations = stations.filter(location__isnull=True)
        if options["limit"] is not None:
            stations = stations[: options["limit"]]

        processed = 0
        for station in stations:
            geocoded = False
            try:
                for query, approximate in build_geocode_queries(station):
                    if not query:
                        continue
                    try:
                        point, meta = geocode_query(query)
                        geocoded = True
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
                        break
                    except Exception:
                        continue
                if not geocoded:
                    raise LookupError(f"Unable to geocode station {station.opis_id}")
            except Exception as exc:
                station.geocode_status = "failed"
                station.is_active = False
                station.save(update_fields=["geocode_status", "is_active", "updated_at"])
                self.stderr.write(f"{station.opis_id}: {exc}")
            processed += 1
        self.stdout.write(self.style.SUCCESS(f"processed={processed}"))
