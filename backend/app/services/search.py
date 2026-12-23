"""Restaurant search and menus.

Every result is filtered through the user's own diet and allergens: an unsafe dish is never
offered. The caller can only narrow the results further, never widen them.

The dataset is small (about 20 restaurants per city), so we load a city and filter in Python.
That keeps ONE rule for safety (`dish_conflicts`) shared with the cart. For a much bigger
catalogue you would push these filters into SQL and use PostGIS for distance.
"""

from collections import defaultdict
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import not_found
from app.core.geo import delivery_eta, haversine_km, travel_minutes
from app.core.sanitize import REMOVED, sanitize_text
from app.models.catalog import Dish, Restaurant
from app.models.user import User
from app.schemas.catalog import (
    AppliedFilters,
    DishFilterParams,
    DishOut,
    MenuOut,
    MenuParams,
    RestaurantOut,
    SearchHit,
    SearchOut,
    SearchParams,
)
from app.services.dietary import dish_conflicts
from app.services.location import distance_to, user_origin


def restaurant_out(r: Restaurant, distance_km: float) -> RestaurantOut:
    """The one place a restaurant becomes API output (so output rules live in one spot)."""
    description, flagged = sanitize_text(r.description)
    name, name_flagged = sanitize_text(r.name)
    return RestaurantOut(
        id=r.id,
        name=name or REMOVED,
        city=r.city,
        cuisine=r.cuisine,
        description=description,
        description_flagged=flagged or name_flagged,
        rating=r.rating,
        price_band=r.price_band,
        open_hours=r.open_hours,
        is_open=r.is_open,
        distance_km=round(distance_km, 1),
        travel_minutes=travel_minutes(distance_km),
    )


def dish_out(d: Dish, distance_km: float, conflicts: list[str] | None = None) -> DishOut:
    return DishOut(
        id=d.id,
        restaurant_id=d.restaurant_id,
        name=sanitize_text(d.name)[0] or REMOVED,
        veg_type=d.veg_type,
        jain_friendly=d.jain_friendly,
        spice_level=d.spice_level,
        allergens=list(d.allergens),
        price=d.price,
        prep_minutes=d.prep_minutes,
        rating=d.rating,
        eta_minutes=delivery_eta(d.prep_minutes, distance_km),
        conflicts=conflicts or [],
    )


def _matches_request(d: Dish, p: DishFilterParams) -> bool:
    """The filters the caller asked for (separate from the always-on safety rules)."""
    if p.veg_only and d.veg_type != "veg":
        return False
    if p.max_price is not None and d.price > p.max_price:
        return False
    if p.min_spice is not None and d.spice_level < p.min_spice:
        return False
    if p.max_spice is not None and d.spice_level > p.max_spice:
        return False
    return not set(p.exclude_allergens) & set(d.allergens)


def _text_matches(tokens: list[str], d: Dish, r: Restaurant) -> bool:
    """Every word must appear in the dish name, restaurant name or cuisine."""
    haystack = f"{d.name} {r.name} {r.cuisine}".lower()
    return all(t in haystack for t in tokens)


def _dish_sort_key(sort: str) -> Callable[[tuple[Dish, int]], tuple]:
    by = {
        "relevance": lambda x: (-x[0].rating, x[0].price),
        "rating": lambda x: (-x[0].rating, x[0].price),
        "eta": lambda x: (x[1], -x[0].rating),
        "price": lambda x: (x[0].price, -x[0].rating),
    }
    return by[sort]


def _restaurant_sort_key(sort: str) -> Callable[[tuple[Restaurant, list[tuple[Dish, int]]]], tuple]:
    """Rank restaurants by their best (first) dish after the dishes were sorted."""
    by = {
        "relevance": lambda x: (-x[0].rating, x[1][0][1]),
        "rating": lambda x: (-x[0].rating, x[1][0][0].price),
        "eta": lambda x: (min(e for _, e in x[1]), -x[0].rating),
        "price": lambda x: (min(d.price for d, _ in x[1]), -x[0].rating),
    }
    return by[sort]


def _empty_hint(p: SearchParams) -> str:
    active = [
        f"{name}={value}"
        for name, value in (
            ("q", p.q),
            ("cuisine", p.cuisine),
            ("max_price", p.max_price),
            ("max_eta", p.max_eta),
            ("min_rating", p.min_rating),
            ("min_spice", p.min_spice),
            ("max_spice", p.max_spice),
        )
        if value is not None
    ]
    shown = ", ".join(active) or "none"
    return (
        "No dish matches your profile (diet and allergens) together with these filters "
        f"({shown}). Try raising max_price or max_eta, or dropping cuisine, q or spice limits."
    )


async def search_restaurants(session: AsyncSession, user: User, p: SearchParams) -> SearchOut:
    city = p.city or user.city
    lat, lng = user_origin(user)

    restaurants = (await session.scalars(select(Restaurant).where(Restaurant.city == city))).all()
    cuisine = p.cuisine.lower() if p.cuisine else None
    eligible = [
        r
        for r in restaurants
        if (p.include_closed or r.is_open)
        and (p.min_rating is None or r.rating >= p.min_rating)
        and (cuisine is None or cuisine in r.cuisine.lower())
    ]

    dishes_by_restaurant: dict[str, list[Dish]] = defaultdict(list)
    if eligible:
        rows = await session.scalars(
            select(Dish).where(Dish.restaurant_id.in_([r.id for r in eligible]))
        )
        for dish in rows:
            dishes_by_restaurant[dish.restaurant_id].append(dish)

    tokens = (p.q or "").lower().split()
    dish_key = _dish_sort_key(p.sort)
    candidates: list[tuple[Restaurant, list[tuple[Dish, int]], float]] = []
    for r in eligible:
        distance = haversine_km(lat, lng, r.lat, r.lng)
        matched: list[tuple[Dish, int]] = []
        for d in dishes_by_restaurant[r.id]:
            if not _matches_request(d, p):
                continue
            if dish_conflicts(user.diet, user.allergens, d):  # safety rule, always on
                continue
            if tokens and not _text_matches(tokens, d, r):
                continue
            eta = delivery_eta(d.prep_minutes, distance)
            if p.max_eta is not None and eta > p.max_eta:
                continue
            matched.append((d, eta))
        if matched:
            matched.sort(key=dish_key)
            candidates.append((r, matched, distance))

    candidates.sort(key=lambda c: _restaurant_sort_key(p.sort)((c[0], c[1])))
    hits = [
        SearchHit(
            restaurant=restaurant_out(r, distance),
            eta_minutes=min(eta for _, eta in matched),
            matching_dish_count=len(matched),
            dishes=[dish_out(d, distance) for d, _ in matched[: p.dishes_per_restaurant]],
        )
        for r, matched, distance in candidates[: p.limit]
    ]
    return SearchOut(
        count=len(hits),
        results=hits,
        applied=AppliedFilters(
            diet=user.diet,
            blocked_allergens=sorted(set(user.allergens) | set(p.exclude_allergens)),
            city=city,
            include_closed=p.include_closed,
        ),
        hint=None if hits else _empty_hint(p),
    )


async def get_menu(session: AsyncSession, user: User, restaurant_id: str, p: MenuParams) -> MenuOut:
    restaurant = await session.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise not_found("restaurant_not_found", f"No restaurant with id {restaurant_id}")
    distance = distance_to(user, restaurant)

    dishes = (await session.scalars(select(Dish).where(Dish.restaurant_id == restaurant_id))).all()
    shown: list[DishOut] = []
    hidden = 0
    for d in dishes:
        if not _matches_request(d, p):
            continue
        conflicts = dish_conflicts(user.diet, user.allergens, d)
        if conflicts and p.safe_only:
            hidden += 1
            continue
        shown.append(dish_out(d, distance, conflicts))
    shown.sort(key=lambda d: (-d.rating, d.name))
    return MenuOut(
        restaurant=restaurant_out(restaurant, distance),
        dishes=shown,
        hidden_unsafe_count=hidden,
    )
