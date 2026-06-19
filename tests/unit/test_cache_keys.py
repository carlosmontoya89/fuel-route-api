from fuel_route.domain.cache_keys import location_cache_key, route_cache_key


def test_route_key_is_deterministic():
    a = route_cache_key({"lat": 1, "lon": 2}, {"lat": 3, "lon": 4}, {"profile": "driving-car"})
    b = route_cache_key({"lon": 2, "lat": 1}, {"lon": 4, "lat": 3}, {"profile": "driving-car"})
    assert a == b


def test_route_key_changes_when_profile_changes():
    a = route_cache_key({"lat": 1, "lon": 2}, {"lat": 3, "lon": 4}, {"profile": "driving-car"})
    b = route_cache_key({"lat": 1, "lon": 2}, {"lat": 3, "lon": 4}, {"profile": "cycling-regular"})
    assert a != b


def test_location_key_normalizes_whitespace():
    assert location_cache_key("  New   York, NY ", "ors") == location_cache_key("new york, ny", "ors")
