"""Cart rules. One cart per user, for one restaurant at a time."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError, not_found
from app.core.geo import delivery_eta
from app.models.catalog import Dish, Restaurant
from app.models.commerce import Cart, CartItem
from app.models.user import User
from app.schemas.cart import CartLineOut, CartOut, CartRestaurantOut
from app.services.dietary import dish_conflicts
from app.services.location import distance_to

MAX_LINE_QUANTITY = 50


async def get_cart(session: AsyncSession, user: User) -> Cart | None:
    return await session.scalar(select(Cart).where(Cart.user_id == user.id))


async def get_or_create_cart(session: AsyncSession, user: User) -> Cart:
    cart = await get_cart(session, user)
    if cart is not None:
        return cart
    try:
        async with session.begin_nested():  # savepoint: a lost race must not kill the request
            cart = Cart(user_id=user.id, items=[])
            session.add(cart)
            await session.flush()
    except IntegrityError:  # another request created the cart first
        cart = await get_cart(session, user)
        assert cart is not None
    return cart


async def add_item(
    session: AsyncSession, user: User, dish_id: str, quantity: int, replace_cart: bool = False
) -> Cart:
    dish = await session.get(Dish, dish_id)
    if dish is None:
        raise not_found("dish_not_found", f"No dish with id {dish_id}")
    restaurant = await session.get(Restaurant, dish.restaurant_id)
    assert restaurant is not None
    if not restaurant.is_open:
        raise DomainError(
            "restaurant_closed",
            f"{restaurant.name} is closed right now and cannot take orders",
            details={"restaurant_id": restaurant.id},
        )
    conflicts = dish_conflicts(user.diet, user.allergens, dish)
    if conflicts:
        raise DomainError(
            "dietary_conflict",
            f"{dish.name} cannot be added to this user's cart: {'; '.join(conflicts)}",
            details={"dish_id": dish.id, "conflicts": conflicts},
        )

    cart = await get_or_create_cart(session, user)
    if cart.items and cart.restaurant_id != dish.restaurant_id:
        if not replace_cart:
            raise DomainError(
                "cart_restaurant_conflict",
                "The cart already has dishes from another restaurant. Ask the user whether to "
                "start a new cart (add again with replace_cart=true) or keep the current one.",
                details={"cart_restaurant_id": cart.restaurant_id},
            )
        cart.items.clear()
    cart.restaurant_id = dish.restaurant_id

    existing = next((i for i in cart.items if i.dish_id == dish.id), None)
    if existing is not None:
        if existing.quantity + quantity > MAX_LINE_QUANTITY:
            raise DomainError(
                "quantity_limit",
                f"At most {MAX_LINE_QUANTITY} of one dish per order",
                status_code=422,
            )
        existing.quantity += quantity
    else:
        cart.items.append(CartItem(dish=dish, dish_id=dish.id, quantity=quantity))
    await session.commit()
    return cart


async def set_quantity(session: AsyncSession, user: User, dish_id: str, quantity: int) -> Cart:
    """Set a line's quantity; 0 removes it."""
    cart = await get_cart(session, user)
    item = next((i for i in cart.items if i.dish_id == dish_id), None) if cart else None
    if cart is None or item is None:
        raise not_found("item_not_in_cart", f"Dish {dish_id} is not in the cart")
    if quantity == 0:
        cart.items.remove(item)
    else:
        item.quantity = quantity
    if not cart.items:
        cart.restaurant_id = None
    await session.commit()
    return cart


async def clear_cart(session: AsyncSession, user: User) -> None:
    cart = await get_cart(session, user)
    if cart is not None:
        cart.items.clear()
        cart.restaurant_id = None
        await session.commit()


def cart_lines(cart: Cart) -> list[CartLineOut]:
    return [
        CartLineOut(
            dish_id=i.dish_id,
            name=i.dish.name,
            unit_price=i.dish.price,
            quantity=i.quantity,
            line_total=i.dish.price * i.quantity,
            veg_type=i.dish.veg_type,
            spice_level=i.dish.spice_level,
            allergens=list(i.dish.allergens),
        )
        for i in cart.items
    ]


async def cart_view(session: AsyncSession, user: User, cart: Cart | None) -> CartOut:
    if cart is None or not cart.items or cart.restaurant_id is None:
        return CartOut(restaurant=None, items=[], item_count=0, total=0, eta_minutes=None)
    restaurant = await session.get(Restaurant, cart.restaurant_id)
    assert restaurant is not None
    lines = cart_lines(cart)
    prep = max(i.dish.prep_minutes for i in cart.items)
    return CartOut(
        restaurant=CartRestaurantOut(
            id=restaurant.id, name=restaurant.name, is_open=restaurant.is_open
        ),
        items=lines,
        item_count=sum(line.quantity for line in lines),
        total=sum(line.line_total for line in lines),
        eta_minutes=delivery_eta(prep, distance_to(user, restaurant)),
    )
