import pytest

from app.core.geo import (
    MAX_TRAVEL_MINUTES,
    MIN_TRAVEL_MINUTES,
    delivery_eta,
    haversine_km,
    travel_minutes,
)


def test_haversine_zero_and_known_distances():
    assert haversine_km(12.97, 77.59, 12.97, 77.59) == 0
    # one degree of longitude at the equator is about 111.2 km
    assert haversine_km(0, 0, 0, 1) == pytest.approx(111.19, abs=0.1)
    # Bengaluru to Mumbai is roughly 845 km as the crow flies
    assert haversine_km(12.9716, 77.5946, 19.0760, 72.8777) == pytest.approx(845, abs=15)


def test_haversine_is_symmetric():
    a = haversine_km(12.97, 77.59, 13.04, 77.61)
    b = haversine_km(13.04, 77.61, 12.97, 77.59)
    assert a == pytest.approx(b)


@pytest.mark.parametrize(
    ("km", "expected"),
    [
        (0, MIN_TRAVEL_MINUTES),  # next door still takes time to hand over
        (1, MIN_TRAVEL_MINUTES),  # 3 min, raised to the minimum
        (2, 6),
        (2.1, 7),  # rounded up
        (10, 30),
        (5000, MAX_TRAVEL_MINUTES),  # far away is capped
    ],
)
def test_travel_minutes(km, expected):
    assert travel_minutes(km) == expected


def test_delivery_eta_is_prep_plus_travel():
    assert delivery_eta(20, 10) == 50
    assert delivery_eta(10, 0) == 10 + MIN_TRAVEL_MINUTES
