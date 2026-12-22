"""Read the real dataset so tests pick dishes by property instead of hard-coding ids."""

import json
from functools import cache

from app.core.config import settings


@cache
def restaurants() -> dict[str, dict]:
    path = settings.resolved_data_dir() / "restaurants.json"
    return {r["id"]: r for r in json.loads(path.read_text(encoding="utf-8"))}


@cache
def dishes() -> list[dict]:
    path = settings.resolved_data_dir() / "dishes.json"
    return json.loads(path.read_text(encoding="utf-8"))


def dishes_of(restaurant_id: str) -> list[dict]:
    return [d for d in dishes() if d["restaurant_id"] == restaurant_id]


def open_restaurant(city: str, skip: tuple[str, ...] = ()) -> str:
    """The first open restaurant in a city (not in `skip`)."""
    return next(
        r["id"]
        for r in restaurants().values()
        if r["city"] == city and r["is_open"] and r["id"] not in skip
    )


def closed_restaurant(city: str) -> str:
    return next(r["id"] for r in restaurants().values() if r["city"] == city and not r["is_open"])


def safe_veg_dish(restaurant_id: str) -> dict:
    """A plain veg dish with no allergens: safe for any veg user."""
    return next(
        d for d in dishes_of(restaurant_id) if d["veg_type"] == "veg" and not d["allergens"]
    )
