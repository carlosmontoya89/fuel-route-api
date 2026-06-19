from decimal import Decimal

from rest_framework import serializers

from .models import FuelRouteResult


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
        attrs["start"] = start
        attrs["finish"] = finish
        return attrs


class FuelStopSerializer(serializers.Serializer):
    station_id = serializers.UUIDField()
    opis_id = serializers.CharField()
    name = serializers.CharField()
    mile_marker = serializers.FloatField()
    gallons_purchased = serializers.FloatField()
    fuel_price_per_gallon = serializers.DecimalField(max_digits=8, decimal_places=3)
    stop_cost = serializers.DecimalField(max_digits=12, decimal_places=2)
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()


class FuelRouteResponseSerializer(serializers.Serializer):
    result_id = serializers.UUIDField()
    start = serializers.CharField()
    finish = serializers.CharField()
    total_distance_miles = serializers.FloatField()
    total_fuel_cost = serializers.DecimalField(max_digits=12, decimal_places=2)
    fuel_stops_count = serializers.IntegerField()
    route = serializers.DictField()
    fuel_stops = FuelStopSerializer(many=True)
    map = serializers.DictField()
    meta = serializers.DictField()


def build_fuel_route_response_payload(result: FuelRouteResult) -> dict:
    stops = []
    for stop in result.stops.select_related("station").all():
        stops.append(
            {
                "station_id": stop.station.public_id,
                "opis_id": stop.station.opis_id,
                "name": stop.station.name,
                "mile_marker": stop.mile_marker,
                "gallons_purchased": stop.gallons_purchased,
                "fuel_price_per_gallon": stop.fuel_price_per_gallon,
                "stop_cost": stop.stop_cost,
                "latitude": stop.station.latitude,
                "longitude": stop.station.longitude,
            }
        )
    return {
        "result_id": result.public_id,
        "start": result.start_text,
        "finish": result.finish_text,
        "total_distance_miles": result.total_distance_miles,
        "total_fuel_cost": result.total_fuel_cost,
        "fuel_stops_count": result.fuel_stops_count,
        "route": result.route_geojson,
        "fuel_stops": stops,
        "map": result.route_geojson,
        "meta": result.metadata,
    }
