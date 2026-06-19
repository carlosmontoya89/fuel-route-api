# Fuel Route Assessment Fix Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the fuel-route app pass the take-home assessment by enforcing request validity, rejecting impossible routes, hardening upstream provider handling, deduplicating CSV imports, and strengthening tests so they prove behavior instead of mocks.

**Architecture:** Keep the current split into `api`, `application`, `domain`, and `infrastructure`. Put request validation in DRF serializers, provider parsing in the infrastructure adapter, orchestration and persistence in the application service, and route-planning math in the domain package. Treat upstream failures and impossible plans as explicit domain/application errors, not silent 200 responses.

**Tech Stack:** Django, Django REST Framework, PostGIS, Shapely, pyproj, openrouteservice, pytest, pytest-django.

---

## File Structure

- `src/fuel_route/api/serializers.py` - request validation and response shaping.
- `src/fuel_route/api/views.py` - HTTP status mapping and API error responses.
- `src/fuel_route/application/route_service.py` - orchestration, persistence, route feasibility checks.
- `src/fuel_route/domain/optimizer.py` - greedy fuel stop algorithm and precision handling.
- `src/fuel_route/domain/station_matching.py` - route projection and corridor filtering.
- `src/fuel_route/infrastructure/ors.py` - OpenRouteService parsing and error normalization.
- `src/fuel_route/models.py` - import row uniqueness if CSV imports are made idempotent.
- `src/fuel_route/management/commands/import_fuel_prices.py` - CSV import behavior.
- `tests/api/test_fuel_route_api.py` - API contract tests.
- `tests/unit/test_services.py` - service boundary tests.
- `tests/unit/test_optimizer.py` - optimizer behavior and edge cases.
- `tests/unit/test_cache_keys.py` - cache key determinism.
- `tests/unit/test_station_matching.py` - geospatial filtering and ordering.
- `tests/integration/test_service_persistence.py` - database persistence and cache reuse.
- `tests/integration/test_postgis_station_matching.py` - real PostGIS station matching.
- `tests/unit/test_ors_client.py` - new boundary tests for ORS payload parsing.
- `tests/unit/test_request_serializer.py` - new request validation tests.
- `tests/unit/test_import_command.py` - stronger CSV import tests if import deduping changes.

## Task 1: Enforce request validity at the API boundary

**Files:**
- Modify: `src/fuel_route/api/serializers.py`
- Modify: `src/fuel_route/api/views.py`
- Test: `tests/api/test_fuel_route_api.py`
- Test: `tests/unit/test_request_serializer.py`

- [ ] **Step 1: Write the failing tests**

```python
from decimal import Decimal

from fuel_route.api.serializers import FuelRouteRequestSerializer


def test_request_serializer_rejects_zero_or_negative_range():
    serializer = FuelRouteRequestSerializer(
        data={
            "start": "Dallas, TX",
            "finish": "Austin, TX",
            "mpg": "10",
            "max_range_miles": "0",
        }
    )
    assert serializer.is_valid() is False
    assert "max_range_miles" in serializer.errors


def test_request_serializer_rejects_zero_or_negative_mpg():
    serializer = FuelRouteRequestSerializer(
        data={
            "start": "Dallas, TX",
            "finish": "Austin, TX",
            "mpg": "0",
            "max_range_miles": "500",
        }
    )
    assert serializer.is_valid() is False
    assert "mpg" in serializer.errors
```

```python
def test_post_fuel_route_rejects_blank_and_non_us_inputs(client):
    response = client.post(
        "/api/v1/fuel-route/",
        data={"start": "Toronto, ON", "finish": "Austin, TX"},
        content_type="application/json",
    )
    assert response.status_code in {400, 422}
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run:

```bash
.venv/bin/python -m pytest tests/unit/test_request_serializer.py tests/api/test_fuel_route_api.py -q
```

Expected: fail because the serializer does not yet reject zero/negative numeric options and the API does not yet distinguish invalid user input from provider failures.

- [ ] **Step 3: Implement the validation**

```python
from decimal import Decimal
from rest_framework import serializers


class FuelRouteRequestSerializer(serializers.Serializer):
    start = serializers.CharField()
    finish = serializers.CharField()
    mpg = serializers.DecimalField(max_digits=6, decimal_places=2, required=False, default=Decimal("10"))
    max_range_miles = serializers.DecimalField(max_digits=6, decimal_places=2, required=False, default=Decimal("500"))
    route_profile = serializers.CharField(required=False, default="driving-car")

    def validate(self, attrs):
        start = attrs["start"].strip()
        finish = attrs["finish"].strip()
        if not start or not finish:
            raise serializers.ValidationError("start and finish are required")
        if attrs["mpg"] <= 0:
            raise serializers.ValidationError({"mpg": "mpg must be greater than 0"})
        if attrs["max_range_miles"] <= 0:
            raise serializers.ValidationError({"max_range_miles": "max_range_miles must be greater than 0"})
        attrs["start"] = start
        attrs["finish"] = finish
        return attrs
```

```python
from rest_framework import status

from fuel_route.application.route_service import FuelRoutePlanningError, FuelRouteValidationError


class FuelRouteAPIView(APIView):
    def post(self, request):
        serializer = FuelRouteRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            result = build_route_result(
                start=serializer.validated_data["start"],
                finish=serializer.validated_data["finish"],
                mpg=serializer.validated_data["mpg"],
                max_range_miles=serializer.validated_data["max_range_miles"],
                route_profile=serializer.validated_data["route_profile"],
            )
        except FuelRouteValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        except (FuelRoutePlanningError, RuntimeError, LookupError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
```

- [ ] **Step 4: Run the tests and confirm they pass**

Run:

```bash
.venv/bin/python -m pytest tests/unit/test_request_serializer.py tests/api/test_fuel_route_api.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/fuel_route/api/serializers.py src/fuel_route/api/views.py tests/api/test_fuel_route_api.py tests/unit/test_request_serializer.py
git commit -m "fix(api): validate request bounds"
```

## Task 2: Reject impossible routes instead of returning empty successes

**Files:**
- Modify: `src/fuel_route/domain/optimizer.py`
- Modify: `src/fuel_route/application/route_service.py`
- Test: `tests/unit/test_optimizer.py`
- Test: `tests/unit/test_services.py`
- Test: `tests/integration/test_service_persistence.py`

- [ ] **Step 1: Write the failing tests**

```python
from decimal import Decimal

from fuel_route.domain.optimizer import greedy_fuel_plan


def test_greedy_marks_route_exhausted_when_no_station_is_reachable():
    plan = greedy_fuel_plan(
        total_distance_miles=900,
        mpg=10,
        max_range_miles=500,
        start_price=Decimal("4.00"),
        stations=[{"station_id": "a", "mile_marker": 650, "price": Decimal("3.50")}],
    )
    assert plan.exhausted_range is True
    assert plan.stops == []
```

```python
def test_build_route_result_raises_when_route_is_not_feasible(monkeypatch):
    monkeypatch.setattr(services, "geocode_query", lambda query: (Point(0, 0, srid=4326), {"provider": "ors"}))
    route_cache = SimpleNamespace(
        route_geometry=SimpleNamespace(coords=((0, 0), (1, 0))),
        distance_miles=800.0,
        route_geojson={"type": "FeatureCollection", "features": []},
    )
    monkeypatch.setattr(services, "get_or_create_route_cache", lambda *args, **kwargs: route_cache)
    monkeypatch.setattr(services, "match_stations_along_route", lambda *args, **kwargs: [])
    monkeypatch.setattr(services, "greedy_fuel_plan", lambda **kwargs: SimpleNamespace(total_fuel_cost=0, stops=[], exhausted_range=True))
    with pytest.raises(services.FuelRoutePlanningError):
        services.build_route_result(start="Dallas, TX", finish="Austin, TX", mpg=10, max_range_miles=500)
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run:

```bash
.venv/bin/python -m pytest tests/unit/test_optimizer.py tests/unit/test_services.py tests/integration/test_service_persistence.py -q
```

Expected: FAIL because the service currently persists empty results even when the plan is infeasible.

- [ ] **Step 3: Implement the feasibility check**

```python
class FuelRoutePlanningError(Exception):
    pass


class FuelRouteValidationError(Exception):
    pass


def build_route_result(
    *,
    start: str,
    finish: str,
    mpg: Decimal,
    max_range_miles: Decimal,
    route_profile: str = "driving-car",
):
    start_point, start_meta = geocode_query(start)
    finish_point, finish_meta = geocode_query(finish)
    route_cache = get_or_create_route_cache(start_point, finish_point, start, finish, route_profile=route_profile)
    route_line = route_cache.route_geometry
    stations = match_stations_along_route(FuelStation.objects.all(), route_line, corridor_miles=25.0)
    plan = greedy_fuel_plan(
        total_distance_miles=route_cache.distance_miles,
        mpg=float(mpg),
        max_range_miles=float(max_range_miles),
        start_price=Decimal("0.00"),
        stations=build_optimizer_station_payloads(stations),
    )
    if plan.exhausted_range:
        raise FuelRoutePlanningError(
            "No feasible fuel-stop plan exists for this route with the available stations and 500 mile range"
        )
    return _create_route_result(
        route_cache=route_cache,
        start=start,
        finish=finish,
        mpg=mpg,
        max_range_miles=max_range_miles,
        route_profile=route_profile,
        plan=plan,
        metadata=build_route_metadata(
            start_meta=start_meta,
            finish_meta=finish_meta,
            candidate_station_count=len(stations),
            route_profile=route_profile,
            exhausted_range=plan.exhausted_range,
        ),
    )
```

- [ ] **Step 4: Make the optimizer tests prove the route math**

```python
def test_greedy_prefers_cheaper_reachable_station():
    plan = greedy_fuel_plan(
        total_distance_miles=600,
        mpg=10,
        max_range_miles=500,
        start_price=Decimal("4.00"),
        stations=[
            {"station_id": "a", "mile_marker": 200, "price": Decimal("4.20")},
            {"station_id": "b", "mile_marker": 300, "price": Decimal("3.80")},
        ],
    )
    assert [stop.station_id for stop in plan.stops] == ["b"]
    assert plan.stops[0].gallons_purchased == 10
    assert plan.total_fuel_cost == Decimal("38.00")


def test_greedy_purchases_only_required_fuel_for_multistop_route():
    plan = greedy_fuel_plan(
        total_distance_miles=800,
        mpg=10,
        max_range_miles=500,
        start_price=Decimal("4.00"),
        stations=[
            {"station_id": "a", "mile_marker": 200, "price": Decimal("3.25")},
            {"station_id": "b", "mile_marker": 600, "price": Decimal("3.10")},
        ],
    )
    assert [stop.station_id for stop in plan.stops] == ["a", "b"]
    assert plan.stops[0].gallons_purchased == 10
    assert plan.stops[1].gallons_purchased == 20
```

- [ ] **Step 5: Run the tests and confirm they pass**

Run:

```bash
.venv/bin/python -m pytest tests/unit/test_optimizer.py tests/unit/test_services.py tests/integration/test_service_persistence.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/fuel_route/domain/optimizer.py src/fuel_route/application/route_service.py tests/unit/test_optimizer.py tests/unit/test_services.py tests/integration/test_service_persistence.py
git commit -m "fix(route): reject infeasible fuel plans"
```

## Task 3: Harden OpenRouteService response parsing

**Files:**
- Modify: `src/fuel_route/infrastructure/ors.py`
- Modify: `src/fuel_route/application/route_service.py`
- Test: `tests/unit/test_ors_client.py`
- Test: `tests/api/test_fuel_route_api.py`

- [ ] **Step 1: Write the failing tests**

```python
import pytest

from fuel_route.infrastructure.ors import OpenRouteServiceRouter


def test_router_raises_lookup_error_for_empty_feature_collection(monkeypatch):
    router = OpenRouteServiceRouter(api_key="k")
    router._client = SimpleNamespace(directions=lambda **kwargs: {"features": []})
    with pytest.raises(LookupError):
        router.route((-97.0, 32.0), (-96.0, 33.0))
```

```python
def test_router_raises_lookup_error_for_missing_summary(monkeypatch):
    router = OpenRouteServiceRouter(api_key="k")
    router._client = SimpleNamespace(directions=lambda **kwargs: {"features": [{"geometry": {"coordinates": [[-97.0, 32.0], [-96.0, 33.0]]}, "properties": {}}]})
    with pytest.raises(LookupError):
        router.route((-97.0, 32.0), (-96.0, 33.0))
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run:

```bash
.venv/bin/python -m pytest tests/unit/test_ors_client.py -q
```

Expected: FAIL because the client currently assumes the payload shape exists.

- [ ] **Step 3: Implement strict payload validation**

```python
class OpenRouteServiceRouter:
    def route(self, start, finish, profile="driving-car") -> RouteResult:
        if not self._client:
            raise RuntimeError("ORS_API_KEY is required for routing")
        payload = self._client.directions(coordinates=[start, finish], profile=profile, format="geojson")
        features = payload.get("features") or []
        if not features:
            raise LookupError("OpenRouteService returned no route")
        feature = features[0]
        geometry = feature.get("geometry", {})
        coordinates = geometry.get("coordinates") or []
        summary = feature.get("properties", {}).get("summary")
        if not coordinates or not summary:
            raise LookupError("OpenRouteService returned a malformed route payload")
        return RouteResult(
            distance_miles=summary["distance"] / 1609.344,
            duration_seconds=summary["duration"],
            geometry=[list(coord) for coord in coordinates],
            geojson=payload,
            provider="openrouteservice",
            raw_response=payload,
        )
```

- [ ] **Step 4: Run the tests and confirm they pass**

Run:

```bash
.venv/bin/python -m pytest tests/unit/test_ors_client.py tests/api/test_fuel_route_api.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/fuel_route/infrastructure/ors.py src/fuel_route/application/route_service.py tests/unit/test_ors_client.py tests/api/test_fuel_route_api.py
git commit -m "fix(ors): validate provider payloads"
```

## Task 4: Validate US locations before routing

**Files:**
- Modify: `src/fuel_route/infrastructure/ors.py`
- Modify: `src/fuel_route/application/route_service.py`
- Test: `tests/unit/test_ors_client.py`
- Test: `tests/api/test_fuel_route_api.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_geocoder_exposes_country_code():
    geocoder = OpenRouteServiceGeocoder(api_key="k")
    geocoder._client = SimpleNamespace(
        pelias_search=lambda text: {
            "features": [
                {
                    "geometry": {"coordinates": [-97.7431, 30.2672]},
                    "properties": {"country": "USA", "confidence": 0.98},
                }
            ]
        }
    )
    result = geocoder.geocode("Austin, TX")
    assert result.country_code == "US"
```

```python
def test_build_route_result_rejects_non_us_geocodes(monkeypatch):
    monkeypatch.setattr(services, "geocoder", lambda: SimpleNamespace(geocode=lambda q: SimpleNamespace(point=Point(0, 0, srid=4326), provider="ors", confidence=1.0, raw_response={}, status="success", country_code="CA")))
    with pytest.raises(services.FuelRouteValidationError):
        services.build_route_result(start="Toronto, ON", finish="Austin, TX", mpg=10, max_range_miles=500)
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run:

```bash
.venv/bin/python -m pytest tests/unit/test_ors_client.py tests/api/test_fuel_route_api.py -q
```

Expected: FAIL because the geocoder does not yet expose country information and the service does not reject non-US inputs.

- [ ] **Step 3: Wire country parsing through the geocoder**

```python
@dataclass(frozen=True)
class GeocodeResult:
    latitude: float
    longitude: float
    confidence: float | None
    provider: str
    raw_response: dict[str, Any]
    country_code: str | None = None
    status: str = "success"
```

```python
country = feature.get("properties", {}).get("country") or feature.get("properties", {}).get("country_code")
country_code = "US" if country in {"USA", "US"} else country
```

```python
def _validate_us_point(label: str, geocode_result) -> None:
    if getattr(geocode_result, "country_code", None) not in {"US", "USA"}:
        raise FuelRouteValidationError(f"{label} must resolve to a US location")
```

- [ ] **Step 4: Run the tests and confirm they pass**

Run:

```bash
.venv/bin/python -m pytest tests/unit/test_ors_client.py tests/api/test_fuel_route_api.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/fuel_route/infrastructure/ors.py src/fuel_route/application/route_service.py tests/unit/test_ors_client.py tests/api/test_fuel_route_api.py
git commit -m "fix(route): reject non-us locations"
```

## Task 5: Make CSV imports idempotent

**Files:**
- Modify: `src/fuel_route/models.py`
- Modify: `src/fuel_route/management/commands/import_fuel_prices.py`
- New migration in: `src/fuel_route/migrations/`
- Test: `tests/unit/test_import_command.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_import_command_reuses_import_row_for_same_source_and_opis_id(tmp_path, monkeypatch):
    from io import StringIO

    from django.core.management import call_command

    from fuel_route.models import FuelStationImportRow

    csv_path = tmp_path / "fuel.csv"
    csv_path.write_text(
        "OPIS_ID,NAME,COUNTRY,PRICE\nA1,Alpha,US,3.50\n",
        encoding="utf-8",
    )
    out = StringIO()
    call_command("import_fuel_prices", str(csv_path), stdout=out)
    call_command("import_fuel_prices", str(csv_path), stdout=out)
    assert FuelStationImportRow.objects.count() == 1
```

- [ ] **Step 2: Run the test and confirm it fails**

Run:

```bash
.venv/bin/python -m pytest tests/unit/test_import_command.py -q
```

Expected: FAIL because the command currently creates a new `FuelStationImportRow` for every row on every run.

- [ ] **Step 3: Add a uniqueness rule and use update_or_create**

```python
class FuelStationImportRow(TimeStampedModel):
    source_file = models.CharField(max_length=255)
    opis_id = models.CharField(max_length=64, db_index=True)
    raw_row = JSONField(default=dict)
    country_code = models.CharField(max_length=2, default="US", db_index=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        indexes = [models.Index(fields=["opis_id", "country_code"])]
        constraints = [
            models.UniqueConstraint(fields=["source_file", "opis_id"], name="uniq_import_row_source_file_opis_id"),
        ]
```

```python
import_row, _ = FuelStationImportRow.objects.update_or_create(
    source_file=csv_path,
    opis_id=opis_id,
    defaults={
        "raw_row": raw,
        "country_code": country,
        "is_active": country == "US",
    },
)
```

- [ ] **Step 4: Run migration and command tests**

Run:

```bash
.venv/bin/python manage.py makemigrations fuel_route
.venv/bin/python -m pytest tests/unit/test_import_command.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/fuel_route/models.py src/fuel_route/management/commands/import_fuel_prices.py src/fuel_route/migrations tests/unit/test_import_command.py
git commit -m "fix(import): dedupe csv import rows"
```

## Task 6: Strengthen optimizer and geospatial tests to match real behavior

**Files:**
- Modify: `tests/unit/test_optimizer.py`
- Modify: `tests/unit/test_station_matching.py`
- Modify: `tests/integration/test_postgis_station_matching.py`
- Modify: `tests/integration/test_service_persistence.py`
- New: `tests/unit/test_request_serializer.py`

- [ ] **Step 1: Write the missing edge-case tests**

```python
def test_exactly_500_mile_route_needs_no_stop():
    plan = greedy_fuel_plan(total_distance_miles=500, mpg=10, max_range_miles=500, start_price=Decimal("3.50"), stations=[])
    assert plan.stops == []
    assert plan.total_fuel_cost == Decimal("0.00")


def test_route_slightly_over_range_uses_one_stop():
    plan = greedy_fuel_plan(
        total_distance_miles=501,
        mpg=10,
        max_range_miles=500,
        start_price=Decimal("4.00"),
        stations=[{"station_id": "a", "mile_marker": 250, "price": Decimal("3.90")}],
    )
    assert len(plan.stops) == 1
```

```python
def test_station_matching_orders_by_route_position_and_excludes_far_stations():
    route = LineString((0.0, 0.0), (1.0, 0.0), srid=4326)
    start = FuelStation.objects.create(
        opis_id="A1",
        name="Near Start",
        city="Test City",
        state="TX",
        fuel_price_per_gallon=Decimal("3.50"),
        is_active=True,
        geocode_status=FuelStation.GeocodeStatus.SUCCESS,
        latitude=0.0,
        longitude=0.25,
        location=Point(0.25, 0.0, srid=4326),
    )
    end = FuelStation.objects.create(
        opis_id="A2",
        name="Near End",
        city="Test City",
        state="TX",
        fuel_price_per_gallon=Decimal("3.40"),
        is_active=True,
        geocode_status=FuelStation.GeocodeStatus.APPROXIMATE,
        latitude=0.0,
        longitude=0.75,
        location=Point(0.75, 0.01, srid=4326),
    )
    far = FuelStation.objects.create(
        opis_id="A3",
        name="Far Away",
        city="Test City",
        state="TX",
        fuel_price_per_gallon=Decimal("4.10"),
        is_active=True,
        geocode_status=FuelStation.GeocodeStatus.SUCCESS,
        latitude=5.0,
        longitude=5.0,
        location=Point(5.0, 5.0, srid=4326),
    )

    matches = match_stations_along_route(FuelStation.objects.all(), route, corridor_miles=25.0)
    assert [match.station_id for match in matches] == [str(start.public_id), str(end.public_id)]
    assert far.public_id not in {match.station_id for match in matches}
```

- [ ] **Step 2: Run the test slice and confirm failures where expected**

Run:

```bash
.venv/bin/python -m pytest tests/unit/test_optimizer.py tests/unit/test_station_matching.py tests/integration/test_postgis_station_matching.py -q
```

Expected: any new coverage gaps should fail until the edge-case assertions are implemented.

- [ ] **Step 3: Tighten the optimizer precision path if needed**

```python
from decimal import Decimal

def calculate_gallons_needed(miles: Decimal, mpg: Decimal) -> Decimal:
    return miles / mpg
```

Use `Decimal` for stop math, quantize stop cost to cents, and keep the persisted fields as `float` only where the schema currently requires it.

- [ ] **Step 4: Run the full local test slice**

Run:

```bash
.venv/bin/python -m pytest tests/unit tests/api -q
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add tests/unit/test_optimizer.py tests/unit/test_station_matching.py tests/integration/test_postgis_station_matching.py tests/integration/test_service_persistence.py tests/unit/test_request_serializer.py
git commit -m "test(route): cover edge cases and geometry"
```

## Verification Checklist

- `manage.py check` passes under `config.settings.test`.
- Unit tests for serializer, optimizer, ORS client, and station matching pass.
- API tests verify request validation, success, and impossible-route error mapping.
- Integration tests verify route cache reuse, stop persistence, and PostGIS filtering.
- CSV import tests prove repeat runs do not duplicate import rows.
- No production behavior depends on the deleted compatibility shims.
