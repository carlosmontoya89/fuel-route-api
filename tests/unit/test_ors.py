from __future__ import annotations

from openrouteservice import exceptions as ors_exceptions

from fuel_route.infrastructure import ors


def test_geocoder_wraps_provider_error(monkeypatch):
    class FakeClient:
        def pelias_search(self, text):
            raise ors_exceptions.ApiError(503, "down")

    monkeypatch.setattr(ors.openrouteservice, "Client", lambda **kwargs: FakeClient())

    geocoder = ors.OpenRouteServiceGeocoder(api_key="test-key")

    try:
        geocoder.geocode("Austin, TX")
        raised = False
    except RuntimeError as exc:
        raised = True
        assert "Geocoding request failed" in str(exc)

    assert raised is True


def test_geocoder_rejects_malformed_payload(monkeypatch):
    class FakeClient:
        def pelias_search(self, text):
            return {"features": [{"geometry": {}}]}

    monkeypatch.setattr(ors.openrouteservice, "Client", lambda **kwargs: FakeClient())

    geocoder = ors.OpenRouteServiceGeocoder(api_key="test-key")

    try:
        geocoder.geocode("Austin, TX")
        raised = False
    except LookupError as exc:
        raised = True
        assert "No geocode result" in str(exc)

    assert raised is True


def test_router_wraps_provider_error(monkeypatch):
    class FakeClient:
        def directions(self, **kwargs):
            raise ors_exceptions.Timeout()

    monkeypatch.setattr(ors.openrouteservice, "Client", lambda **kwargs: FakeClient())

    router = ors.OpenRouteServiceRouter(api_key="test-key")

    try:
        router.route((0.0, 0.0), (1.0, 1.0))
        raised = False
    except RuntimeError as exc:
        raised = True
        assert "Routing request failed" in str(exc)

    assert raised is True


def test_router_rejects_malformed_payload(monkeypatch):
    class FakeClient:
        def directions(self, **kwargs):
            return {"features": [{"properties": {}, "geometry": {}}]}

    monkeypatch.setattr(ors.openrouteservice, "Client", lambda **kwargs: FakeClient())

    router = ors.OpenRouteServiceRouter(api_key="test-key")

    try:
        router.route((0.0, 0.0), (1.0, 1.0))
        raised = False
    except LookupError as exc:
        raised = True
        assert "No route returned" in str(exc)

    assert raised is True
