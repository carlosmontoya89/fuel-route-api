import uuid

from django.contrib.gis.db import models
from django.db.models import JSONField


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class FuelStationImportRow(TimeStampedModel):
    source_file = models.CharField(max_length=255)
    opis_id = models.CharField(max_length=64, db_index=True)
    raw_row = JSONField(default=dict)
    country_code = models.CharField(max_length=2, default="US", db_index=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        indexes = [models.Index(fields=["opis_id", "country_code"])]


class FuelStation(TimeStampedModel):
    class GeocodeStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCESS = "success", "Success"
        APPROXIMATE = "approximate", "Approximate"
        FAILED = "failed", "Failed"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    opis_id = models.CharField(max_length=64, unique=True, db_index=True)
    name = models.CharField(max_length=255)
    address_line_1 = models.CharField(max_length=255, blank=True, default="")
    address_line_2 = models.CharField(max_length=255, blank=True, default="")
    city = models.CharField(max_length=128, blank=True, default="")
    state = models.CharField(max_length=64, blank=True, default="")
    postal_code = models.CharField(max_length=32, blank=True, default="")
    country_code = models.CharField(max_length=2, default="US", db_index=True)
    fuel_price_per_gallon = models.DecimalField(max_digits=8, decimal_places=3)
    is_active = models.BooleanField(default=True, db_index=True)
    geocode_status = models.CharField(max_length=16, choices=GeocodeStatus.choices, default=GeocodeStatus.PENDING, db_index=True)
    geocode_provider = models.CharField(max_length=64, blank=True, default="")
    geocode_confidence = models.FloatField(null=True, blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    location = models.PointField(srid=4326, null=True, blank=True, geography=True)
    import_row = models.OneToOneField(FuelStationImportRow, on_delete=models.SET_NULL, null=True, blank=True, related_name="station")
    raw_payload = JSONField(default=dict)

    class Meta:
        indexes = [
            models.Index(fields=["is_active", "country_code"]),
            models.Index(fields=["geocode_status", "is_active"]),
            models.Index(fields=["country_code", "opis_id"]),
            models.Index(fields=["fuel_price_per_gallon"]),
            models.Index(fields=["location"]),
        ]


class LocationCache(TimeStampedModel):
    query_hash = models.CharField(max_length=128, unique=True, db_index=True)
    normalized_query = models.CharField(max_length=512, db_index=True)
    provider = models.CharField(max_length=64)
    latitude = models.FloatField()
    longitude = models.FloatField()
    location = models.PointField(srid=4326, geography=True)
    confidence = models.FloatField(null=True, blank=True)
    raw_response = JSONField(default=dict)
    status = models.CharField(max_length=16, default="success")


class RouteCache(TimeStampedModel):
    cache_key = models.CharField(max_length=255, unique=True, db_index=True)
    start_label = models.CharField(max_length=255)
    finish_label = models.CharField(max_length=255)
    start_location = models.PointField(srid=4326, geography=True)
    finish_location = models.PointField(srid=4326, geography=True)
    route_geometry = models.LineStringField(srid=4326, geography=True)
    route_geojson = JSONField(default=dict)
    distance_miles = models.FloatField()
    duration_seconds = models.FloatField()
    provider = models.CharField(max_length=64)
    raw_response = JSONField(default=dict)

    class Meta:
        indexes = [models.Index(fields=["cache_key"])]


class FuelRouteResult(TimeStampedModel):
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    route_cache = models.ForeignKey(RouteCache, on_delete=models.PROTECT, related_name="results")
    start_text = models.CharField(max_length=255)
    finish_text = models.CharField(max_length=255)
    total_distance_miles = models.FloatField()
    total_fuel_cost = models.DecimalField(max_digits=12, decimal_places=2)
    fuel_stops_count = models.PositiveIntegerField(default=0)
    optimizer_version = models.CharField(max_length=32, default="greedy-v1")
    input_payload = JSONField(default=dict)
    metadata = JSONField(default=dict)
    route_geojson = JSONField(default=dict)


class FuelRouteStop(TimeStampedModel):
    result = models.ForeignKey(FuelRouteResult, on_delete=models.CASCADE, related_name="stops")
    station = models.ForeignKey(FuelStation, on_delete=models.PROTECT, related_name="route_stops")
    stop_order = models.PositiveIntegerField()
    mile_marker = models.FloatField()
    gallons_purchased = models.FloatField()
    fuel_price_per_gallon = models.DecimalField(max_digits=8, decimal_places=3)
    stop_cost = models.DecimalField(max_digits=12, decimal_places=2)
    location = models.PointField(srid=4326, null=True, blank=True, geography=True)

    class Meta:
        ordering = ["stop_order"]
        constraints = [
            models.UniqueConstraint(fields=["result", "stop_order"], name="uniq_result_stop_order"),
        ]
