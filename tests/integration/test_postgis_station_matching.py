from __future__ import annotations

from decimal import Decimal

import pytest
from django.contrib.gis.geos import LineString, Point

from fuel_route.models import FuelStation
from fuel_route.domain.station_matching import match_stations_along_route


pytestmark = pytest.mark.django_db(transaction=True)


def test_match_stations_along_route_uses_postgis_and_orders_by_route_position():
    route = LineString((0.0, 0.0), (1.0, 0.0), srid=4326)

    near_start = FuelStation.objects.create(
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
    near_end = FuelStation.objects.create(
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
    far_away = FuelStation.objects.create(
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

    assert [match.station_id for match in matches] == [str(near_start.public_id), str(near_end.public_id)]
    assert matches[0].mile_marker < matches[1].mile_marker
    assert far_away.public_id not in {match.station_id for match in matches}
