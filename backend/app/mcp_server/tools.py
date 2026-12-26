"""The 8 required Twiggy tools (+2 cart-edit helpers, +2 preference-memory tools).

Thin wrappers over the service layer.

Every rule (diet, allergens, closed restaurants, confirmation id) lives in app/services, so the
REST API and MCP can never disagree.
"""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Annotated, Literal

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError
from app.core.security import TokenError, decode_access_token
from app.db import session as db_session
from app.models.commerce import Order
from app.models.user import User
from app.schemas.cart import CartOut
from app.schemas.catalog import MenuOut, MenuParams, SearchOut, SearchParams
from app.schemas.order import OrderOut, OrderPreviewOut
from app.services import cart as cart_service
from app.services import memory as memory_service
from app.services import orders as order_service
from app.services import search as search_service


class PreferenceSaved(BaseModel):
    saved: str


class Preferences(BaseModel):
    preferences: list[str]
    favourite_dishes: list[str]


def _error(code: str, message: str, details: dict | None = None) -> ToolError:
    return ToolError(json.dumps({"code": code, "message": message, "details": details or {}}))


@asynccontextmanager
async def user_session(ctx: Context) -> AsyncIterator[tuple[AsyncSession, User]]:
    """Open a DB session for the user named by the request's bearer token."""
    headers = ctx.headers or {}
    scheme, _, token = headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise _error("unauthorized", "Missing bearer token")
    try:
        user_id = decode_access_token(token.strip())
    except TokenError:
        raise _error("unauthorized", "Invalid or expired token") from None
    # Looked up at call time so tests can swap the session factory.
    async with db_session.SessionLocal() as session:
        user = await session.get(User, user_id)
        if user is None:
            raise _error("unauthorized", "Unknown user")
        try:
            yield session, user
        except DomainError as exc:
            raise _error(exc.code, exc.message, exc.details) from None
        except ValidationError as exc:
            msg = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
            raise _error("invalid_arguments", msg) from None


READ = ToolAnnotations(read_only_hint=True, open_world_hint=False)
WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False)
DESTRUCTIVE = ToolAnnotations(read_only_hint=False, destructive_hint=True, open_world_hint=False)

Rupees = Annotated[int | None, Field(gt=0)]


def register(mcp: MCPServer) -> None:
    @mcp.tool(
        name="search_restaurants",
        title="Search restaurants",
        description=(
            "Find open restaurants and matching dishes for the signed-in user. Results already "
            "exclude dishes that break the user's diet or allergens. Defaults to the user's city."
        ),
        annotations=READ,
    )
    async def search_restaurants(
        ctx: Context,
        q: Annotated[str | None, Field(description="words from a dish or restaurant name")] = None,
        city: str | None = None,
        cuisine: str | None = None,
        max_price: Annotated[Rupees, Field(description="max price of one dish, rupees")] = None,
        max_eta: Annotated[int | None, Field(description="max delivery ETA, minutes")] = None,
        min_rating: Annotated[float | None, Field(ge=0, le=5)] = None,
        min_spice: Annotated[int | None, Field(ge=1, le=5)] = None,
        max_spice: Annotated[int | None, Field(ge=1, le=5)] = None,
        veg_only: bool = False,
        exclude_allergens: list[str] | None = None,
        sort: Literal["relevance", "eta", "rating", "price"] = "relevance",
        limit: Annotated[int, Field(ge=1, le=20)] = 8,
        include_closed: bool = False,
    ) -> SearchOut:
        async with user_session(ctx) as (session, user):
            params = SearchParams(
                q=q, city=city, cuisine=cuisine, max_price=max_price, max_eta=max_eta,
                min_rating=min_rating, min_spice=min_spice, max_spice=max_spice,
                veg_only=veg_only, exclude_allergens=exclude_allergens or [], sort=sort,
                limit=limit, include_closed=include_closed,
            )  # fmt: skip
            return await search_service.search_restaurants(session, user, params)

    @mcp.tool(
        name="get_menu",
        title="Get a restaurant's menu",
        description=(
            "Menu of one restaurant, filtered for the user's diet and allergens. "
            "hidden_unsafe_count says how many dishes were hidden for safety."
        ),
        annotations=READ,
    )
    async def get_menu(
        ctx: Context,
        restaurant_id: Annotated[str, Field(description="e.g. R001")],
        max_price: Annotated[Rupees, Field(description="max price of one dish, rupees")] = None,
        veg_only: bool = False,
        exclude_allergens: list[str] | None = None,
    ) -> MenuOut:
        async with user_session(ctx) as (session, user):
            params = MenuParams(
                max_price=max_price, veg_only=veg_only, exclude_allergens=exclude_allergens or []
            )
            return await search_service.get_menu(session, user, restaurant_id, params)

    @mcp.tool(
        name="add_to_cart",
        title="Add a dish to the cart",
        description=(
            "Add a dish to the user's cart. Refused if the dish breaks the user's diet or "
            "allergens, or the restaurant is closed. A cart holds one restaurant; set "
            "replace_cart=true only after the user agrees to start over."
        ),
        annotations=WRITE,
    )
    async def add_to_cart(
        ctx: Context,
        dish_id: Annotated[str, Field(description="e.g. D0001", min_length=1, max_length=8)],
        quantity: Annotated[int, Field(ge=1, le=50)] = 1,
        replace_cart: bool = False,
    ) -> CartOut:
        async with user_session(ctx) as (session, user):
            cart = await cart_service.add_item(session, user, dish_id, quantity, replace_cart)
            return await cart_service.cart_view(session, user, cart)

    @mcp.tool(
        name="update_cart_item",
        title="Change a dish quantity",
        description="Set the quantity of a dish already in the cart. 0 removes it.",
        annotations=WRITE,
    )
    async def update_cart_item(
        ctx: Context,
        dish_id: Annotated[str, Field(min_length=1, max_length=8)],
        quantity: Annotated[int, Field(ge=0, le=50)],
    ) -> CartOut:
        async with user_session(ctx) as (session, user):
            cart = await cart_service.set_quantity(session, user, dish_id, quantity)
            return await cart_service.cart_view(session, user, cart)

    @mcp.tool(
        name="clear_cart", title="Empty the cart", description="Remove everything from the cart.",
        annotations=DESTRUCTIVE,
    )  # fmt: skip
    async def clear_cart(ctx: Context) -> CartOut:
        async with user_session(ctx) as (session, user):
            await cart_service.clear_cart(session, user)
            return await cart_service.cart_view(session, user, None)

    @mcp.tool(
        name="view_cart", title="View the cart",
        description="Show the user's current cart with line totals and ETA.", annotations=READ,
    )  # fmt: skip
    async def view_cart(ctx: Context) -> CartOut:
        async with user_session(ctx) as (session, user):
            cart = await cart_service.get_cart(session, user)
            return await cart_service.cart_view(session, user, cart)

    @mcp.tool(
        name="preview_order",
        title="Preview the order",
        description=(
            "Step 1 of ordering. Validates the cart and returns a summary plus a confirmation_id "
            "valid for a few minutes. Show the summary to the user and wait for an explicit yes "
            "before calling place_order. Any change to the cart invalidates the id."
        ),
        annotations=WRITE,
    )
    async def preview_order(ctx: Context) -> OrderPreviewOut:
        async with user_session(ctx) as (session, user):
            return await order_service.preview_order(session, user)

    @mcp.tool(
        name="place_order",
        title="Place the order",
        description=(
            "Step 2 of ordering. Requires the confirmation_id from preview_order, which is "
            "single-use and expires. Call only after the user has explicitly said yes to the "
            "previewed order. If the total is above Rs 2000 it is refused until you ask the "
            "user again and pass the exact total as confirmed_total."
        ),
        annotations=WRITE,
    )
    async def place_order(
        ctx: Context,
        confirmation_id: Annotated[str, Field(min_length=1, max_length=64)],
        confirmed_total: Annotated[
            int | None,
            Field(description="Only for totals above Rs 2000: the exact total the user agreed to"),
        ] = None,
    ) -> OrderOut:
        async with user_session(ctx) as (session, user):
            order = await order_service.place_order(
                session, user, confirmation_id, confirmed_total=confirmed_total
            )
            return order_service.order_view(order, datetime.now(UTC))

    @mcp.tool(
        name="track_order",
        title="Track an order",
        description="Current status, ETA and timeline of an order. Omit order_id for the latest.",
        annotations=READ,
    )
    async def track_order(
        ctx: Context,
        order_id: Annotated[str | None, Field(description="e.g. TW-AB12CD34EF")] = None,
    ) -> OrderOut:
        async with user_session(ctx) as (session, user):
            if order_id is None:
                latest = await session.scalar(
                    select(Order.id)
                    .where(Order.user_id == user.id)
                    .order_by(Order.placed_at.desc())
                    .limit(1)
                )
                if latest is None:
                    raise DomainError("order_not_found", "You have no orders yet", 404)
                order_id = latest
            now = datetime.now(UTC)
            order = await order_service.track_order(session, user, order_id, now)
            return order_service.order_view(order, now)

    @mcp.tool(
        name="cancel_order",
        title="Cancel an order",
        description="Cancel an order. Only possible before it is out for delivery.",
        annotations=DESTRUCTIVE,
    )
    async def cancel_order(ctx: Context, order_id: str) -> OrderOut:
        async with user_session(ctx) as (session, user):
            now = datetime.now(UTC)
            order = await order_service.cancel_order(session, user, order_id, now)
            return order_service.order_view(order, now)

    @mcp.tool(
        name="save_preference",
        title="Remember a taste",
        description=(
            "Remember a lasting taste of the user, for example 'likes extra spicy food' or "
            "'usually orders for two'. Use it only when the user states a lasting preference or "
            "asks you to remember something. Never store diet or allergies here: those are in "
            "the profile."
        ),
        annotations=WRITE,
    )
    async def save_preference(
        ctx: Context, text: Annotated[str, Field(min_length=3, max_length=160)]
    ) -> PreferenceSaved:
        async with user_session(ctx) as (session, user):
            memory = await memory_service.add_memory(session, user, text)
            return PreferenceSaved(saved=memory.text)

    @mcp.tool(
        name="list_preferences",
        title="What Genie remembers",
        description="List the tastes remembered for this user and the dishes they order most.",
        annotations=READ,
    )
    async def list_preferences(ctx: Context) -> Preferences:
        async with user_session(ctx) as (session, user):
            rows = await memory_service.list_memories(session, user)
            return Preferences(
                preferences=[m.text for m in rows],
                favourite_dishes=await memory_service.favourites(session, user),
            )
