from __future__ import annotations

from contextlib import nullcontext
from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.contrib.gis.geos import LineString, Point

from fuel_route.application import route_service as services
from fuel_route.models import FuelRouteResult, FuelRouteStop, FuelStation, LocationCache, RouteCache


pytestmark = pytest.mark.django_db(transaction=True)


def test_get_or_create_route_cache_persists_and_reuses_route(monkeypatch):
    route_result = SimpleNamespace(
        geometry=[(-97.0, 32.0), (-96.0, 33.0)],
        geojson={"type": "FeatureCollection", "features": []},
        distance_miles=92.0,
        duration_seconds=5400.0,
        provider="openrouteservice",
        raw_response={"features": []},
    )
    calls = []

    class FakeRouter:
        def route(self, start, finish, profile="driving-car"):
            calls.append((start, finish, profile))
            return route_result

    monkeypatch.setattr(services, "router", lambda: FakeRouter())

    start = Point(-97.0, 32.0, srid=4326)
    finish = Point(-96.0, 33.0, srid=4326)

    first = services.get_or_create_route_cache(start, finish, "Dallas, TX", "Austin, TX", route_profile="driving-car")
    second = services.get_or_create_route_cache(start, finish, "Dallas, TX", "Austin, TX", route_profile="driving-car")

    assert first.pk == second.pk
    assert calls == [((-97.0, 32.0), (-96.0, 33.0), "driving-car")]
    assert RouteCache.objects.count() == 1
    assert first.route_geojson["type"] == "FeatureCollection"


def test_build_route_result_persists_result_and_stops(monkeypatch):
    route_cache = RouteCache.objects.create(
        cache_key="integration-route-cache",
        start_label="Dallas, TX",
        finish_label="Austin, TX",
        start_location=Point(0.0, 0.0, srid=4326),
        finish_location=Point(12.0, 0.0, srid=4326),
        route_geometry=LineString((0.0, 0.0), (12.0, 0.0), srid=4326),
        route_geojson={"type": "FeatureCollection", "features": []},
        distance_miles=800.0,
        duration_seconds=28800.0,
        provider="openrouteservice",
        raw_response={"features": []},
    )

    first_station = FuelStation.objects.create(
        opis_id="B1",
        name="First Stop",
        city="Test City",
        state="TX",
        fuel_price_per_gallon=Decimal("3.25"),
        is_active=True,
        geocode_status=FuelStation.GeocodeStatus.SUCCESS,
        latitude=0.0,
        longitude=3.00,
        location=Point(3.00, 0.0, srid=4326),
    )
    second_station = FuelStation.objects.create(
        opis_id="B2",
        name="Second Stop",
        city="Test City",
        state="TX",
        fuel_price_per_gallon=Decimal("3.10"),
        is_active=True,
        geocode_status=FuelStation.GeocodeStatus.APPROXIMATE,
        latitude=0.0,
        longitude=8.50,
        location=Point(8.50, 0.0, srid=4326),
    )

    monkeypatch.setattr(services, "geocode_query", lambda query: (Point(0.0, 0.0, srid=4326), {"provider": "ors", "cached": False}))
    monkeypatch.setattr(
        services,
        "get_or_create_route_cache",
        lambda start_point, finish_point, start_label, finish_label, route_profile="driving-car": route_cache,
    )
    monkeypatch.setattr(services.transaction, "atomic", lambda: nullcontext())

    result = services.build_route_result(
        start="Dallas, TX",
        finish="Austin, TX",
        mpg=Decimal("10"),
        max_range_miles=Decimal("500"),
        route_profile="driving-car",
    )

    assert FuelRouteResult.objects.count() == 1
    assert FuelRouteStop.objects.count() == 2
    assert result.total_distance_miles == 800.0
    assert result.metadata["candidate_station_count"] == 2
    assert result.metadata["route_profile"] == "driving-car"
    assert list(result.stops.values_list("station__opis_id", flat=True)) == ["B1", "B2"]
    assert result.stops.first().station_id == first_station.id
    assert result.stops.last().station_id == second_station.id


def test_geocode_query_caches_and_reuses_database_row(monkeypatch):
    calls = []

    class FakeGeocoder:
        def geocode(self, query):
            calls.append(query)
            return SimpleNamespace(
                latitude=30.2672,
                longitude=-97.7431,
                confidence=0.99,
                provider="openrouteservice",
                raw_response={"features": []},
                status="success",
                point=Point(-97.7431, 30.2672, srid=4326),
            )

    monkeypatch.setattr(services, "geocoder", lambda: FakeGeocoder())

    first_point, first_meta = services.geocode_query("Austin, TX")
    second_point, second_meta = services.geocode_query("  Austin, TX   ")

    assert (first_point.x, first_point.y) == (-97.7431, 30.2672)
    assert first_meta["cached"] is False
    assert second_meta["cached"] is True
    assert calls == ["Austin, TX"]
    assert LocationCache.objects.count() == 1
