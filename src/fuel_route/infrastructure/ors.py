from dataclasses import dataclass
from typing import Any

import openrouteservice
from openrouteservice import exceptions as ors_exceptions


@dataclass(frozen=True)
class GeocodeResult:
    latitude: float
    longitude: float
    confidence: float | None
    provider: str
    raw_response: dict[str, Any]
    status: str = "success"

    @property
    def point(self):
        from django.contrib.gis.geos import Point

        return Point(self.longitude, self.latitude, srid=4326)


@dataclass(frozen=True)
class RouteResult:
    distance_miles: float
    duration_seconds: float
    geometry: list[list[float]]
    geojson: dict[str, Any]
    provider: str
    raw_response: dict[str, Any]


class OpenRouteServiceError(Exception):
    def __init__(
        self,
        *,
        operation: str,
        error_code: str,
        detail: str,
        provider_status: int | None = None,
        provider_message: str | None = None,
        retryable: bool = False,
    ):
        super().__init__(detail)
        self.operation = operation
        self.error_code = error_code
        self.detail = detail
        self.provider_status = provider_status
        self.provider_message = provider_message
        self.retryable = retryable

    def __str__(self) -> str:
        return self.detail


def _operation_label(operation: str) -> str:
    return "geocoding" if operation == "geocode" else "routing"


def _raise_provider_error(
    *,
    operation: str,
    error_code: str,
    detail: str,
    provider_status: int | None = None,
    provider_message: str | None = None,
    retryable: bool = False,
) -> OpenRouteServiceError:
    raise OpenRouteServiceError(
        operation=operation,
        error_code=error_code,
        detail=detail,
        provider_status=provider_status,
        provider_message=provider_message,
        retryable=retryable,
    )


def _classify_api_error(operation: str, exc: ors_exceptions.ApiError) -> OpenRouteServiceError:
    provider_status = getattr(exc, "status", None)
    provider_message = getattr(exc, "message", None)
    message = str(provider_message or "").lower()
    label = _operation_label(operation)

    if provider_status in {401, 403} and any(token in message for token in ("quota", "limit", "rate")):
        return _raise_provider_error(
            operation=operation,
            error_code="quota_exceeded",
            detail=f"OpenRouteService quota exceeded while {label}.",
            provider_status=provider_status,
            provider_message=provider_message,
            retryable=True,
        )
    if provider_status == 429 or "too many" in message:
        return _raise_provider_error(
            operation=operation,
            error_code="rate_limited",
            detail=f"OpenRouteService rate limit exceeded while {label}.",
            provider_status=provider_status,
            provider_message=provider_message,
            retryable=True,
        )
    if provider_status in {401, 403} and any(token in message for token in ("auth", "key", "token", "forbid", "unauthor")):
        return _raise_provider_error(
            operation=operation,
            error_code="authentication_failed",
            detail=f"OpenRouteService authentication failed while {label}.",
            provider_status=provider_status,
            provider_message=provider_message,
            retryable=False,
        )
    if provider_status in {408, 504} or "timeout" in message:
        return _raise_provider_error(
            operation=operation,
            error_code="timeout",
            detail=f"OpenRouteService request timed out while {label}.",
            provider_status=provider_status,
            provider_message=provider_message,
            retryable=True,
        )
    return _raise_provider_error(
        operation=operation,
        error_code="upstream_error",
        detail=f"OpenRouteService request failed while {label}.",
        provider_status=provider_status,
        provider_message=provider_message,
        retryable=False,
    )


def _classify_http_error(operation: str, exc: ors_exceptions.HTTPError) -> OpenRouteServiceError:
    provider_status = getattr(exc, "status_code", None)
    label = _operation_label(operation)
    if provider_status == 429:
        return _raise_provider_error(
            operation=operation,
            error_code="rate_limited",
            detail=f"OpenRouteService rate limit exceeded while {label}.",
            provider_status=provider_status,
            retryable=True,
        )
    return _raise_provider_error(
        operation=operation,
        error_code="upstream_error",
        detail=f"OpenRouteService returned HTTP {provider_status} while {label}.",
        provider_status=provider_status,
        retryable=provider_status is not None and provider_status >= 500,
    )


def _classify_timeout(operation: str, exc: ors_exceptions.Timeout) -> OpenRouteServiceError:
    label = _operation_label(operation)
    return _raise_provider_error(
        operation=operation,
        error_code="timeout",
        detail=f"OpenRouteService request timed out while {label}.",
        retryable=True,
    )


def _classify_validation_error(operation: str, exc: ors_exceptions.ValidationError) -> OpenRouteServiceError:
    label = _operation_label(operation)
    return _raise_provider_error(
        operation=operation,
        error_code="validation_error",
        detail=f"OpenRouteService rejected the request while {label}.",
        provider_message=str(exc),
        retryable=False,
    )


class OpenRouteServiceGeocoder:
    def __init__(self, api_key: str, base_url: str | None = None, timeout: int = 20):
        self.api_key = api_key
        self.base_url = base_url
        self.timeout = timeout
        self._client = openrouteservice.Client(key=api_key, timeout=timeout, base_url=base_url) if api_key else None

    def geocode(self, query: str) -> GeocodeResult:
        if not self._client:
            _raise_provider_error(
                operation="geocode",
                error_code="missing_api_key",
                detail="OpenRouteService API key is not configured for geocoding.",
                retryable=False,
            )
        try:
            payload = self._client.pelias_search(text=query)
        except ors_exceptions.ApiError as exc:
            raise _classify_api_error("geocode", exc) from exc
        except ors_exceptions.HTTPError as exc:
            raise _classify_http_error("geocode", exc) from exc
        except ors_exceptions.Timeout as exc:
            raise _classify_timeout("geocode", exc) from exc
        except ors_exceptions.ValidationError as exc:
            raise _classify_validation_error("geocode", exc) from exc
        features = payload.get("features", [])
        if not isinstance(features, list) or not features:
            raise LookupError(f"No geocode result for {query}")
        feature = features[0]
        geometry = feature.get("geometry", {})
        coordinates = geometry.get("coordinates")
        if not isinstance(coordinates, list) or len(coordinates) < 2:
            raise LookupError(f"No geocode result for {query}")
        lon, lat = coordinates[:2]
        confidence = feature.get("properties", {}).get("confidence")
        return GeocodeResult(latitude=lat, longitude=lon, confidence=confidence, provider="openrouteservice", raw_response=payload)


class OpenRouteServiceRouter:
    def __init__(self, api_key: str, base_url: str | None = None, timeout: int = 20):
        self.api_key = api_key
        self.base_url = base_url
        self.timeout = timeout
        self._client = openrouteservice.Client(key=api_key, timeout=timeout, base_url=base_url) if api_key else None

    def route(self, start: tuple[float, float], finish: tuple[float, float], profile: str = "driving-car") -> RouteResult:
        if not self._client:
            _raise_provider_error(
                operation="route",
                error_code="missing_api_key",
                detail="OpenRouteService API key is not configured for routing.",
                retryable=False,
            )
        try:
            payload = self._client.directions(coordinates=[start, finish], profile=profile, format="geojson")
        except ors_exceptions.ApiError as exc:
            raise _classify_api_error("route", exc) from exc
        except ors_exceptions.HTTPError as exc:
            raise _classify_http_error("route", exc) from exc
        except ors_exceptions.Timeout as exc:
            raise _classify_timeout("route", exc) from exc
        except ors_exceptions.ValidationError as exc:
            raise _classify_validation_error("route", exc) from exc
        features = payload.get("features", [])
        if not isinstance(features, list) or not features:
            raise LookupError("No route returned")
        feature = features[0]
        properties = feature.get("properties", {})
        summary = properties.get("summary")
        if not isinstance(summary, dict):
            raise LookupError("No route returned")
        geometry = feature.get("geometry", {})
        coordinates = geometry.get("coordinates")
        if not isinstance(coordinates, list) or not coordinates:
            raise LookupError("No route returned")
        return RouteResult(
            distance_miles=summary["distance"] / 1609.344,
            duration_seconds=summary["duration"],
            geometry=[list(coord) for coord in coordinates],
            geojson=payload,
            provider="openrouteservice",
            raw_response=payload,
        )
