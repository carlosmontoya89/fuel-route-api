from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from pyproj import Transformer
from shapely.geometry import LineString, Point as ShapelyPoint
from shapely.ops import transform as shapely_transform


WEB_MERCATOR = "EPSG:3857"
WGS84 = "EPSG:4326"
METERS_PER_MILE = 1609.344


@dataclass(frozen=True)
class ProjectedRoutePoint:
    mile_marker: float
    distance_from_route_miles: float


def project_geometry(geometry, src_crs: str = WGS84, dst_crs: str = WEB_MERCATOR):
    transformer = Transformer.from_crs(src_crs, dst_crs, always_xy=True)
    return shapely_transform(transformer.transform, geometry)


def meters_to_miles(meters: float) -> float:
    return meters / METERS_PER_MILE


def route_mile_marker(route: LineString, station: Point) -> ProjectedRoutePoint:
    if not hasattr(station, "is_empty"):
        station = ShapelyPoint(station.x, station.y)
    projected_route = project_geometry(route)
    projected_station = project_geometry(station)
    projected_distance = projected_route.project(projected_station)
    point_on_route = projected_route.interpolate(projected_distance)
    mile_marker = meters_to_miles(projected_distance)
    distance_miles = meters_to_miles(projected_station.distance(point_on_route))
    return ProjectedRoutePoint(mile_marker=mile_marker, distance_from_route_miles=distance_miles)


def shapely_line_from_coords(coords: Iterable[tuple[float, float]]) -> LineString:
    return LineString([(lon, lat) for lon, lat in coords])

