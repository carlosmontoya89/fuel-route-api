from __future__ import annotations

from dataclasses import dataclass

from django.contrib.gis.measure import D
from django.contrib.gis.geos import LineString, Point

from fuel_route.domain.geometry import route_mile_marker, shapely_line_from_coords


@dataclass(frozen=True)
class MatchedStation:
    station_id: str
    mile_marker: float
    distance_from_route_miles: float
    price: float


def _match_station(station, shapely_route: LineString, corridor_miles: float) -> MatchedStation | None:
    if station.location is None or station.fuel_price_per_gallon in (None, ""):
        return None
    try:
        projection = route_mile_marker(shapely_route, Point(station.location.x, station.location.y))
        price = float(station.fuel_price_per_gallon)
    except (TypeError, ValueError, AttributeError):
        return None
    if projection.distance_from_route_miles > corridor_miles:
        return None
    return MatchedStation(
        station_id=str(station.public_id),
        mile_marker=projection.mile_marker,
        distance_from_route_miles=projection.distance_from_route_miles,
        price=price,
    )


def match_stations_along_route(queryset, route: LineString, corridor_miles: float = 25.0) -> list[MatchedStation]:
    candidates = queryset.filter(
        location__isnull=False,
        is_active=True,
        geocode_status__in=["success", "approximate"],
        location__distance_lte=(route, D(mi=corridor_miles)),
    )
    shapely_route = shapely_line_from_coords(route.coords)
    matches = [_match_station(station, shapely_route, corridor_miles) for station in candidates]
    return sorted([match for match in matches if match is not None], key=lambda item: item.mile_marker)

