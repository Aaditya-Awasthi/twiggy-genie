"""Group orders: friends add dishes through a shared link, the host checks out into a cart.

Guests need no account. Everything they can add is checked against the HOST's diet and
allergens, so a friend can never put an unsafe dish into the host's order. The host's cart still
goes through preview_order and an explicit yes like any other order.
"""

import secrets

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.api.deps import CurrentUser, SessionDep
from app.core.errors import DomainError, not_found
from app.models.catalog import Dish, Restaurant
from app.models.extras import GroupItem, GroupOrder
from app.models.user import User
from app.schemas.cart import CartOut
from app.services import cart as cart_service
from app.services.dietary import dish_conflicts

router = APIRouter(prefix="/api/groups", tags=["groups"])

MAX_ITEMS = 40


class GroupItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    guest_name: str = Field(min_length=1, max_length=30)
    dish_id: str = Field(min_length=1, max_length=8)
    quantity: int = Field(1, ge=1, le=10)


async def _group(session, code: str) -> GroupOrder:
    group = await session.get(GroupOrder, code.lower())
    if group is None:
        raise not_found("group_not_found", "This group order link is not valid")
    return group


async def _items(session, code: str) -> list[GroupItem]:
    rows = await session.scalars(
        select(GroupItem).where(GroupItem.group_code == code).order_by(GroupItem.created_at)
    )
    return list(rows)


async def _view(session, group: GroupOrder) -> dict:
    host = await session.get(User, group.host_user_id)
    restaurant = await session.get(Restaurant, group.restaurant_id) if group.restaurant_id else None
    items = []
    total = 0
    for it in await _items(session, group.code):
        dish = await session.get(Dish, it.dish_id)
        line = dish.price * it.quantity
        total += line
        items.append(
            {
                "id": str(it.id),
                "guest_name": it.guest_name,
                "dish_id": dish.id,
                "dish_name": dish.name,
                "veg_type": dish.veg_type,
                "quantity": it.quantity,
                "line_total": line,
            }
        )
    return {
        "code": group.code,
        "host_name": host.name.split(" ")[0] if host else "Someone",
        "city": host.city if host else "",
        "restaurant": {"id": restaurant.id, "name": restaurant.name} if restaurant else None,
        "closed": group.closed,
        "items": items,
        "total": total,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_group(user: CurrentUser, session: SessionDep) -> dict:
    group = GroupOrder(code=secrets.token_hex(4), host_user_id=user.id)
    session.add(group)
    await session.commit()
    return {"code": group.code, "path": f"/g/{group.code}"}


@router.get("/{code}")
async def get_group(code: str, session: SessionDep) -> dict:
    """Public: anyone with the link can see the basket (names and dishes only)."""
    return await _view(session, await _group(session, code))


@router.get("/{code}/dishes")
async def group_dishes(code: str, session: SessionDep, q: str = Query("", max_length=60)) -> dict:
    """Public dish search for guests: only dishes that are safe for the host and orderable."""
    group = await _group(session, code)
    host = await session.get(User, group.host_user_id)
    stmt = (
        select(Dish, Restaurant)
        .join(Restaurant, Restaurant.id == Dish.restaurant_id)
        .where(Restaurant.city == host.city, Restaurant.is_open.is_(True))
        .order_by(Dish.rating.desc(), Dish.name)
    )
    if group.restaurant_id:
        stmt = stmt.where(Dish.restaurant_id == group.restaurant_id)
    for word in q.split():
        stmt = stmt.where(Dish.name.ilike(f"%{word}%"))
    results = []
    for dish, restaurant in (await session.execute(stmt.limit(300))).all():
        if dish_conflicts(host.diet, host.allergens, dish):
            continue
        results.append(
            {
                "id": dish.id,
                "name": dish.name,
                "price": dish.price,
                "veg_type": dish.veg_type,
                "restaurant": restaurant.name,
            }
        )
        if len(results) == 20:
            break
    return {"dishes": results}


@router.post("/{code}/items", status_code=status.HTTP_201_CREATED)
async def add_group_item(code: str, body: GroupItemIn, session: SessionDep) -> dict:
    group = await _group(session, code)
    if group.closed:
        raise DomainError("group_closed", "The host has already checked out.", status_code=409)
    existing = await _items(session, group.code)
    if len(existing) >= MAX_ITEMS:
        raise DomainError("group_full", "This group order is full.", status_code=409)
    dish = await session.get(Dish, body.dish_id)
    if dish is None:
        raise not_found("dish_not_found", f"No dish with id {body.dish_id}")
    host = await session.get(User, group.host_user_id)
    restaurant = await session.get(Restaurant, dish.restaurant_id)
    if not restaurant.is_open or restaurant.city != host.city:
        raise DomainError("restaurant_unavailable", "That restaurant cannot deliver this order.")
    conflicts = dish_conflicts(host.diet, host.allergens, dish)
    if conflicts:
        raise DomainError(
            "dietary_conflict",
            f"{dish.name} does not fit the host's diet or allergies: {'; '.join(conflicts)}",
            details={"dish_id": dish.id},
        )
    if group.restaurant_id and group.restaurant_id != dish.restaurant_id:
        raise DomainError(
            "group_restaurant_conflict",
            "Everyone orders from the same restaurant. Pick a dish from it.",
            status_code=409,
        )
    group.restaurant_id = dish.restaurant_id
    session.add(
        GroupItem(
            group_code=group.code,
            guest_name=" ".join(body.guest_name.split()),
            dish_id=dish.id,
            quantity=body.quantity,
        )
    )
    await session.commit()
    return await _view(session, group)


@router.post("/{code}/checkout", response_model=CartOut)
async def checkout_group(code: str, user: CurrentUser, session: SessionDep) -> CartOut:
    """Host only: put everyone's dishes into the host's cart (replacing it)."""
    group = await _group(session, code)
    if group.host_user_id != user.id:
        raise not_found("group_not_found", "This group order link is not valid")
    totals: dict[str, int] = {}
    for it in await _items(session, group.code):
        totals[it.dish_id] = totals.get(it.dish_id, 0) + it.quantity
    if not totals:
        raise DomainError("group_empty", "Nobody has added a dish yet.", status_code=409)
    cart = None
    first = True
    for dish_id, quantity in totals.items():
        cart = await cart_service.add_item(
            session, user, dish_id, min(quantity, 50), replace_cart=first
        )
        first = False
    group.closed = True
    await session.commit()
    return await cart_service.cart_view(session, user, cart)
