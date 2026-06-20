from __future__ import annotations

from contextlib import nullcontext
from decimal import Decimal
from types import SimpleNamespace

from django.conf import settings
from django.contrib.gis.geos import Point
import pytest

from fuel_route.application import route_service as services
from fuel_route.application.route_service import FuelRouteQuotaExceededError, FuelRouteUpstreamError
from fuel_route.infrastructure.ors import OpenRouteServiceError
from fuel_route.domain.station_matching import MatchedStation


def test_geocoder_uses_runtime_settings(monkeypatch):
    captured = {}

    class FakeGeocoder:
        def __init__(self, api_key, base_url):
            captured["api_key"] = api_key
            captured["base_url"] = base_url

    monkeypatch.setattr(services, "OpenRouteServiceGeocoder", FakeGeocoder)
    monkeypatch.setattr(settings, "ORS_API_KEY", "runtime-key")
    monkeypatch.setattr(settings, "ORS_BASE_URL", "https://example.test")

    services.geocoder()

    assert captured == {"api_key": "runtime-key", "base_url": "https://example.test"}


def test_geocode_query_logs_cache_hit(monkeypatch):
    events = []

    monkeypatch.setattr(services, "logger", SimpleNamespace(info=lambda message, **kwargs: events.append((message, kwargs))))
    monkeypatch.setattr(
        services.LocationCache.objects,
        "filter",
        lambda **kwargs: SimpleNamespace(
            first=lambda: SimpleNamespace(location=Point(-97.74, 30.27, srid=4326), provider="ors", confidence=0.91)
        ),
    )

    point, meta = services.geocode_query("Austin, TX")

    assert (point.x, point.y) == (-97.74, 30.27)
    assert meta["cached"] is True
    assert events[0][0] == "geocode_cache_hit"
    assert events[0][1]["extra"]["query_hash"]


def test_geocode_query_rejects_blank_input(monkeypatch):
    called = []

    monkeypatch.setattr(services, "geocoder", lambda: SimpleNamespace(geocode=lambda query: called.append(query)))

    try:
        services.geocode_query("   ")
        raised = False
    except ValueError as exc:
        raised = True
        assert "blank" in str(exc).lower()

    assert raised is True
    assert called == []


def test_build_optimizer_station_payloads_normalizes_prices():
    payloads = services.build_optimizer_station_payloads(
        [
            MatchedStation(station_id="a", mile_marker=10.5, distance_from_route_miles=0.25, price=3.5),
            MatchedStation(station_id="b", mile_marker=22.0, distance_from_route_miles=0.1, price=3.1),
        ]
    )

    assert payloads == [
        {"station_id": "a", "mile_marker": 10.5, "price": Decimal("3.5")},
        {"station_id": "b", "mile_marker": 22.0, "price": Decimal("3.1")},
    ]


def test_build_route_metadata_includes_geocode_context():
    metadata = services.build_route_metadata(
        start_meta={"provider": "ors", "cached": False},
        finish_meta={"provider": "ors", "cached": True},
        candidate_station_count=2,
        route_profile="driving-car",
        exhausted_range=True,
    )

    assert metadata["start_geocode"]["cached"] is False
    assert metadata["finish_geocode"]["cached"] is True
    assert metadata["candidate_station_count"] == 2
    assert metadata["optimizer"]["exhausted_range"] is True
    assert metadata["route_profile"] == "driving-car"


def test_build_route_result_threads_route_profile_into_cache_and_router(monkeypatch):
    captured = {}
    events = []

    monkeypatch.setattr(services, "geocode_query", lambda query: (Point(0, 0, srid=4326), {"provider": "ors"}))
    monkeypatch.setattr(services, "logger", SimpleNamespace(info=lambda message, **kwargs: events.append((message, kwargs))))

    def fake_route_cache(start_point, finish_point, start_label, finish_label, route_profile):
        captured["route_profile"] = route_profile
        return SimpleNamespace(
            route_geometry=SimpleNamespace(coords=((0, 0), (1, 1))),
            distance_miles=123.4,
            route_geojson={"type": "FeatureCollection", "features": []},
        )

    monkeypatch.setattr(services, "get_or_create_route_cache", fake_route_cache)
    monkeypatch.setattr(services, "match_stations_along_route", lambda queryset, route_line, corridor_miles: [])
    monkeypatch.setattr(
        services,
        "greedy_fuel_plan",
        lambda **kwargs: SimpleNamespace(total_fuel_cost=0, stops=[], exhausted_range=False),
    )
    monkeypatch.setattr(services.transaction, "atomic", lambda: nullcontext())
    monkeypatch.setattr(services.FuelRouteResult.objects, "create", lambda **kwargs: SimpleNamespace(stops=SimpleNamespace(select_related=lambda *args, **kwargs: SimpleNamespace(all=lambda: []))))
    monkeypatch.setattr(services.FuelStation.objects, "filter", lambda **kwargs: [])

    services.build_route_result(start="Dallas, TX", finish="Austin, TX", mpg=10, max_range_miles=500, route_profile="cycling-regular")

    assert captured["route_profile"] == "cycling-regular"
    assert events[-1][0] == "fuel_route_result_created"
    assert events[-1][1]["extra"]["route_profile"] == "cycling-regular"


def test_build_route_result_wraps_upstream_failure(monkeypatch):
    monkeypatch.setattr(services, "geocode_query", lambda query: (_ for _ in ()).throw(LookupError("No geocode result")))

    with pytest.raises(FuelRouteUpstreamError, match="No geocode result"):
        services.build_route_result(start="Dallas, TX", finish="Austin, TX", mpg=10, max_range_miles=500)


def test_build_route_result_wraps_quota_exceeded_failure(monkeypatch):
    monkeypatch.setattr(
        services,
        "geocode_query",
        lambda query: (_ for _ in ()).throw(
            OpenRouteServiceError(
                operation="geocode",
                error_code="quota_exceeded",
                detail="OpenRouteService quota exceeded while geocoding.",
                provider_status=403,
                provider_message="Quota exceeded",
                retryable=True,
            )
        ),
    )

    with pytest.raises(FuelRouteQuotaExceededError, match="quota exceeded"):
        services.build_route_result(start="Dallas, TX", finish="Austin, TX", mpg=10, max_range_miles=500)


def test_build_route_result_rejects_unreachable_route(monkeypatch):
    monkeypatch.setattr(services, "geocode_query", lambda query: (Point(0, 0, srid=4326), {"provider": "ors"}))
    monkeypatch.setattr(
        services,
        "get_or_create_route_cache",
        lambda *args, **kwargs: SimpleNamespace(
            route_geometry=SimpleNamespace(coords=((0, 0), (1, 1))),
            distance_miles=900,
            route_geojson={"type": "FeatureCollection", "features": []},
        ),
    )
    monkeypatch.setattr(services, "match_stations_along_route", lambda queryset, route_line, corridor_miles: [])
    monkeypatch.setattr(
        services,
        "greedy_fuel_plan",
        lambda **kwargs: SimpleNamespace(total_fuel_cost=0, stops=[], exhausted_range=True),
    )
    monkeypatch.setattr(services.FuelRouteResult.objects, "create", lambda **kwargs: None)

    with pytest.raises(services.FuelRoutePlanningError, match="available range"):
        services.build_route_result(start="Dallas, TX", finish="Austin, TX", mpg=10, max_range_miles=500)
