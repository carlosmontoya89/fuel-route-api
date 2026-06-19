from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from uuid import uuid4

from django.contrib.gis.geos import LineString, Point

from fuel_route.domain.station_matching import match_stations_along_route


@dataclass
class FakeStation:
    public_id: object
    fuel_price_per_gallon: float
    location: Point | None
    is_active: bool = True
    geocode_status: str = "success"


class FakeQuerySet:
    def __init__(self, stations):
        self._stations = list(stations)
        self.filters = []

    def filter(self, **kwargs):
        self.filters.append(kwargs)
        return self._stations


def test_match_stations_along_route_filters_and_sorts_candidates():
    route = LineString((0, 0), (1, 0), srid=4326)
    stations = [
        FakeStation(public_id=uuid4(), fuel_price_per_gallon=3.99, location=Point(0.75, 0.02, srid=4326)),
        FakeStation(public_id=uuid4(), fuel_price_per_gallon=4.25, location=Point(0.25, 0.0, srid=4326)),
        FakeStation(public_id=uuid4(), fuel_price_per_gallon=4.75, location=Point(0.5, 0.8, srid=4326)),
    ]
    queryset = FakeQuerySet(stations)

    matches = match_stations_along_route(queryset, route, corridor_miles=25.0)

    assert len(matches) == 2
    assert [match.mile_marker for match in matches] == sorted(match.mile_marker for match in matches)
    assert matches[0].price == 4.25
    assert matches[1].price == 3.99
    assert queryset.filters[0]["is_active"] is True
    assert queryset.filters[0]["geocode_status__in"] == ["success", "approximate"]


def test_match_stations_along_route_skips_station_with_missing_price():
    route = LineString((0, 0), (1, 0), srid=4326)
    valid = FakeStation(public_id=uuid4(), fuel_price_per_gallon=3.75, location=Point(0.25, 0.0, srid=4326))
    malformed = FakeStation(public_id=uuid4(), fuel_price_per_gallon=None, location=Point(0.5, 0.0, srid=4326))
    queryset = FakeQuerySet([valid, malformed])

    matches = match_stations_along_route(queryset, route, corridor_miles=25.0)

    assert len(matches) == 1
    assert matches[0].station_id == str(valid.public_id)
