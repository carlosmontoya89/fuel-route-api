from __future__ import annotations

from openrouteservice import exceptions as ors_exceptions

from fuel_route.infrastructure import ors


def test_geocoder_classifies_quota_exceeded(monkeypatch):
    class FakeClient:
        def pelias_search(self, text):
            raise ors_exceptions.ApiError(403, "Quota exceeded")

    monkeypatch.setattr(ors.openrouteservice, "Client", lambda **kwargs: FakeClient())

    geocoder = ors.OpenRouteServiceGeocoder(api_key="test-key")

    try:
        geocoder.geocode("Austin, TX")
        raised = False
    except ors.OpenRouteServiceError as exc:
        raised = True
        assert exc.error_code == "quota_exceeded"
        assert exc.provider_status == 403
        assert exc.retryable is True
        assert "quota exceeded" in str(exc).lower()

    assert raised is True


def test_geocoder_classifies_authentication_failure(monkeypatch):
    class FakeClient:
        def pelias_search(self, text):
            raise ors_exceptions.ApiError(401, "Invalid API key")

    monkeypatch.setattr(ors.openrouteservice, "Client", lambda **kwargs: FakeClient())

    geocoder = ors.OpenRouteServiceGeocoder(api_key="test-key")

    try:
        geocoder.geocode("Austin, TX")
        raised = False
    except ors.OpenRouteServiceError as exc:
        raised = True
        assert exc.error_code == "authentication_failed"
        assert exc.provider_status == 401
        assert exc.retryable is False
        assert "authentication failed" in str(exc).lower()

    assert raised is True


def test_geocoder_classifies_timeout(monkeypatch):
    class FakeClient:
        def pelias_search(self, text):
            raise ors_exceptions.Timeout()

    monkeypatch.setattr(ors.openrouteservice, "Client", lambda **kwargs: FakeClient())

    geocoder = ors.OpenRouteServiceGeocoder(api_key="test-key")

    try:
        geocoder.geocode("Austin, TX")
        raised = False
    except ors.OpenRouteServiceError as exc:
        raised = True
        assert exc.error_code == "timeout"
        assert exc.retryable is True
        assert "timed out" in str(exc).lower()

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


def test_router_classifies_http_error(monkeypatch):
    class FakeClient:
        def directions(self, **kwargs):
            raise ors_exceptions.HTTPError(503)

    monkeypatch.setattr(ors.openrouteservice, "Client", lambda **kwargs: FakeClient())

    router = ors.OpenRouteServiceRouter(api_key="test-key")

    try:
        router.route((0.0, 0.0), (1.0, 1.0))
        raised = False
    except ors.OpenRouteServiceError as exc:
        raised = True
        assert exc.error_code == "upstream_error"
        assert exc.provider_status == 503
        assert "HTTP 503" in str(exc)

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
