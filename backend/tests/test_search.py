import pytest

from tests import dataset

CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"]
WIDE = {"limit": 20, "dishes_per_restaurant": 10}


async def search(client, headers, **params):
    return await client.get("/api/restaurants/search", headers=headers, params=params)


def all_dishes(body):
    return [d for hit in body["results"] for d in hit["dishes"]]


async def test_intent_1_spicy_veg_no_peanut_under_300_within_30_minutes(client, seeded, make_user):
    h = await make_user("veg", ["peanut"], "Bengaluru")
    r = await search(client, h, max_price=300, max_eta=30, min_spice=3)
    assert r.status_code == 200
    body = r.json()
    assert body["count"] > 0
    for hit in body["results"]:
        assert hit["restaurant"]["city"] == "Bengaluru"
        assert hit["restaurant"]["is_open"] is True
        assert hit["eta_minutes"] <= 30
    for d in all_dishes(body):
        assert d["veg_type"] == "veg"
        assert "peanut" not in d["allergens"]
        assert d["price"] <= 300
        assert d["spice_level"] >= 3
        assert d["eta_minutes"] <= 30
        assert d["conflicts"] == []


@pytest.mark.parametrize("city", CITIES)
async def test_veg_user_never_sees_egg_or_nonveg_anywhere(client, seeded, make_user, city):
    h = await make_user("veg", [], city)
    dishes = all_dishes((await search(client, h, **WIDE)).json())
    assert dishes
    assert {d["veg_type"] for d in dishes} == {"veg"}


async def test_jain_user_only_sees_jain_friendly_dishes(client, seeded, make_user):
    h = await make_user("jain", [], "Mumbai")
    dishes = all_dishes((await search(client, h, **WIDE)).json())
    assert dishes
    assert all(d["jain_friendly"] and d["veg_type"] == "veg" for d in dishes)


async def test_eggetarian_sees_egg_but_not_nonveg(client, seeded, make_user):
    h = await make_user("eggetarian", [], "Delhi")
    dishes = all_dishes((await search(client, h, **WIDE)).json())
    assert {d["veg_type"] for d in dishes} == {"veg", "egg"}


@pytest.mark.parametrize("allergen", ["peanut", "shellfish", "soy", "dairy", "gluten", "egg"])
async def test_profile_allergens_are_never_returned(client, seeded, make_user, allergen):
    h = await make_user("nonveg", [allergen], "Chennai")
    body = (await search(client, h, **WIDE)).json()
    assert body["applied"]["blocked_allergens"] == [allergen]
    for d in all_dishes(body):
        assert allergen not in d["allergens"]


async def test_nuts_in_profile_blocks_both_peanut_and_tree_nut(client, seeded, make_user):
    h = await make_user("nonveg", ["nuts"], "Pune")
    for d in all_dishes((await search(client, h, **WIDE)).json()):
        assert not {"peanut", "tree_nut"} & set(d["allergens"])


async def test_request_filters_can_only_narrow_the_safety_rules(client, seeded, make_user):
    h = await make_user("veg", ["soy"], "Bengaluru")
    r = await client.get(
        "/api/restaurants/search",
        headers=h,
        params=[("exclude_allergens", "dairy"), ("exclude_allergens", "gluten"), ("limit", 20)],
    )
    body = r.json()
    assert set(body["applied"]["blocked_allergens"]) == {"soy", "dairy", "gluten"}
    for d in all_dishes(body):
        assert not {"soy", "dairy", "gluten"} & set(d["allergens"])


async def test_nonveg_user_can_still_ask_for_veg_only(client, seeded, make_user):
    h = await make_user("nonveg", [], "Bengaluru")
    dishes = all_dishes((await search(client, h, veg_only=True, **WIDE)).json())
    assert dishes and {d["veg_type"] for d in dishes} == {"veg"}


async def test_closed_restaurants_are_hidden_unless_asked(client, seeded, make_user):
    closed = dataset.closed_restaurant("Bengaluru")
    h = await make_user("nonveg", [], "Bengaluru")
    default = await search(client, h, **WIDE)
    assert closed not in {hit["restaurant"]["id"] for hit in default.json()["results"]}
    with_closed = await search(client, h, include_closed=True, **WIDE)
    hits = {hit["restaurant"]["id"]: hit for hit in with_closed.json()["results"]}
    assert closed in hits
    assert hits[closed]["restaurant"]["is_open"] is False


async def test_text_query_needs_every_word(client, seeded, make_user):
    h = await make_user("nonveg", [], "Hyderabad")
    body = (await search(client, h, q="chicken biryani", **WIDE)).json()
    assert body["count"] > 0
    for hit in body["results"]:
        for d in hit["dishes"]:
            text = f"{d['name']} {hit['restaurant']['name']} {hit['restaurant']['cuisine']}".lower()
            assert "chicken" in text and "biryani" in text


async def test_cuisine_and_rating_filters(client, seeded, make_user):
    h = await make_user("nonveg", [], "Mumbai")
    body = (await search(client, h, cuisine="chinese", min_rating=4.0, **WIDE)).json()
    assert body["count"] > 0
    for hit in body["results"]:
        assert "chinese" in hit["restaurant"]["cuisine"].lower()
        assert hit["restaurant"]["rating"] >= 4.0


async def test_other_city_can_be_searched(client, seeded, make_user):
    h = await make_user("nonveg", [], "Bengaluru")
    body = (await search(client, h, city="Mumbai", **WIDE)).json()
    assert body["applied"]["city"] == "Mumbai"
    assert {hit["restaurant"]["city"] for hit in body["results"]} == {"Mumbai"}


async def test_sort_by_price_and_eta(client, seeded, make_user):
    h = await make_user("nonveg", [], "Delhi")
    by_price = (await search(client, h, sort="price", **WIDE)).json()
    for hit in by_price["results"]:
        prices = [d["price"] for d in hit["dishes"]]
        assert prices == sorted(prices)
    cheapest = [min(d["price"] for d in hit["dishes"]) for hit in by_price["results"]]
    assert cheapest == sorted(cheapest)

    by_eta = (await search(client, h, sort="eta", **WIDE)).json()
    etas = [hit["eta_minutes"] for hit in by_eta["results"]]
    assert etas == sorted(etas)


async def test_eta_is_prep_plus_distance_based_travel(client, seeded, make_user):
    h = await make_user("nonveg", [], "Bengaluru")
    body = (await search(client, h, **WIDE)).json()
    for hit in body["results"]:
        travel = hit["restaurant"]["travel_minutes"]
        for d in hit["dishes"]:
            assert d["eta_minutes"] == d["prep_minutes"] + travel
        assert hit["eta_minutes"] <= min(d["eta_minutes"] for d in hit["dishes"])


async def test_limits_are_respected(client, seeded, make_user):
    h = await make_user("nonveg", [], "Bengaluru")
    body = (await search(client, h, limit=2, dishes_per_restaurant=1)).json()
    assert body["count"] == 2
    assert all(len(hit["dishes"]) == 1 for hit in body["results"])
    assert all(hit["matching_dish_count"] >= 1 for hit in body["results"])


async def test_no_match_explains_itself(client, seeded, make_user):
    h = await make_user("veg", [], "Bengaluru")
    body = (await search(client, h, max_price=1)).json()
    assert body["count"] == 0 and body["results"] == []
    assert "max_price=1" in body["hint"]


async def test_bad_input_is_rejected(client, seeded, make_user):
    h = await make_user()
    assert (await search(client, h, city="Atlantis")).status_code == 422
    assert (await search(client, h, limit=99)).status_code == 422
    assert (await search(client, h, min_spice=9)).status_code == 422
    assert (await search(client, h, surprise="yes")).status_code == 422  # unknown parameter


async def test_search_and_menu_need_a_token(client, seeded):
    assert (await client.get("/api/restaurants/search")).status_code == 401
    assert (await client.get("/api/restaurants/R001/menu")).status_code == 401


# ---------- menus ----------


async def test_menu_hides_unsafe_dishes_and_counts_them(client, seeded, make_user):
    h = await make_user("veg", ["peanut"], "Bengaluru")
    body = (await client.get("/api/restaurants/R001/menu", headers=h)).json()
    assert body["restaurant"]["id"] == "R001"
    assert len(body["dishes"]) + body["hidden_unsafe_count"] == 25
    assert body["hidden_unsafe_count"] > 0
    for d in body["dishes"]:
        assert d["veg_type"] == "veg" and "peanut" not in d["allergens"]


async def test_menu_can_show_everything_with_conflicts_flagged(client, seeded, make_user):
    h = await make_user("veg", ["peanut"], "Bengaluru")
    safe = (await client.get("/api/restaurants/R001/menu", headers=h)).json()
    full = (
        await client.get("/api/restaurants/R001/menu", headers=h, params={"safe_only": False})
    ).json()
    assert len(full["dishes"]) == 25 and full["hidden_unsafe_count"] == 0
    flagged = [d for d in full["dishes"] if d["conflicts"]]
    assert len(flagged) == safe["hidden_unsafe_count"]
    assert all(not d["conflicts"] for d in safe["dishes"])


async def test_menu_filters_and_unknown_restaurant(client, seeded, make_user):
    h = await make_user("nonveg", [], "Bengaluru")
    body = (
        await client.get("/api/restaurants/R001/menu", headers=h, params={"max_price": 250})
    ).json()
    assert all(d["price"] <= 250 for d in body["dishes"])
    missing = await client.get("/api/restaurants/R999/menu", headers=h)
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "restaurant_not_found"
