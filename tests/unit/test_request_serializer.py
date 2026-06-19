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


def test_request_serializer_trims_start_and_finish():
    serializer = FuelRouteRequestSerializer(
        data={
            "start": "  Dallas, TX  ",
            "finish": "  Austin, Texas  ",
            "mpg": "10",
            "max_range_miles": "500",
        }
    )

    assert serializer.is_valid() is True
    assert serializer.validated_data["start"] == "Dallas, TX"
    assert serializer.validated_data["finish"] == "Austin, Texas"


def test_request_serializer_rejects_explicit_foreign_country():
    serializer = FuelRouteRequestSerializer(
        data={
            "start": "Toronto, ON, Canada",
            "finish": "Austin, TX",
            "mpg": "10",
            "max_range_miles": "500",
        }
    )

    assert serializer.is_valid() is False
    assert "start" in serializer.errors


def test_request_serializer_rejects_canadian_province_style_input():
    serializer = FuelRouteRequestSerializer(
        data={
            "start": "Toronto, Ontario",
            "finish": "Austin, TX",
            "mpg": "10",
            "max_range_miles": "500",
        }
    )

    assert serializer.is_valid() is False
    assert "start" in serializer.errors


def test_request_serializer_rejects_single_token_foreign_input():
    serializer = FuelRouteRequestSerializer(
        data={
            "start": "Canada",
            "finish": "Austin, TX",
            "mpg": "10",
            "max_range_miles": "500",
        }
    )

    assert serializer.is_valid() is False
    assert "start" in serializer.errors
