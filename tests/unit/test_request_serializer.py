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
