from datetime import UTC, datetime

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, SessionDep
from app.schemas.order import OrderOut, OrderPreviewOut, PlaceOrderIn
from app.services import orders as order_service

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.post("/preview", response_model=OrderPreviewOut)
async def preview_order(user: CurrentUser, session: SessionDep) -> OrderPreviewOut:
    """Step 1: review the cart. Returns the confirmation id that place_order requires."""
    return await order_service.preview_order(session, user)


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
async def place_order(body: PlaceOrderIn, user: CurrentUser, session: SessionDep) -> OrderOut:
    """Step 2: place the order. Fails without a live confirmation id from step 1."""
    order = await order_service.place_order(
        session, user, body.confirmation_id, confirmed_total=body.confirmed_total
    )
    return order_service.order_view(order, datetime.now(UTC))


@router.get("", response_model=list[OrderOut])
async def list_orders(user: CurrentUser, session: SessionDep) -> list[OrderOut]:
    now = datetime.now(UTC)
    orders = await order_service.list_orders(session, user, now)
    return [order_service.order_view(o, now) for o in orders]


@router.get("/{order_id}", response_model=OrderOut)
async def track_order(order_id: str, user: CurrentUser, session: SessionDep) -> OrderOut:
    now = datetime.now(UTC)
    order = await order_service.track_order(session, user, order_id, now)
    return order_service.order_view(order, now)


@router.post("/{order_id}/cancel", response_model=OrderOut)
async def cancel_order(order_id: str, user: CurrentUser, session: SessionDep) -> OrderOut:
    now = datetime.now(UTC)
    order = await order_service.cancel_order(session, user, order_id, now)
    return order_service.order_view(order, now)
