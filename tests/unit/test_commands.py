from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from io import StringIO
from types import SimpleNamespace

import pytest
from django.contrib.gis.geos import Point
from django.core.management import call_command

from fuel_route.management.commands import geocode_fuel_stations as geocode_cmd
from fuel_route.management.commands import import_fuel_prices as import_cmd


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


def test_import_command_tracks_assessment_csv_headers(tmp_path, monkeypatch):
    csv_path = tmp_path / "fuel.csv"
    csv_path.write_text(
        "\n".join(
                [
                    "OPIS Truckstop ID,Truckstop Name,Address,City,State,Rack ID,Retail Price",
                    '7,WOODSHED OF BIG CABIN,"I-44, EXIT 283 & US-69",Big Cabin,OK,307,3.00733333',
                    '7,WOODSHED OF BIG CABIN DUP,"I-44, EXIT 283 & US-69",Big Cabin,OK,307,3.10733333',
                    '9,KWIK TRIP #796,"I-94, EXIT 143 & US-12 & SR-21",Tomah,WI,420,3.28733333',
                    '20,PILOT TRAVEL CENTER #1243,"I-8, EXIT 119 & SR-85",Gila Bend,AZ,930,not-a-number',
                    ',MISSING ID,"I-8, EXIT 119 & SR-85",Gila Bend,AZ,930,3.899',
            ]
        ),
        encoding="utf-8",
    )

    import_rows = {}
    station_records = {}

    def import_row_update_or_create(*, source_file, opis_id, defaults):
        key = (source_file, opis_id)
        created = key not in import_rows
        payload = {"source_file": source_file, "opis_id": opis_id, **defaults}
        import_rows[key] = SimpleNamespace(**payload)
        return import_rows[key], created

    def station_update_or_create(*, opis_id, defaults):
        created = opis_id not in station_records
        payload = dict(defaults)
        station = SimpleNamespace(opis_id=opis_id, **payload)
        station_records[opis_id] = station
        return station, created

    monkeypatch.setattr(import_cmd.FuelStationImportRow, "objects", SimpleNamespace(update_or_create=import_row_update_or_create), raising=False)
    monkeypatch.setattr(import_cmd.FuelStation, "objects", SimpleNamespace(update_or_create=station_update_or_create), raising=False)

    out = StringIO()
    call_command("import_fuel_prices", str(csv_path), stdout=out)

    assert "imported=2" in out.getvalue()
    assert "duplicates=1" in out.getvalue()
    assert "invalid_prices=1" in out.getvalue()
    assert "skipped=1" in out.getvalue()
    assert station_records["7"].is_active is True
    assert station_records["9"].is_active is True
    assert len(import_rows) == 2


def test_geocode_command_uses_fallback_and_marks_approximate(monkeypatch):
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

    monkeypatch.setattr(geocode_cmd.FuelStation, "objects", SimpleNamespace(filter=lambda **kwargs: fake_queryset), raising=False)
    monkeypatch.setattr(geocode_cmd, "geocode_query", fake_geocode)

    out = StringIO()
    call_command("geocode_fuel_stations", stdout=out)

    assert station.geocode_status == "approximate"
    assert station.is_active is True
    assert station.location is not None
    assert queries[:2] == [
        "Example Station, 123 Main St, Austin, TX, 78701, US",
        "123 Main St, Austin, TX, 78701, US",
    ]


def test_geocode_command_marks_failed_station_inactive(monkeypatch):
    station = FakeStation(opis_id="A1")
    fake_queryset = FakeStationQuerySet([station])

    def always_fail(query):
        raise LookupError("no result")

    monkeypatch.setattr(geocode_cmd.FuelStation, "objects", SimpleNamespace(filter=lambda **kwargs: fake_queryset), raising=False)
    monkeypatch.setattr(geocode_cmd, "geocode_query", always_fail)

    err = StringIO()
    call_command("geocode_fuel_stations", stderr=err)

    assert station.geocode_status == "failed"
    assert station.is_active is False
    assert "Unable to geocode" in err.getvalue()
