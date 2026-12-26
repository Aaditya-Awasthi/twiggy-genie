import asyncio
import time
from collections.abc import AsyncIterator
from datetime import UTC, datetime

from fastapi import APIRouter, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.api.chat import sse
from app.api.deps import CurrentUser, SessionDep
from app.db import session as db_session
from app.models.user import User
from app.schemas.order import OrderOut, OrderPreviewOut, PlaceOrderIn
from app.services import orders as order_service

router = APIRouter(prefix="/api/orders", tags=["orders"])

ACTIVE = {"PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY"}
POLL_SECONDS = 1.0  # how often the server checks for a new stage
PING_SECONDS = 15.0  # keeps proxies from closing a quiet stream
MAX_SECONDS = 900.0  # a stream never stays open longer than this; clients reconnect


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


@router.get("/stream")
async def stream_orders(request: Request, user: CurrentUser, session: SessionDep):
    """G3: live order tracking. Server-sent events, one `order` event whenever an order of this
    user reaches a new stage (plus the current stage when the stream opens). The stream ends with
    an `end` event once no order is active, so clients open it after placing an order."""
    maker = async_sessionmaker(session.bind or db_session.engine, expire_on_commit=False)
    user_id = user.id

    async def events() -> AsyncIterator[str]:
        seen: dict[str, str] = {}
        started = last_ping = time.monotonic()
        while True:
            now = datetime.now(UTC)
            async with maker() as s:
                owner = await s.get(User, user_id)
                rows = await order_service.list_orders(s, owner, now)
                views = [order_service.order_view(o, now) for o in rows]
            for view in views:
                if seen.get(view.id) != view.status and (view.status in ACTIVE or view.id in seen):
                    seen[view.id] = view.status
                    yield sse({"type": "order", "order": view.model_dump(mode="json")})
            if not any(v.status in ACTIVE for v in views):
                yield sse({"type": "end", "reason": "no active orders"})
                return
            if time.monotonic() - started > MAX_SECONDS:
                yield sse({"type": "end", "reason": "timeout"})
                return
            if await request.is_disconnected():
                return
            if time.monotonic() - last_ping > PING_SECONDS:
                last_ping = time.monotonic()
                yield ": ping\n\n"
            await asyncio.sleep(POLL_SECONDS)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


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
