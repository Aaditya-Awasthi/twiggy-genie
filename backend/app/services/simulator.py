"""Background order-status simulator.

The lifecycle is a pure function of time (see lifecycle.py), so this loop only *persists*
what the clock already decided, so that stored status and events stay up to date even when
nobody is polling. Tracking an order also syncs it, so the API is correct without this loop.
"""

import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.commerce import Order
from app.services import activity, lifecycle
from app.services.orders import sync_order

logger = logging.getLogger(__name__)


async def tick(
    session_factory: async_sessionmaker[AsyncSession], now: datetime | None = None
) -> int:
    """Advance every active order once. Returns how many orders changed status."""
    now = now or datetime.now(UTC)
    changed = 0
    async with session_factory() as session:
        orders = await session.scalars(
            select(Order)
            .where(Order.status.in_(lifecycle.ACTIVE_STATUSES))
            .with_for_update(skip_locked=True)  # skip orders a request is handling right now
            .execution_options(populate_existing=True)
        )
        for order in orders:
            if sync_order(order, now):
                changed += 1
        await session.commit()
    return changed


async def run_simulator(
    session_factory: async_sessionmaker[AsyncSession],
    interval_seconds: float = 1.0,
    idle_seconds: float = 5.0,
) -> None:
    while True:
        if not activity.is_busy():
            await asyncio.sleep(idle_seconds)  # no database call while nothing can be in flight
            continue
        try:
            await tick(session_factory)
        except asyncio.CancelledError:
            raise
        except Exception:  # keep the loop alive: one bad tick must not stop all tracking
            logger.exception("order simulator tick failed")
        await asyncio.sleep(interval_seconds)
