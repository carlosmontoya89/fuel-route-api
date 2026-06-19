from shapely.geometry import LineString, Point

from fuel_route.domain.geometry import meters_to_miles, route_mile_marker, shapely_line_from_coords


def test_route_mile_marker_increases_along_route():
    route = shapely_line_from_coords([(-97.0, 32.0), (-96.0, 33.0)])
    marker = route_mile_marker(route, Point(-96.5, 32.5))
    assert marker.mile_marker > 0
    assert marker.distance_from_route_miles >= 0


def test_meters_to_miles_uses_the_expected_conversion_factor():
    assert meters_to_miles(1609.344) == 1.0
