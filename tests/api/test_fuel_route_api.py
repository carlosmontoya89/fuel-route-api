from __future__ import annotations

import logging
from dataclasses import dataclass
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from django.test import Client

from fuel_route.api import views
from fuel_route.application.route_service import FuelRouteQuotaExceededError, FuelRouteUpstreamError


@dataclass
class FakeStation:
    public_id: UUID
    opis_id: str
    name: str
    latitude: float | None = 10.0
    longitude: float | None = 20.0


class FakeStopManager:
    def __init__(self, stops):
        self._stops = stops

    def select_related(self, *args, **kwargs):
        return self

    def all(self):
        return self._stops


class FakeResult:
    def __init__(self, *, public_id=None, route_geojson=None, metadata=None, stops=None):
        self.public_id = public_id or uuid4()
        self.start_text = "Dallas, TX"
        self.finish_text = "Austin, TX"
        self.total_distance_miles = 195.4
        self.total_fuel_cost = Decimal("41.25")
        self.fuel_stops_count = 1
        self.route_geojson = route_geojson or {
            "type": "FeatureCollection",
            "features": [],
        }
        self.metadata = metadata or {"candidate_station_count": 1}
        self._stops = stops or [
            SimpleNamespace(
                station=FakeStation(public_id=uuid4(), opis_id="12345", name="Example Fuel"),
                mile_marker=12.5,
                gallons_purchased=7.4,
                fuel_price_per_gallon=Decimal("3.559"),
                stop_cost=Decimal("26.34"),
            )
        ]
        self.stops = FakeStopManager(self._stops)


def test_post_fuel_route_validation_failure():
    response = Client().post(
        "/api/v1/fuel-route/",
        data={"start": "", "finish": "Austin, TX"},
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "start" in response.json()


def test_post_fuel_route_rejects_blank_and_non_us_inputs():
    response = Client().post(
        "/api/v1/fuel-route/",
        data={"start": "Toronto, Ontario", "finish": "Austin, TX"},
        content_type="application/json",
    )

    assert response.status_code == 400


def test_post_fuel_route_rejects_foreign_address_before_planning(monkeypatch):
    called = {"value": False}

    def fake_build_route_result(**kwargs):
        called["value"] = True
        return FakeResult()

    monkeypatch.setattr(views, "build_route_result", fake_build_route_result)

    response = Client().post(
        "/api/v1/fuel-route/",
        data={"start": "10 Downing Street, London, United Kingdom", "finish": "Austin, TX"},
        content_type="application/json",
    )

    assert response.status_code == 400
    assert called["value"] is False


def test_post_fuel_route_success(monkeypatch):
    fake_result = FakeResult()
    monkeypatch.setattr(views, "build_route_result", lambda **kwargs: fake_result)

    response = Client().post(
        "/api/v1/fuel-route/",
        data={"start": "Dallas, TX", "finish": "Austin, TX"},
        content_type="application/json",
    )

    assert response.status_code == 200
    body = response.json()
    assert body["result_id"] == str(fake_result.public_id)
    assert body["fuel_stops_count"] == 1
    assert body["fuel_stops"][0]["opis_id"] == "12345"
    assert body["map"]["type"] == "FeatureCollection"


def test_get_fuel_route_result(monkeypatch):
    fake_result = FakeResult()
    monkeypatch.setattr(views, "get_object_or_404", lambda *args, **kwargs: fake_result)

    response = Client().get(f"/api/v1/fuel-route/results/{fake_result.public_id}/")

    assert response.status_code == 200
    body = response.json()
    assert body["result_id"] == str(fake_result.public_id)
    assert body["fuel_stops"][0]["name"] == "Example Fuel"
    assert set(body) >= {"result_id", "start", "finish", "route", "fuel_stops", "map", "meta"}
    assert body["route"]["type"] == "FeatureCollection"
    assert body["map"]["type"] == "FeatureCollection"


def test_get_fuel_route_geojson(monkeypatch):
    fake_result = FakeResult(route_geojson={"type": "FeatureCollection", "features": []})
    monkeypatch.setattr(views, "get_object_or_404", lambda *args, **kwargs: fake_result)

    response = Client().get(f"/api/v1/fuel-route/results/{fake_result.public_id}.geojson")

    assert response.status_code == 200
    assert response.json()["type"] == "FeatureCollection"


def test_post_fuel_route_returns_422_on_planning_failure(monkeypatch, caplog):
    def raise_error(**kwargs):
        raise views.FuelRoutePlanningError("planner unavailable")

    monkeypatch.setattr(views, "build_route_result", raise_error)

    with caplog.at_level(logging.WARNING, logger="config.exception_handler"):
        response = Client().post(
            "/api/v1/fuel-route/",
            data={"start": "Dallas, TX", "finish": "Austin, TX"},
            content_type="application/json",
        )

    assert response.status_code == 422
    assert response.json()["detail"] == "planner unavailable"
    assert any(record.getMessage() == "api_exception" and getattr(record, "exception_type", "") == "FuelRoutePlanningError" for record in caplog.records)


def test_post_fuel_route_returns_502_on_upstream_failure(monkeypatch, caplog):
    def raise_error(**kwargs):
        raise FuelRouteUpstreamError("provider unavailable")

    monkeypatch.setattr(views, "build_route_result", raise_error)

    with caplog.at_level(logging.ERROR, logger="config.exception_handler"):
        response = Client().post(
            "/api/v1/fuel-route/",
            data={"start": "Dallas, TX", "finish": "Austin, TX"},
            content_type="application/json",
        )

    assert response.status_code == 502
    assert response.json()["detail"] == "provider unavailable"
    assert any(record.getMessage() == "api_exception" and getattr(record, "exception_type", "") == "FuelRouteUpstreamError" for record in caplog.records)


def test_post_fuel_route_returns_503_on_quota_exceeded(monkeypatch, caplog):
    def raise_error(**kwargs):
        raise FuelRouteQuotaExceededError(
            "OpenRouteService quota exceeded while geocoding.",
            provider_status=403,
            provider_message="Quota exceeded",
            operation="geocode",
            error_code="quota_exceeded",
            retryable=True,
        )

    monkeypatch.setattr(views, "build_route_result", raise_error)

    with caplog.at_level(logging.WARNING, logger="config.exception_handler"):
        response = Client().post(
            "/api/v1/fuel-route/",
            data={"start": "Dallas, TX", "finish": "Austin, TX"},
            content_type="application/json",
        )

    assert response.status_code == 503
    assert "quota exceeded" in response.json()["detail"].lower()
    assert any(getattr(record, "provider_status", None) == 403 for record in caplog.records)
