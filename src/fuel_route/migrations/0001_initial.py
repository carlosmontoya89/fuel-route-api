from django.db import migrations
from django.contrib.gis.db import models
import django.db.models.deletion
import django.utils.timezone
import uuid


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="FuelStationImportRow",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("source_file", models.CharField(max_length=255)),
                ("opis_id", models.CharField(db_index=True, max_length=64)),
                ("raw_row", models.JSONField(default=dict)),
                ("country_code", models.CharField(db_index=True, default="US", max_length=2)),
                ("is_active", models.BooleanField(default=True)),
            ],
            options={
                "indexes": [models.Index(fields=["opis_id", "country_code"], name="fuel_route__opis_id_0f8d63_idx")],
            },
        ),
        migrations.CreateModel(
            name="LocationCache",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("query_hash", models.CharField(db_index=True, max_length=128, unique=True)),
                ("normalized_query", models.CharField(db_index=True, max_length=512)),
                ("provider", models.CharField(max_length=64)),
                ("latitude", models.FloatField()),
                ("longitude", models.FloatField()),
                ("location", models.PointField(srid=4326, geography=True)),
                ("confidence", models.FloatField(blank=True, null=True)),
                ("raw_response", models.JSONField(default=dict)),
                ("status", models.CharField(default="success", max_length=16)),
            ],
        ),
        migrations.CreateModel(
            name="RouteCache",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("cache_key", models.CharField(db_index=True, max_length=255, unique=True)),
                ("start_label", models.CharField(max_length=255)),
                ("finish_label", models.CharField(max_length=255)),
                ("start_location", models.PointField(srid=4326, geography=True)),
                ("finish_location", models.PointField(srid=4326, geography=True)),
                ("route_geometry", models.LineStringField(srid=4326, geography=True)),
                ("route_geojson", models.JSONField(default=dict)),
                ("distance_miles", models.FloatField()),
                ("duration_seconds", models.FloatField()),
                ("provider", models.CharField(max_length=64)),
                ("raw_response", models.JSONField(default=dict)),
            ],
            options={
                "indexes": [models.Index(fields=["cache_key"], name="fuel_route__cache_ke_b84d15_idx")],
            },
        ),
        migrations.CreateModel(
            name="FuelRouteResult",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("public_id", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("start_text", models.CharField(max_length=255)),
                ("finish_text", models.CharField(max_length=255)),
                ("total_distance_miles", models.FloatField()),
                ("total_fuel_cost", models.DecimalField(decimal_places=2, max_digits=12)),
                ("fuel_stops_count", models.PositiveIntegerField(default=0)),
                ("optimizer_version", models.CharField(default="greedy-v1", max_length=32)),
                ("input_payload", models.JSONField(default=dict)),
                ("metadata", models.JSONField(default=dict)),
                ("route_geojson", models.JSONField(default=dict)),
                ("route_cache", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="results", to="fuel_route.routecache")),
            ],
        ),
        migrations.CreateModel(
            name="FuelStation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("public_id", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("opis_id", models.CharField(db_index=True, max_length=64, unique=True)),
                ("name", models.CharField(max_length=255)),
                ("address_line_1", models.CharField(blank=True, default="", max_length=255)),
                ("address_line_2", models.CharField(blank=True, default="", max_length=255)),
                ("city", models.CharField(blank=True, default="", max_length=128)),
                ("state", models.CharField(blank=True, default="", max_length=64)),
                ("postal_code", models.CharField(blank=True, default="", max_length=32)),
                ("country_code", models.CharField(db_index=True, default="US", max_length=2)),
                ("fuel_price_per_gallon", models.DecimalField(decimal_places=3, max_digits=8)),
                ("is_active", models.BooleanField(db_index=True, default=True)),
                ("geocode_status", models.CharField(choices=[("pending", "Pending"), ("success", "Success"), ("approximate", "Approximate"), ("failed", "Failed")], db_index=True, default="pending", max_length=16)),
                ("geocode_provider", models.CharField(blank=True, default="", max_length=64)),
                ("geocode_confidence", models.FloatField(blank=True, null=True)),
                ("latitude", models.FloatField(blank=True, null=True)),
                ("longitude", models.FloatField(blank=True, null=True)),
                ("location", models.PointField(blank=True, geography=True, null=True, srid=4326)),
                ("raw_payload", models.JSONField(default=dict)),
                ("import_row", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="station", to="fuel_route.fuelstationimportrow")),
            ],
            options={
                "indexes": [
                    models.Index(fields=["is_active", "country_code"], name="fuel_route__is_acti_6d3a4d_idx"),
                    models.Index(fields=["geocode_status", "is_active"], name="fuel_route__geocod_6da8f1_idx"),
                    models.Index(fields=["country_code", "opis_id"], name="fuel_route__country_e1b8ed_idx"),
                    models.Index(fields=["fuel_price_per_gallon"], name="fuel_route__fuel_pr_0dcf8d_idx"),
                    models.Index(fields=["location"], name="fuel_route__locatio_2ec0f1_idx"),
                ],
            },
        ),
        migrations.CreateModel(
            name="FuelRouteStop",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("stop_order", models.PositiveIntegerField()),
                ("mile_marker", models.FloatField()),
                ("gallons_purchased", models.FloatField()),
                ("fuel_price_per_gallon", models.DecimalField(decimal_places=3, max_digits=8)),
                ("stop_cost", models.DecimalField(decimal_places=2, max_digits=12)),
                ("location", models.PointField(blank=True, geography=True, null=True, srid=4326)),
                ("result", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="stops", to="fuel_route.fuelrouteresult")),
                ("station", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="route_stops", to="fuel_route.fuelstation")),
            ],
            options={"ordering": ["stop_order"]},
        ),
        migrations.AddConstraint(
            model_name="fuelroutestop",
            constraint=models.UniqueConstraint(fields=("result", "stop_order"), name="uniq_result_stop_order"),
        ),
    ]
