from app.core.constants import CITY_CENTRES
from app.core.geo import haversine_km
from app.models.catalog import Restaurant
from app.models.user import User


def user_origin(user: User) -> tuple[float, float]:
    """Where the food is going: the default address, else the centre of the user's city."""
    address = user.default_address
    if address is not None:
        return address.lat, address.lng
    return CITY_CENTRES[user.city]


def distance_to(user: User, restaurant: Restaurant) -> float:
    lat, lng = user_origin(user)
    return haversine_km(lat, lng, restaurant.lat, restaurant.lng)
