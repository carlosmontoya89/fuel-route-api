from __future__ import annotations

import logging
from dataclasses import dataclass
from types import SimpleNamespace

from django.contrib.gis.geos import Point

from fuel_route.application import geocoding_service


@dataclass
class FakeStation:
    opis_id: str
    name: str = "Example Station"
    address_line_1: str = "123 Main St"
    address_line_2: str = ""
    city: str = "Austin"
    state: str = "TX"
    postal_code: str = "78701"
    country_code: str = "US"
    is_active: bool = True
    geocode_status: str = "pending"
    latitude: float | None = None
    longitude: float | None = None
    location: Point | None = None
    geocode_provider: str = ""
    geocode_confidence: float | None = None

    def save(self, update_fields=None):
        return None


class FakeStationQuerySet:
    def __init__(self, stations):
        self._stations = list(stations)

    def filter(self, **kwargs):
        result = self._stations
        if "is_active" in kwargs:
            result = [station for station in result if station.is_active == kwargs["is_active"]]
        if "location__isnull" in kwargs:
            expected = kwargs["location__isnull"]
            result = [station for station in result if (station.location is None) == expected]
        return FakeStationQuerySet(result)

    def exclude(self, **kwargs):
        result = self._stations
        if "geocode_status" in kwargs:
            result = [station for station in result if station.geocode_status != kwargs["geocode_status"]]
        return FakeStationQuerySet(result)

    def __getitem__(self, item):
        return self._stations[item]

    def __iter__(self):
        return iter(self._stations)


def test_geocode_pending_stations_uses_fallback_and_marks_approximate(monkeypatch):
    station = FakeStation(opis_id="A1")
    fake_queryset = FakeStationQuerySet([station])
    queries = []

    def fake_geocode(query):
        queries.append(query)
        if query == "Example Station, 123 Main St, Austin, TX, 78701, US":
            raise LookupError("full query failed")
        if query == "123 Main St, Austin, TX, 78701, US":
            return Point(-97.7431, 30.2672, srid=4326), {"provider": "openrouteservice", "confidence": 0.66}
        raise LookupError("unexpected query")

    monkeypatch.setattr(geocoding_service.FuelStation, "objects", SimpleNamespace(filter=lambda **kwargs: fake_queryset), raising=False)
    monkeypatch.setattr(geocoding_service, "geocode_query", fake_geocode)

    result = geocoding_service.geocode_pending_stations()

    assert result == {"processed": 1, "successful": 1, "failed": 0}
    assert station.geocode_status == "approximate"
    assert station.is_active is True
    assert station.location is not None
    assert queries[:2] == [
        "Example Station, 123 Main St, Austin, TX, 78701, US",
        "123 Main St, Austin, TX, 78701, US",
    ]


def test_geocode_pending_stations_marks_failed_station_inactive(monkeypatch, caplog):
    station = FakeStation(opis_id="A1")
    fake_queryset = FakeStationQuerySet([station])

    def always_fail(query):
        raise LookupError("no result")

    monkeypatch.setattr(geocoding_service.FuelStation, "objects", SimpleNamespace(filter=lambda **kwargs: fake_queryset), raising=False)
    monkeypatch.setattr(geocoding_service, "geocode_query", always_fail)

    with caplog.at_level(logging.ERROR, logger="fuel_route.application.geocoding_service"):
        result = geocoding_service.geocode_pending_stations()

    assert result == {"processed": 1, "successful": 0, "failed": 1}
    assert station.geocode_status == "failed"
    assert station.is_active is False
    assert any(
        record.getMessage() == "Unable to geocode station A1" and getattr(record, "station_opis_id", "") == "A1"
        for record in caplog.records
    )
