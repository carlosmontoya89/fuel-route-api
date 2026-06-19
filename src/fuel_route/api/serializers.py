from decimal import Decimal

from rest_framework import serializers

from fuel_route.models import FuelRouteResult


US_STATE_CODES = {
    "AL",
    "AK",
    "AZ",
    "AR",
    "CA",
    "CO",
    "CT",
    "DE",
    "FL",
    "GA",
    "HI",
    "ID",
    "IL",
    "IN",
    "IA",
    "KS",
    "KY",
    "LA",
    "ME",
    "MD",
    "MA",
    "MI",
    "MN",
    "MS",
    "MO",
    "MT",
    "NE",
    "NV",
    "NH",
    "NJ",
    "NM",
    "NY",
    "NC",
    "ND",
    "OH",
    "OK",
    "OR",
    "PA",
    "RI",
    "SC",
    "SD",
    "TN",
    "TX",
    "UT",
    "VT",
    "VA",
    "WA",
    "WV",
    "WI",
    "WY",
    "DC",
}

US_STATE_NAMES = {
    "ALABAMA": "AL",
    "ALASKA": "AK",
    "ARIZONA": "AZ",
    "ARKANSAS": "AR",
    "CALIFORNIA": "CA",
    "COLORADO": "CO",
    "CONNECTICUT": "CT",
    "DELAWARE": "DE",
    "FLORIDA": "FL",
    "GEORGIA": "GA",
    "HAWAII": "HI",
    "IDAHO": "ID",
    "ILLINOIS": "IL",
    "INDIANA": "IN",
    "IOWA": "IA",
    "KANSAS": "KS",
    "KENTUCKY": "KY",
    "LOUISIANA": "LA",
    "MAINE": "ME",
    "MARYLAND": "MD",
    "MASSACHUSETTS": "MA",
    "MICHIGAN": "MI",
    "MINNESOTA": "MN",
    "MISSISSIPPI": "MS",
    "MISSOURI": "MO",
    "MONTANA": "MT",
    "NEBRASKA": "NE",
    "NEVADA": "NV",
    "NEW HAMPSHIRE": "NH",
    "NEW JERSEY": "NJ",
    "NEW MEXICO": "NM",
    "NEW YORK": "NY",
    "NORTH CAROLINA": "NC",
    "NORTH DAKOTA": "ND",
    "OHIO": "OH",
    "OKLAHOMA": "OK",
    "OREGON": "OR",
    "PENNSYLVANIA": "PA",
    "RHODE ISLAND": "RI",
    "SOUTH CAROLINA": "SC",
    "SOUTH DAKOTA": "SD",
    "TENNESSEE": "TN",
    "TEXAS": "TX",
    "UTAH": "UT",
    "VERMONT": "VT",
    "VIRGINIA": "VA",
    "WASHINGTON": "WA",
    "WEST VIRGINIA": "WV",
    "WISCONSIN": "WI",
    "WYOMING": "WY",
    "DISTRICT OF COLUMBIA": "DC",
}

NON_US_COUNTRY_TOKENS = {
    "CANADA",
    "MEXICO",
    "UNITED KINGDOM",
    "UK",
    "GREAT BRITAIN",
    "ENGLAND",
    "SCOTLAND",
    "WALES",
    "IRELAND",
    "FRANCE",
    "GERMANY",
    "SPAIN",
    "ITALY",
    "BRAZIL",
    "ARGENTINA",
    "COLOMBIA",
    "PERU",
    "CHILE",
    "JAPAN",
    "CHINA",
    "INDIA",
    "AUSTRALIA",
}

NON_US_REGION_TOKENS = {
    "AB",
    "ALBERTA",
    "BC",
    "BRITISH COLUMBIA",
    "MB",
    "MANITOBA",
    "NB",
    "NEW BRUNSWICK",
    "NL",
    "NEWFOUNDLAND AND LABRADOR",
    "NS",
    "NOVA SCOTIA",
    "NT",
    "NORTHWEST TERRITORIES",
    "NU",
    "NUNAVUT",
    "ON",
    "ONTARIO",
    "PE",
    "PRINCE EDWARD ISLAND",
    "QC",
    "QUEBEC",
    "SK",
    "SASKATCHEWAN",
    "YT",
    "YUKON",
}


class FuelRouteRequestSerializer(serializers.Serializer):
    start = serializers.CharField()
    finish = serializers.CharField()
    mpg = serializers.DecimalField(max_digits=6, decimal_places=2, required=False, default=Decimal("10"))
    max_range_miles = serializers.DecimalField(max_digits=6, decimal_places=2, required=False, default=Decimal("500"))
    route_profile = serializers.CharField(required=False, default="driving-car")

    def _validate_location(self, value: str, field_name: str) -> str:
        normalized = value.strip()
        if not normalized:
            return normalized

        parts = [part.strip() for part in normalized.split(",") if part.strip()]
        if len(parts) == 1:
            location_hint = parts[0].upper()
            if location_hint in NON_US_COUNTRY_TOKENS or location_hint in NON_US_REGION_TOKENS:
                raise serializers.ValidationError(f"{field_name} must be a US location")
            return normalized
        if len(parts) >= 2:
            location_hint = parts[-1].upper()
            if location_hint in NON_US_COUNTRY_TOKENS or location_hint in NON_US_REGION_TOKENS:
                raise serializers.ValidationError(f"{field_name} must be a US location")
            if location_hint in US_STATE_CODES or location_hint in US_STATE_NAMES:
                return normalized
        return normalized

    def validate_start(self, value: str) -> str:
        return self._validate_location(value, "start")

    def validate_finish(self, value: str) -> str:
        return self._validate_location(value, "finish")

    def validate_mpg(self, value: Decimal) -> Decimal:
        if value <= 0:
            raise serializers.ValidationError("mpg must be greater than 0")
        return value

    def validate_max_range_miles(self, value: Decimal) -> Decimal:
        if value <= 0:
            raise serializers.ValidationError("max_range_miles must be greater than 0")
        return value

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
