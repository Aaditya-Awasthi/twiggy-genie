"""Orders: preview, place, track, cancel.

The safety rule that matters most lives here, in code and not in a prompt:
`place_order` refuses to create an order unless it is given a confirmation id that
`preview_order` issued to the same user, that has not expired, has not been used, and
still matches the cart exactly. No client, human or AI, can skip the preview.
"""

import hashlib
import json
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.constants import HIGH_VALUE_THRESHOLD
from app.core.errors import DomainError, not_found
from app.core.geo import haversine_km, travel_minutes
from app.models.catalog import Restaurant
from app.models.commerce import (
    Cart,
    Order,
    OrderConfirmation,
    OrderEvent,
    OrderItem,
)
from app.models.user import Address, User
from app.schemas.cart import CartRestaurantOut
from app.schemas.order import (
    AddressBrief,
    OrderItemOut,
    OrderOut,
    OrderPreviewOut,
    TimelineEntry,
)
from app.services import activity, lifecycle
from app.services.cart import cart_lines, get_cart
from app.services.dietary import dish_conflicts


def _now() -> datetime:
    return datetime.now(UTC)


# ---------- checking a cart before it can become an order ----------


def cart_fingerprint(cart: Cart, address: Address) -> str:
    """A hash of everything that makes an order what it is. Change any of it and it changes."""
    payload = {
        "restaurant": cart.restaurant_id,
        "address": [round(address.lat, 6), round(address.lng, 6)],
        "lines": sorted((i.dish_id, i.quantity, i.dish.price) for i in cart.items),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


async def _checked_cart(session: AsyncSession, user: User) -> tuple[Cart, Restaurant, Address]:
    """Load the user's cart and refuse it if it cannot be ordered right now."""
    cart = await get_cart(session, user)
    if cart is None or not cart.items or cart.restaurant_id is None:
        raise DomainError("cart_empty", "The cart is empty. Add dishes first.")
    restaurant = await session.get(Restaurant, cart.restaurant_id)
    assert restaurant is not None
    if not restaurant.is_open:
        raise DomainError(
            "restaurant_closed",
            f"{restaurant.name} is closed right now and cannot take orders",
            details={"restaurant_id": restaurant.id},
        )
    address = user.default_address
    if address is None:
        raise DomainError("no_address", "Set a delivery address first", status_code=422)
    for item in cart.items:  # checked again here, so nothing unsafe survives to checkout
        conflicts = dish_conflicts(user.diet, user.allergens, item.dish)
        if conflicts:
            raise DomainError(
                "dietary_conflict",
                f"{item.dish.name} conflicts with this user's profile: {'; '.join(conflicts)}",
                details={"dish_id": item.dish_id, "conflicts": conflicts},
            )
    return cart, restaurant, address


def _cart_total(cart: Cart) -> int:
    return sum(i.dish.price * i.quantity for i in cart.items)


def _eta(cart: Cart, restaurant: Restaurant, address: Address) -> tuple[int, int]:
    """(prep minutes, travel minutes) for this cart going to this address."""
    prep = max(i.dish.prep_minutes for i in cart.items)
    distance = haversine_km(address.lat, address.lng, restaurant.lat, restaurant.lng)
    return prep, travel_minutes(distance)


# ---------- preview and place ----------


async def preview_order(
    session: AsyncSession, user: User, now: datetime | None = None
) -> OrderPreviewOut:
    now = now or _now()
    cart, restaurant, address = await _checked_cart(session, user)
    prep, travel = _eta(cart, restaurant, address)
    total = _cart_total(cart)
    warnings: list[str] = []
    over_budget = total > user.default_budget
    if over_budget:
        warnings.append(
            f"Total Rs {total} is above the user's budget of Rs {user.default_budget}. "
            "Say so and ask whether to keep it, reduce it or cancel."
        )
    high_value = total > HIGH_VALUE_THRESHOLD
    if high_value:
        warnings.append(
            f"Total Rs {total} is above Rs {HIGH_VALUE_THRESHOLD}. Ask the user again and pass "
            "the exact total as confirmed_total to place_order."
        )
    confirmation = OrderConfirmation(
        id=f"conf_{secrets.token_urlsafe(18)}",
        user_id=user.id,
        cart_hash=cart_fingerprint(cart, address),
        total=total,
        expires_at=now + timedelta(seconds=settings.confirmation_ttl_seconds),
    )
    session.add(confirmation)
    await session.commit()
    return OrderPreviewOut(
        confirmation_id=confirmation.id,
        expires_at=confirmation.expires_at,
        restaurant=CartRestaurantOut(
            id=restaurant.id, name=restaurant.name, is_open=restaurant.is_open
        ),
        items=cart_lines(cart),
        total=confirmation.total,
        eta_minutes=lifecycle.total_sim_minutes(prep, travel),
        address=AddressBrief(line1=address.line1, city=address.city),
        budget=user.default_budget,
        over_budget=over_budget,
        needs_total_reconfirmation=high_value,
        warnings=warnings,
    )


async def place_order(
    session: AsyncSession,
    user: User,
    confirmation_id: str,
    now: datetime | None = None,
    confirmed_total: int | None = None,
) -> Order:
    now = now or _now()
    activity.poke()  # an order is about to be in flight: the simulator should be watching
    # Lock the row: two requests using the same id at the same time cannot both succeed.
    confirmation = await session.scalar(
        select(OrderConfirmation).where(OrderConfirmation.id == confirmation_id).with_for_update()
    )
    if confirmation is None or confirmation.user_id != user.id:
        raise DomainError(
            "confirmation_invalid",
            "Unknown confirmation id. Call preview_order, show the user the preview, "
            "and place the order only after they say yes.",
        )
    if confirmation.consumed_at is not None:
        raise DomainError(
            "confirmation_used", "This confirmation was already used. Call preview_order again."
        )
    if confirmation.expires_at <= now:
        raise DomainError(
            "confirmation_expired", "This confirmation expired. Call preview_order again."
        )

    cart, restaurant, address = await _checked_cart(session, user)
    if cart_fingerprint(cart, address) != confirmation.cart_hash:
        raise DomainError(
            "cart_changed",
            "The cart changed after the preview. Call preview_order again and re-confirm.",
        )

    # Guardrail: a large order needs the user to agree to the exact amount a second time.
    # The confirmation stays unused, so the same id works once the total has been confirmed.
    if confirmation.total > HIGH_VALUE_THRESHOLD and confirmed_total != confirmation.total:
        raise DomainError(
            "high_value_reconfirmation_required",
            f"This order totals Rs {confirmation.total}, above Rs {HIGH_VALUE_THRESHOLD}. "
            "Ask the user again to confirm that exact amount, then call place_order with the "
            "same confirmation_id and confirmed_total set to it.",
            details={"total": confirmation.total, "threshold": HIGH_VALUE_THRESHOLD},
        )

    prep, travel = _eta(cart, restaurant, address)
    schedule = lifecycle.build_schedule(now, prep, travel, settings.sim_time_scale)
    order = Order(
        id=f"TW-{secrets.token_hex(5).upper()}",
        user_id=user.id,
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        status=lifecycle.PLACED,
        total=_cart_total(cart),
        eta_minutes=lifecycle.total_sim_minutes(prep, travel),
        address_line=address.line1,
        address_city=address.city,
        address_lat=address.lat,
        address_lng=address.lng,
        placed_at=schedule[lifecycle.PLACED],
        accept_at=schedule[lifecycle.ACCEPTED],
        prepare_at=schedule[lifecycle.PREPARING],
        dispatch_at=schedule[lifecycle.OUT_FOR_DELIVERY],
        deliver_at=schedule[lifecycle.DELIVERED],
        items=[
            OrderItem(
                dish_id=i.dish_id,
                name=i.dish.name,
                unit_price=i.dish.price,
                quantity=i.quantity,
            )
            for i in cart.items
        ],
        events=[OrderEvent(status=lifecycle.PLACED, at=now)],
    )
    session.add(order)
    confirmation.consumed_at = now
    confirmation.order_id = order.id
    cart.items.clear()
    cart.restaurant_id = None
    await session.commit()
    return order


# ---------- tracking, listing, cancelling ----------


def schedule_of(order: Order) -> dict[str, datetime]:
    return {
        lifecycle.PLACED: order.placed_at,
        lifecycle.ACCEPTED: order.accept_at,
        lifecycle.PREPARING: order.prepare_at,
        lifecycle.OUT_FOR_DELIVERY: order.dispatch_at,
        lifecycle.DELIVERED: order.deliver_at,
    }


def sync_order(order: Order, now: datetime) -> list[str]:
    """Record every stage the clock has passed. Returns the newly reached statuses."""
    if order.status in (lifecycle.DELIVERED, lifecycle.CANCELLED):
        return []
    schedule = schedule_of(order)
    reached = lifecycle.stages_reached(schedule, now)
    new = reached[lifecycle.STAGES.index(order.status) + 1 :]
    for status in new:
        order.events.append(OrderEvent(order_id=order.id, status=status, at=schedule[status]))
    if new:
        order.status = new[-1]
    return new


def order_view(order: Order, now: datetime) -> OrderOut:
    cancelled = order.status == lifecycle.CANCELLED
    remaining = (
        0
        if cancelled
        else lifecycle.remaining_sim_minutes(schedule_of(order), now, settings.sim_time_scale)
    )
    return OrderOut(
        id=order.id,
        status=order.status,
        restaurant_id=order.restaurant_id,
        restaurant_name=order.restaurant_name,
        items=[
            OrderItemOut(
                dish_id=i.dish_id,
                name=i.name,
                unit_price=i.unit_price,
                quantity=i.quantity,
                line_total=i.unit_price * i.quantity,
            )
            for i in order.items
        ],
        total=order.total,
        address=AddressBrief(line1=order.address_line, city=order.address_city),
        placed_at=order.placed_at,
        eta_minutes=order.eta_minutes,
        eta_remaining_minutes=remaining,
        cancellable=order.status in lifecycle.CANCELLABLE,
        timeline=[TimelineEntry(status=e.status, at=e.at) for e in order.events],
    )


async def _load_own_order(session: AsyncSession, user: User, order_id: str) -> Order:
    """Another user's order looks exactly like a missing one (no information leak)."""
    order = await session.scalar(
        select(Order)
        .where(Order.id == order_id, Order.user_id == user.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if order is None:
        raise not_found("order_not_found", f"No order with id {order_id}")
    return order


async def track_order(
    session: AsyncSession, user: User, order_id: str, now: datetime | None = None
) -> Order:
    now = now or _now()
    order = await _load_own_order(session, user, order_id)
    sync_order(order, now)
    await session.commit()
    return order


async def list_orders(
    session: AsyncSession, user: User, now: datetime | None = None, limit: int = 20
) -> list[Order]:
    now = now or _now()
    orders = (
        await session.scalars(
            select(Order)
            .where(Order.user_id == user.id)
            .order_by(Order.placed_at.desc())
            .limit(limit)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).all()
    for order in orders:
        sync_order(order, now)
    await session.commit()
    return list(orders)


async def cancel_order(
    session: AsyncSession, user: User, order_id: str, now: datetime | None = None
) -> Order:
    now = now or _now()
    order = await _load_own_order(session, user, order_id)
    sync_order(order, now)  # bring the status up to date before deciding
    if order.status not in lifecycle.CANCELLABLE:
        raise DomainError(
            "order_not_cancellable",
            f"The order is {order.status} and can no longer be cancelled",
            details={"status": order.status},
        )
    order.status = lifecycle.CANCELLED
    order.cancelled_at = now
    order.events.append(OrderEvent(order_id=order.id, status=lifecycle.CANCELLED, at=now))
    await session.commit()
    return order
