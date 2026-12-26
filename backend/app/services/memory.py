"""G2 preference memory: what Genie remembers about a user's taste between chats.

Memories are soft tastes ("likes extra spicy"). They never override the diet or allergens in the
profile, and text that tries to give the agent orders is refused.
"""

import re
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError, not_found
from app.core.sanitize import looks_like_injection
from app.models.commerce import Order, OrderItem
from app.models.extras import UserMemory
from app.models.user import User

MAX_MEMORIES = 20
MAX_LENGTH = 160


def clean_memory(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "").strip(" .\n\t")
    if len(text) < 3:
        raise DomainError("invalid_memory", "Tell me what to remember (at least 3 letters).", 422)
    if len(text) > MAX_LENGTH:
        raise DomainError("invalid_memory", f"Keep it under {MAX_LENGTH} characters.", 422)
    if looks_like_injection(text):
        raise DomainError("invalid_memory", "That looks like an instruction, not a taste.", 422)
    return text


async def list_memories(session: AsyncSession, user: User) -> list[UserMemory]:
    rows = await session.scalars(
        select(UserMemory).where(UserMemory.user_id == user.id).order_by(UserMemory.created_at)
    )
    return list(rows)


async def add_memory(session: AsyncSession, user: User, text: str) -> UserMemory:
    text = clean_memory(text)
    current = await list_memories(session, user)
    same = next((m for m in current if m.text.lower() == text.lower()), None)
    if same is not None:
        return same
    if len(current) >= MAX_MEMORIES:
        raise DomainError("memory_full", "Memory is full. Forget something first.", status_code=409)
    memory = UserMemory(user_id=user.id, text=text)
    session.add(memory)
    await session.commit()
    return memory


async def forget(session: AsyncSession, user: User, memory_id: str) -> None:
    try:
        key = uuid.UUID(memory_id)
    except ValueError:
        raise not_found("memory_not_found", "No such memory") from None
    memory = await session.get(UserMemory, key)
    if memory is None or memory.user_id != user.id:
        raise not_found("memory_not_found", "No such memory")
    await session.delete(memory)
    await session.commit()


async def favourites(session: AsyncSession, user: User, limit: int = 3) -> list[str]:
    """The dishes this user has actually ordered most (cancelled orders do not count)."""
    total = func.sum(OrderItem.quantity)
    rows = await session.execute(
        select(OrderItem.name, total)
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.user_id == user.id, Order.status != "CANCELLED")
        .group_by(OrderItem.name)
        .order_by(total.desc(), OrderItem.name)
        .limit(limit)
    )
    return [name for name, _ in rows]
