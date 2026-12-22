"""Distance and delivery-time maths. Pure functions: no database, easy to test."""

import math

EARTH_RADIUS_KM = 6371.0088
MINUTES_PER_KM = 3.0  # about 20 km/h, a delivery rider in city traffic
MIN_TRAVEL_MINUTES = 5  # even next door takes time to hand over
MAX_TRAVEL_MINUTES = 90  # service-area ceiling, so far-away restaurants don't give absurd ETAs


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two points on Earth, in kilometres."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = phi2 - phi1
    d_lambda = math.radians(lng2 - lng1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def travel_minutes(distance_km: float) -> int:
    """Distance-based travel time, rounded up and clamped to [MIN, MAX]."""
    return max(MIN_TRAVEL_MINUTES, min(MAX_TRAVEL_MINUTES, math.ceil(distance_km * MINUTES_PER_KM)))


def delivery_eta(prep_minutes: int, distance_km: float) -> int:
    """Delivery ETA = preparation time + distance-based travel time (as the brief defines it)."""
    return prep_minutes + travel_minutes(distance_km)