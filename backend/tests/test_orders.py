import asyncio
from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app.core.config import settings
from app.models.catalog import Restaurant
from app.models.commerce import Order, OrderConfirmation, OrderEvent
from app.services.simulator import tick
from tests import dataset

R1 = "R001"  # open, Bengaluru


@pytest.fixture(autouse=True)
def frozen_clock(monkeypatch):
    """Make simulated time crawl, so a slow machine cannot push an order into its next stage
    in the middle of a test. Tests that need time to pass move the order's schedule instead."""
    monkeypatch.setattr(settings, "sim_time_scale", 0.01)


def error_code(response):
    return response.json()["error"]["code"]


async def fill_cart(client, headers, quantity=1):
    dish = dataset.safe_veg_dish(R1)
    r = await client.post(
        "/api/cart/items", headers=headers, json={"dish_id": dish["id"], "quantity": quantity}
    )
    assert r.status_code == 201, r.text
    return dish


async def preview(client, headers):
    return await client.post("/api/orders/preview", headers=headers)


async def place(client, headers, confirmation_id):
    return await client.post(
        "/api/orders", headers=headers, json={"confirmation_id": confirmation_id}
    )


async def place_one(client, headers, quantity=1):
    await fill_cart(client, headers, quantity)
    conf = (await preview(client, headers)).json()["confirmation_id"]
    r = await place(client, headers, conf)
    assert r.status_code == 201, r.text
    return r.json()


async def age_order(session_factory, order_id, seconds):
    """Move an order's whole schedule into the past, as if `seconds` had gone by."""
    delta = timedelta(seconds=seconds)
    async with session_factory() as s:
        order = await s.get(Order, order_id)
        await s.execute(
            update(Order)
            .where(Order.id == order_id)
            .values(
                placed_at=order.placed_at - delta,
                accept_at=order.accept_at - delta,
                prepare_at=order.prepare_at - delta,
                dispatch_at=order.dispatch_at - delta,
                deliver_at=order.deliver_at - delta,
            )
        )
        await s.execute(  # events already recorded move back too, like everything else
            update(OrderEvent)
            .where(OrderEvent.order_id == order_id)
            .values(at=OrderEvent.at - delta)
        )
        await s.commit()
        return order


# ---------- the happy path ----------


async def test_preview_then_place_creates_an_order(client, seeded, make_user):
    h = await make_user("veg", [], "Bengaluru")
    dish = await fill_cart(client, h, 2)

    p = (await preview(client, h)).json()
    assert p["confirmation_id"].startswith("conf_")
    assert p["total"] == dish["price"] * 2
    assert p["restaurant"]["id"] == R1
    assert p["eta_minutes"] > 0
    assert p["address"]["city"] == "Bengaluru"

    r = await place(client, h, p["confirmation_id"])
    assert r.status_code == 201
    order = r.json()
    assert order["id"].startswith("TW-")
    assert order["status"] == "PLACED"
    assert order["total"] == dish["price"] * 2
    assert order["items"][0]["quantity"] == 2
    assert order["cancellable"] is True
    assert order["eta_minutes"] == p["eta_minutes"]
    assert [t["status"] for t in order["timeline"]] == ["PLACED"]

    assert (await client.get("/api/cart", headers=h)).json()["items"] == []  # cart emptied
    assert (await client.get(f"/api/orders/{order['id']}", headers=h)).json()["id"] == order["id"]
    listed = (await client.get("/api/orders", headers=h)).json()
    assert [o["id"] for o in listed] == [order["id"]]


# ---------- place_order can never succeed without a valid confirmation ----------


async def test_cannot_place_without_a_preview(client, seeded, make_user):
    h = await make_user("veg", [], "Bengaluru")
    await fill_cart(client, h)
    r = await place(client, h, "conf_made-up-by-the-model")
    assert r.status_code == 409 and error_code(r) == "confirmation_invalid"
    assert (await client.get("/api/orders", headers=h)).json() == []
    assert (await client.get("/api/cart", headers=h)).json()["item_count"] == 1  # cart untouched


async def test_confirmation_ids_are_not_transferable_between_users(client, seeded, make_user):
    a = await make_user("veg", [], "Bengaluru")
    b = await make_user("veg", [], "Bengaluru")
    await fill_cart(client, a)
    await fill_cart(client, b)
    conf_a = (await preview(client, a)).json()["confirmation_id"]
    r = await place(client, b, conf_a)
    assert r.status_code == 409 and error_code(r) == "confirmation_invalid"
    assert (await place(client, a, conf_a)).status_code == 201  # the owner can still use it


async def test_a_confirmation_works_only_once(client, seeded, make_user):
    h = await make_user("veg", [], "Bengaluru")
    await fill_cart(client, h)
    conf = (await preview(client, h)).json()["confirmation_id"]
    assert (await place(client, h, conf)).status_code == 201
    await fill_cart(client, h)  # even with a fresh, identical cart
    again = await place(client, h, conf)
    assert again.status_code == 409 and error_code(again) == "confirmation_used"
    assert len((await client.get("/api/orders", headers=h)).json()) == 1


async def test_expired_confirmation_is_refused(client, seeded, make_user, session_factory):
    h = await make_user("veg", [], "Bengaluru")
    await fill_cart(client, h)
    conf = (await preview(client, h)).json()["confirmation_id"]
    async with session_factory() as s:
        row = await s.get(OrderConfirmation, conf)
        row.expires_at = row.created_at - timedelta(seconds=1)
        await s.commit()
    r = await place(client, h, conf)
    assert r.status_code == 409 and error_code(r) == "confirmation_expired"


async def test_changing_the_cart_after_preview_invalidates_it(client, seeded, make_user):
    h = await make_user("veg", [], "Bengaluru")
    dish = await fill_cart(client, h)
    conf = (await preview(client, h)).json()["confirmation_id"]
    await client.patch(f"/api/cart/items/{dish['id']}", headers=h, json={"quantity": 5})
    r = await place(client, h, conf)
    assert r.status_code == 409 and error_code(r) == "cart_changed"
    assert (await client.get("/api/orders", headers=h)).json() == []
    # the safe path: preview again, show the new total, then place
    fresh = (await preview(client, h)).json()
    assert fresh["total"] == dish["price"] * 5
    assert (await place(client, h, fresh["confirmation_id"])).status_code == 201


async def test_restaurant_closing_between_preview_and_place(
    client, seeded, make_user, session_factory
):
    h = await make_user("veg", [], "Bengaluru")
    await fill_cart(client, h)
    conf = (await preview(client, h)).json()["confirmation_id"]
    async with session_factory() as s:
        await s.execute(update(Restaurant).where(Restaurant.id == R1).values(is_open=False))
        await s.commit()
    r = await place(client, h, conf)
    assert r.status_code == 409 and error_code(r) == "restaurant_closed"
    assert (await preview(client, h)).status_code == 409  # and no new preview either


async def test_cannot_preview_an_empty_cart(client, seeded, make_user):
    h = await make_user()
    r = await preview(client, h)
    assert r.status_code == 409 and error_code(r) == "cart_empty"


async def test_two_simultaneous_placements_create_exactly_one_order(client, seeded, make_user):
    h = await make_user("veg", [], "Bengaluru")
    await fill_cart(client, h)
    conf = (await preview(client, h)).json()["confirmation_id"]
    results = await asyncio.gather(*(place(client, h, conf) for _ in range(4)))
    assert sorted(r.status_code for r in results) == [201, 409, 409, 409]
    assert len((await client.get("/api/orders", headers=h)).json()) == 1


# ---------- lifecycle and simulator ----------


async def test_status_follows_the_lifecycle_as_time_passes(
    client, seeded, make_user, session_factory
):
    h = await make_user("veg", [], "Bengaluru")
    order = await place_one(client, h)
    oid = order["id"]
    scale = settings.sim_time_scale  # one simulated minute = 60 / scale real seconds

    async def status_after(extra_seconds):
        await age_order(session_factory, oid, extra_seconds)
        return (await client.get(f"/api/orders/{oid}", headers=h)).json()

    assert (await status_after(0.5 * 60 / scale))["status"] == "PLACED"
    assert (await status_after(1.0 * 60 / scale))["status"] == "ACCEPTED"  # now 1.5 sim minutes
    assert (await status_after(1.0 * 60 / scale))["status"] == "PREPARING"  # now 2.5
    async with session_factory() as s:
        row = await s.get(Order, oid)
        to_dispatch = (row.dispatch_at - row.placed_at).total_seconds()
        to_deliver = (row.deliver_at - row.placed_at).total_seconds()
    out = await status_after(to_dispatch)
    assert out["status"] == "OUT_FOR_DELIVERY" and out["cancellable"] is False
    assert 0 < out["eta_remaining_minutes"] < out["eta_minutes"]
    done = await status_after(to_deliver)
    assert done["status"] == "DELIVERED" and done["eta_remaining_minutes"] == 0

    statuses = [t["status"] for t in done["timeline"]]
    assert statuses == ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
    again = (await client.get(f"/api/orders/{oid}", headers=h)).json()
    assert [t["status"] for t in again["timeline"]] == statuses  # no duplicate events


async def test_a_fast_simulation_delivers_by_itself(client, seeded, make_user, monkeypatch):
    monkeypatch.setattr(settings, "sim_time_scale", 1_000_000)  # a minute lasts 60 microseconds
    h = await make_user("veg", [], "Bengaluru")
    order = await place_one(client, h)
    await asyncio.sleep(0.05)
    tracked = (await client.get(f"/api/orders/{order['id']}", headers=h)).json()
    assert tracked["status"] == "DELIVERED"
    assert len(tracked["timeline"]) == 5


async def test_the_simulator_persists_status_changes(client, seeded, make_user, session_factory):
    h = await make_user("veg", [], "Bengaluru")
    oid = (await place_one(client, h))["id"]
    assert await tick(session_factory) == 0  # nothing due yet

    async with session_factory() as s:
        row = await s.get(Order, oid)
        to_dispatch = (row.dispatch_at - row.placed_at).total_seconds()
    await age_order(session_factory, oid, to_dispatch + 0.1)

    assert await tick(session_factory) == 1
    async with session_factory() as s:
        stored = await s.scalar(select(Order).where(Order.id == oid))
        assert stored.status == "OUT_FOR_DELIVERY"
        assert [e.status for e in stored.events] == [
            "PLACED",
            "ACCEPTED",
            "PREPARING",
            "OUT_FOR_DELIVERY",
        ]
    assert await tick(session_factory) == 0  # idempotent


# ---------- cancelling ----------


async def test_cancel_a_fresh_order(client, seeded, make_user):
    h = await make_user("veg", [], "Bengaluru")
    oid = (await place_one(client, h))["id"]
    r = await client.post(f"/api/orders/{oid}/cancel", headers=h)
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "CANCELLED" and body["cancellable"] is False
    assert body["timeline"][-1]["status"] == "CANCELLED"
    assert body["eta_remaining_minutes"] == 0
    again = await client.post(f"/api/orders/{oid}/cancel", headers=h)
    assert again.status_code == 409 and error_code(again) == "order_not_cancellable"
    tracked = (await client.get(f"/api/orders/{oid}", headers=h)).json()
    assert tracked["status"] == "CANCELLED"  # time passing never revives a cancelled order


async def test_cannot_cancel_once_the_rider_has_picked_it_up(
    client, seeded, make_user, session_factory
):
    h = await make_user("veg", [], "Bengaluru")
    oid = (await place_one(client, h))["id"]
    async with session_factory() as s:
        row = await s.get(Order, oid)
        to_dispatch = (row.dispatch_at - row.placed_at).total_seconds()
    await age_order(session_factory, oid, to_dispatch + 0.1)
    r = await client.post(f"/api/orders/{oid}/cancel", headers=h)
    assert r.status_code == 409 and error_code(r) == "order_not_cancellable"
    assert r.json()["error"]["details"]["status"] == "OUT_FOR_DELIVERY"


# ---------- isolation ----------


async def test_users_cannot_see_or_cancel_each_others_orders(client, seeded, make_user):
    a = await make_user("veg", [], "Bengaluru")
    b = await make_user("veg", [], "Bengaluru")
    oid = (await place_one(client, a))["id"]
    seen = await client.get(f"/api/orders/{oid}", headers=b)
    assert seen.status_code == 404 and error_code(seen) == "order_not_found"
    assert (await client.post(f"/api/orders/{oid}/cancel", headers=b)).status_code == 404
    assert (await client.get("/api/orders", headers=b)).json() == []
    assert (await client.get(f"/api/orders/{oid}", headers=a)).json()["status"] == "PLACED"


async def test_orders_need_a_token(client, seeded):
    assert (await client.post("/api/orders/preview")).status_code == 401
    assert (await client.post("/api/orders", json={"confirmation_id": "x"})).status_code == 401
    assert (await client.get("/api/orders/TW-123")).status_code == 401
