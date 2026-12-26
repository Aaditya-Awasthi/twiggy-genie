"""Preference memory and group orders."""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class UserMemory(Base):
    """One thing Genie remembers about a user's taste, e.g. "likes extra spicy food"."""

    __tablename__ = "user_memories"
    __table_args__ = (UniqueConstraint("user_id", "text", name="uq_user_memories_user_text"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    text: Mapped[str] = mapped_column(String(160))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GroupOrder(Base):
    """A shared basket. Friends add dishes through a link; the host checks out into a real cart."""

    __tablename__ = "group_orders"

    code: Mapped[str] = mapped_column(String(12), primary_key=True)
    host_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    restaurant_id: Mapped[str | None] = mapped_column(ForeignKey("restaurants.id"))
    closed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GroupItem(Base):
    __tablename__ = "group_items"
    __table_args__ = (CheckConstraint("quantity between 1 and 10", name="ck_group_items_qty"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    group_code: Mapped[str] = mapped_column(
        ForeignKey("group_orders.code", ondelete="CASCADE"), index=True
    )
    guest_name: Mapped[str] = mapped_column(String(30))
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id"))
    quantity: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
