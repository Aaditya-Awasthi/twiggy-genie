import json

import httpx2
import pytest
import pytest_asyncio
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from app.db import session as db_session
from app.mcp_server.server import build_app, build_mcp

REQUIRED_TOOLS = {
    "search_restaurants", "get_menu", "add_to_cart", "view_cart",
    "preview_order", "place_order", "track_order", "cancel_order",
}  # fmt: skip


class Harness:
    """A fresh MCP server per test. Use `async with mcp_app:` inside the test body: the session
    manager must start and stop in the same task, which a pytest fixture cannot guarantee."""

    def __init__(self) -> None:
        self.server = build_mcp()
        self.app = build_app(self.server)
        self._run = None

    async def __aenter__(self):
        self._run = self.server.session_manager.run()
        await self._run.__aenter__()
        return self.app

    async def __aexit__(self, *exc):
        return await self._run.__aexit__(*exc)


@pytest_asyncio.fixture
async def mcp_app(seeded, session_factory, monkeypatch):
    monkeypatch.setattr(db_session, "SessionLocal", session_factory)
    return Harness()


def connect(app, headers=None, mode="auto"):
    http = httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app=app), base_url="http://test", headers=headers or {}
    )
    return Client(streamable_http_client("http://test/mcp", http_client=http), mode=mode)


async def call(c, name, args=None):
    return await c.call_tool(name, args or {})


def data(result):
    return result.structured_content


def err(result) -> dict:
    assert result.is_error
    text = result.content[0].text  # the SDK prefixes "Error executing tool x: "
    return json.loads(text[text.index("{") :])


async def first_safe_dish(c):
    hits = data(await call(c, "search_restaurants", {"limit": 1}))["results"]
    return hits[0]["dishes"][0]["id"]


async def test_no_token_is_401(mcp_app):
    async with mcp_app as app:
        async with httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=app), base_url="http://test"
        ) as http:
            r = await http.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
            assert r.status_code == 401
            assert r.headers["www-authenticate"] == "Bearer"
            bad = await http.post("/mcp", json={}, headers={"Authorization": "Bearer nope"})
            assert bad.status_code == 401


@pytest.mark.parametrize("mode", ["auto", "legacy"])
async def test_lists_typed_tools(mcp_app, make_user, mode):
    async with mcp_app as app:
        headers = await make_user()
        async with connect(app, headers, mode) as c:
            tools = {t.name: t for t in (await c.list_tools()).tools}
            assert REQUIRED_TOOLS <= set(tools)
            for name in REQUIRED_TOOLS:
                assert tools[name].input_schema["type"] == "object"
                assert tools[name].output_schema is not None, name
            assert "confirmation_id" in tools["place_order"].input_schema["required"]


async def test_full_order_flow(mcp_app, make_user):
    async with mcp_app as app:
        headers = await make_user(diet="veg")
        async with connect(app, headers) as c:
            dish = await first_safe_dish(c)
            cart = data(await call(c, "add_to_cart", {"dish_id": dish, "quantity": 2}))
            assert cart["item_count"] == 2
            assert data(await call(c, "view_cart"))["total"] == cart["total"]
            preview = data(await call(c, "preview_order"))
            assert preview["confirmation_id"].startswith("conf_")
            order = data(
                await call(c, "place_order", {"confirmation_id": preview["confirmation_id"]})
            )
            assert order["status"] == "PLACED"
            assert (
                data(await call(c, "track_order", {"order_id": order["id"]}))["id"] == order["id"]
            )
            assert data(await call(c, "track_order"))["id"] == order["id"]  # latest
            cancelled = data(await call(c, "cancel_order", {"order_id": order["id"]}))
            assert cancelled["status"] == "CANCELLED"


async def test_place_order_needs_a_real_confirmation_id(mcp_app, make_user):
    async with mcp_app as app:
        headers = await make_user()
        async with connect(app, headers) as c:
            await call(c, "add_to_cart", {"dish_id": await first_safe_dish(c)})
            assert (
                err(await call(c, "place_order", {"confirmation_id": "conf_fake"}))["code"]
                == "confirmation_invalid"
            )
            preview = data(await call(c, "preview_order"))
            await call(c, "place_order", {"confirmation_id": preview["confirmation_id"]})
            again = await call(c, "place_order", {"confirmation_id": preview["confirmation_id"]})
            assert err(again)["code"] == "confirmation_used"


async def test_unsafe_dish_is_refused_with_a_machine_readable_error(
    mcp_app, make_user, session_factory
):
    async with mcp_app as app:
        from sqlalchemy import select

        from app.models.catalog import Dish

        headers = await make_user(diet="veg")
        async with session_factory() as s:
            dish_id = await s.scalar(select(Dish.id).where(Dish.veg_type == "nonveg").limit(1))
        async with connect(app, headers) as c:
            e = err(await call(c, "add_to_cart", {"dish_id": dish_id}))
            assert e["code"] == "dietary_conflict"


async def test_bad_arguments_are_tool_errors_not_crashes(mcp_app, make_user):
    async with mcp_app as app:
        headers = await make_user()
        async with connect(app, headers) as c:
            r = await call(c, "search_restaurants", {"city": "Atlantis"})
            assert err(r)["code"] == "invalid_arguments"
            r = await call(c, "get_menu", {"restaurant_id": "R999"})
            assert err(r)["code"] == "restaurant_not_found"


async def test_users_are_isolated(mcp_app, make_user):
    async with mcp_app as app:
        h1, h2 = await make_user(), await make_user()
        async with connect(app, h1) as a, connect(app, h2) as b:
            await call(a, "add_to_cart", {"dish_id": await first_safe_dish(a)})
            assert data(await call(b, "view_cart"))["item_count"] == 0
            assert data(await call(a, "view_cart"))["item_count"] == 1
