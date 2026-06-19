from dataclasses import dataclass
from typing import Any

import openrouteservice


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


class OpenRouteServiceGeocoder:
    def __init__(self, api_key: str, base_url: str | None = None, timeout: int = 20):
        self.api_key = api_key
        self.base_url = base_url
        self.timeout = timeout
        self._client = openrouteservice.Client(key=api_key, timeout=timeout, base_url=base_url) if api_key else None

    def geocode(self, query: str) -> GeocodeResult:
        if not self._client:
            raise RuntimeError("ORS_API_KEY is required for geocoding")
        payload = self._client.pelias_search(text=query)
        features = payload.get("features", [])
        if not features:
            raise LookupError(f"No geocode result for {query}")
        feature = features[0]
        lon, lat = feature["geometry"]["coordinates"]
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
            raise RuntimeError("ORS_API_KEY is required for routing")
        payload = self._client.directions(coordinates=[start, finish], profile=profile, format="geojson")
        feature = payload["features"][0]
        summary = feature["properties"]["summary"]
        return RouteResult(
            distance_miles=summary["distance"] / 1609.344,
            duration_seconds=summary["duration"],
            geometry=[list(coord) for coord in feature["geometry"]["coordinates"]],
            geojson=payload,
            provider="openrouteservice",
            raw_response=payload,
        )
