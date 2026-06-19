from decimal import Decimal

from fuel_route.domain.optimizer import greedy_fuel_plan


def test_under_range_requires_no_stops():
    plan = greedy_fuel_plan(
        total_distance_miles=200,
        mpg=10,
        max_range_miles=500,
        start_price=Decimal("3.50"),
        stations=[],
    )
    assert plan.stops == []
    assert plan.total_fuel_cost == Decimal("0.00")
    assert plan.exhausted_range is False


def test_unreachable_route_marks_exhausted_range():
    plan = greedy_fuel_plan(
        total_distance_miles=900,
        mpg=10,
        max_range_miles=500,
        start_price=Decimal("3.50"),
        stations=[],
    )

    assert plan.stops == []
    assert plan.exhausted_range is True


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
    assert plan.stops[0].station_id == "b"
    assert plan.stops[0].gallons_purchased == 10
    assert plan.stops[0].stop_cost == Decimal("38.00")


def test_greedy_accounts_for_remaining_fuel_at_stop():
    plan = greedy_fuel_plan(
        total_distance_miles=600,
        mpg=10,
        max_range_miles=500,
        start_price=Decimal("4.00"),
        stations=[
            {"station_id": "a", "mile_marker": 400, "price": Decimal("3.50")},
        ],
    )

    assert len(plan.stops) == 1
    assert plan.stops[0].station_id == "a"
    assert plan.stops[0].gallons_purchased == 10
    assert plan.stops[0].stop_cost == Decimal("35.00")


def test_greedy_carries_fuel_between_multiple_stops():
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
