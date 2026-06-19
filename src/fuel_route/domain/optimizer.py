from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP


@dataclass(frozen=True)
class FuelStopPlan:
    station_id: str
    mile_marker: float
    gallons_purchased: float
    fuel_price_per_gallon: Decimal
    stop_cost: Decimal


@dataclass(frozen=True)
class FuelPlan:
    total_distance_miles: float
    total_fuel_cost: Decimal
    stops: list[FuelStopPlan]
    exhausted_range: bool = False


def calculate_gallons_needed(miles: float, mpg: float) -> float:
    return miles / mpg


def _reachable_stations(ordered_stations: list[dict], current_mile: float, max_range_miles: float) -> list[dict]:
    return [
        station
        for station in ordered_stations
        if current_mile < station["mile_marker"] <= current_mile + max_range_miles
    ]


def _choose_next_station(reachable_stations: list[dict], current_price: Decimal) -> dict:
    cheaper_ahead = [station for station in reachable_stations if station["price"] <= current_price]
    return cheaper_ahead[0] if cheaper_ahead else min(reachable_stations, key=lambda item: item["price"])


def _build_stop_plan(
    selected_stations: list[dict],
    *,
    total_distance_miles: float,
    mpg: float,
    max_range_miles: float,
) -> tuple[list[FuelStopPlan], Decimal]:
    stops: list[FuelStopPlan] = []
    total_cost = Decimal("0.00")
    fuel_in_tank = max_range_miles / mpg
    current_mile = 0.0

    for index, station in enumerate(selected_stations):
        travel_distance = station["mile_marker"] - current_mile
        fuel_in_tank = max(0.0, fuel_in_tank - calculate_gallons_needed(travel_distance, mpg))

        next_target_mile = total_distance_miles
        if index + 1 < len(selected_stations):
            next_target_mile = selected_stations[index + 1]["mile_marker"]

        fuel_needed_to_next_target = calculate_gallons_needed(next_target_mile - station["mile_marker"], mpg)
        gallons_to_purchase = max(0.0, fuel_needed_to_next_target - fuel_in_tank)
        gallons_decimal = Decimal(str(gallons_to_purchase))
        stop_cost = (gallons_decimal * station["price"]).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        stops.append(
            FuelStopPlan(
                station_id=str(station["station_id"]),
                mile_marker=station["mile_marker"],
                gallons_purchased=float(gallons_decimal),
                fuel_price_per_gallon=station["price"],
                stop_cost=stop_cost,
            )
        )
        total_cost += stop_cost
        fuel_in_tank = fuel_in_tank + float(gallons_decimal) - fuel_needed_to_next_target
        current_mile = station["mile_marker"]

    return stops, total_cost


def greedy_fuel_plan(
    *,
    total_distance_miles: float,
    mpg: float,
    max_range_miles: float,
    start_price: Decimal,
    stations: list[dict],
) -> FuelPlan:
    if total_distance_miles <= max_range_miles:
        return FuelPlan(total_distance_miles=total_distance_miles, total_fuel_cost=Decimal("0.00"), stops=[])

    ordered = sorted(stations, key=lambda item: item["mile_marker"])
    current_mile = 0.0
    current_price = start_price
    selected_stations: list[dict] = []

    while current_mile + max_range_miles < total_distance_miles:
        reachable = _reachable_stations(ordered, current_mile, max_range_miles)
        if not reachable:
            return FuelPlan(
                total_distance_miles=total_distance_miles,
                total_fuel_cost=Decimal("0.00"),
                stops=[],
                exhausted_range=True,
            )

        chosen = _choose_next_station(reachable, current_price)
        selected_stations.append(chosen)
        current_mile = chosen["mile_marker"]
        current_price = chosen["price"]

    stops, total_cost = _build_stop_plan(
        selected_stations,
        total_distance_miles=total_distance_miles,
        mpg=mpg,
        max_range_miles=max_range_miles,
    )

    return FuelPlan(total_distance_miles=total_distance_miles, total_fuel_cost=total_cost, stops=stops)

