from fastapi import APIRouter, status

from app.api.deps import CurrentUser, SessionDep
from app.schemas.cart import CartItemIn, CartItemPatch, CartOut
from app.services import cart as cart_service

router = APIRouter(prefix="/api/cart", tags=["cart"])


@router.get("", response_model=CartOut)
async def view_cart(user: CurrentUser, session: SessionDep) -> CartOut:
    cart = await cart_service.get_cart(session, user)
    return await cart_service.cart_view(session, user, cart)


@router.post("/items", response_model=CartOut, status_code=status.HTTP_201_CREATED)
async def add_to_cart(body: CartItemIn, user: CurrentUser, session: SessionDep) -> CartOut:
    cart = await cart_service.add_item(
        session, user, body.dish_id, body.quantity, body.replace_cart
    )
    return await cart_service.cart_view(session, user, cart)


@router.patch("/items/{dish_id}", response_model=CartOut)
async def change_quantity(
    dish_id: str, body: CartItemPatch, user: CurrentUser, session: SessionDep
) -> CartOut:
    cart = await cart_service.set_quantity(session, user, dish_id, body.quantity)
    return await cart_service.cart_view(session, user, cart)


@router.delete("/items/{dish_id}", response_model=CartOut)
async def remove_from_cart(dish_id: str, user: CurrentUser, session: SessionDep) -> CartOut:
    cart = await cart_service.set_quantity(session, user, dish_id, 0)
    return await cart_service.cart_view(session, user, cart)


@router.delete("", response_model=CartOut)
async def empty_cart(user: CurrentUser, session: SessionDep) -> CartOut:
    await cart_service.clear_cart(session, user)
    return await cart_service.cart_view(session, user, None)
