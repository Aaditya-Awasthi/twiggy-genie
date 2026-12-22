from tests import dataset

R1 = "R001"  # open, Bengaluru


def error_code(response):
    return response.json()["error"]["code"]


async def add(client, headers, dish_id, quantity=1, **extra):
    return await client.post(
        "/api/cart/items", headers=headers, json={"dish_id": dish_id, "quantity": quantity, **extra}
    )


async def test_new_user_has_an_empty_cart(client, seeded, make_user):
    h = await make_user()
    cart = (await client.get("/api/cart", headers=h)).json()
    assert cart == {
        "restaurant": None,
        "items": [],
        "item_count": 0,
        "total": 0,
        "eta_minutes": None,
    }


async def test_add_item_and_totals(client, seeded, make_user):
    h = await make_user("veg", [], "Bengaluru")
    dish = dataset.safe_veg_dish(R1)
    r = await add(client, h, dish["id"], 2)
    assert r.status_code == 201
    cart = r.json()
    assert cart["restaurant"]["id"] == R1
    assert cart["item_count"] == 2
    assert cart["total"] == dish["price"] * 2
    assert cart["items"][0]["line_total"] == dish["price"] * 2
    assert cart["eta_minutes"] >= dish["prep_minutes"] + 5


async def test_adding_the_same_dish_merges_quantities(client, seeded, make_user):
    h = await make_user("veg", [], "Bengaluru")
    dish = dataset.safe_veg_dish(R1)
    await add(client, h, dish["id"], 1)
    cart = (await add(client, h, dish["id"], 2)).json()
    assert len(cart["items"]) == 1 and cart["items"][0]["quantity"] == 3


async def test_make_it_two_changes_quantity_and_zero_removes(client, seeded, make_user):
    h = await make_user("veg", [], "Bengaluru")
    dish = dataset.safe_veg_dish(R1)
    await add(client, h, dish["id"], 1)
    r = await client.patch(f"/api/cart/items/{dish['id']}", headers=h, json={"quantity": 2})
    assert r.json()["items"][0]["quantity"] == 2 and r.json()["total"] == dish["price"] * 2
    r = await client.patch(f"/api/cart/items/{dish['id']}", headers=h, json={"quantity": 0})
    assert r.json()["items"] == [] and r.json()["restaurant"] is None


async def test_remove_item_and_clear_cart(client, seeded, make_user):
    h = await make_user("nonveg", [], "Bengaluru")
    d1, d2 = dataset.dishes_of(R1)[:2]
    for d in (d1, d2):
        await add(client, h, d["id"])
    r = await client.delete(f"/api/cart/items/{d1['id']}", headers=h)
    assert [i["dish_id"] for i in r.json()["items"]] == [d2["id"]]
    r = await client.delete("/api/cart", headers=h)
    assert r.json()["items"] == []
    assert (await client.get("/api/cart", headers=h)).json()["total"] == 0


async def test_cart_holds_one_restaurant_unless_replaced(client, seeded, make_user):
    h = await make_user("nonveg", [], "Bengaluru")
    other = dataset.open_restaurant("Bengaluru", skip=(R1,))
    first, second = dataset.dishes_of(R1)[0], dataset.dishes_of(other)[0]
    await add(client, h, first["id"])

    r = await add(client, h, second["id"])
    assert r.status_code == 409 and error_code(r) == "cart_restaurant_conflict"
    assert (await client.get("/api/cart", headers=h)).json()["restaurant"]["id"] == R1

    r = await add(client, h, second["id"], replace_cart=True)
    assert r.status_code == 201
    cart = r.json()
    assert cart["restaurant"]["id"] == other
    assert [i["dish_id"] for i in cart["items"]] == [second["id"]]


async def test_closed_restaurant_cannot_take_orders(client, seeded, make_user):
    h = await make_user("nonveg", [], "Bengaluru")
    closed = dataset.closed_restaurant("Bengaluru")
    r = await add(client, h, dataset.dishes_of(closed)[0]["id"])
    assert r.status_code == 409 and error_code(r) == "restaurant_closed"
    assert (await client.get("/api/cart", headers=h)).json()["items"] == []


async def test_diet_violations_are_refused_in_code(client, seeded, make_user):
    veg = await make_user("veg", [], "Bengaluru")
    nonveg_dish = next(d for d in dataset.dishes_of(R1) if d["veg_type"] == "nonveg")
    r = await add(client, veg, nonveg_dish["id"])
    assert r.status_code == 409 and error_code(r) == "dietary_conflict"
    assert r.json()["error"]["details"]["dish_id"] == nonveg_dish["id"]

    jain = await make_user("jain", [], "Bengaluru")
    not_jain = next(
        d for d in dataset.dishes_of(R1) if d["veg_type"] == "veg" and not d["jain_friendly"]
    )
    assert error_code(await add(client, jain, not_jain["id"])) == "dietary_conflict"


async def test_allergen_violations_are_refused_in_code(client, seeded, make_user):
    h = await make_user("nonveg", ["peanut"], "Bengaluru")
    risky = next(
        d
        for d in dataset.dishes()
        if "peanut" in d["allergens"] and dataset.restaurants()[d["restaurant_id"]]["is_open"]
    )
    r = await add(client, h, risky["id"])
    assert r.status_code == 409 and error_code(r) == "dietary_conflict"
    assert "peanut" in r.json()["error"]["details"]["conflicts"][0]
    assert (await client.get("/api/cart", headers=h)).json()["items"] == []


async def test_bad_cart_input(client, seeded, make_user):
    h = await make_user("nonveg", [], "Bengaluru")
    dish = dataset.dishes_of(R1)[0]["id"]
    assert (await add(client, h, "D9999")).status_code == 404
    assert (await add(client, h, dish, 0)).status_code == 422
    assert (await add(client, h, dish, 51)).status_code == 422
    assert (await add(client, h, dish, 40)).status_code == 201
    r = await add(client, h, dish, 11)  # 40 + 11 would be 51
    assert r.status_code == 422 and error_code(r) == "quantity_limit"
    missing = await client.patch("/api/cart/items/D0002", headers=h, json={"quantity": 1})
    assert missing.status_code == 404 and error_code(missing) == "item_not_in_cart"


async def test_carts_belong_to_one_user(client, seeded, make_user):
    a = await make_user("nonveg", [], "Bengaluru")
    b = await make_user("nonveg", [], "Bengaluru")
    dish = dataset.dishes_of(R1)[0]["id"]
    await add(client, a, dish, 3)
    assert (await client.get("/api/cart", headers=b)).json()["items"] == []
    assert (await client.get("/api/cart", headers=a)).json()["item_count"] == 3
    r = await client.patch(f"/api/cart/items/{dish}", headers=b, json={"quantity": 1})
    assert r.status_code == 404  # B cannot touch A's cart


async def test_cart_needs_a_token(client, seeded):
    assert (await client.get("/api/cart")).status_code == 401
    assert (await client.post("/api/cart/items", json={"dish_id": "D0001"})).status_code == 401
