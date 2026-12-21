async def _token(client, **over):
    body = {"diet": "veg", "allergens": [], "city": "Pune", "budget": 500, **over}
    token = (await client.post("/api/eval/token", json=body)).json()["token"]
    return {"Authorization": f"Bearer {token}"}


async def test_patch_profile_normalises_values(client):
    h = await _token(client)
    r = await client.patch(
        "/api/me",
        headers=h,
        json={"diet": "non-veg", "allergens": ["nuts", "Milk"], "default_budget": 800},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["diet"] == "nonveg"
    # "nuts" is ambiguous so both kinds are blocked; "Milk" maps to dairy
    assert body["allergens"] == ["dairy", "peanut", "tree_nut"]
    assert body["default_budget"] == 800


async def test_patch_ignores_null_for_required_fields(client):
    h = await _token(client, diet="jain")
    r = await client.patch("/api/me", headers=h, json={"diet": None, "name": "Meera"})
    assert r.json()["diet"] == "jain"
    assert r.json()["name"] == "Meera"


async def test_patch_rejects_invalid_values(client):
    h = await _token(client)
    assert (await client.patch("/api/me", headers=h, json={"diet": "x"})).status_code == 422
    assert (await client.patch("/api/me", headers=h, json={"default_budget": 0})).status_code == 422


async def test_set_address_defaults_to_city_centre_and_accepts_coordinates(client):
    h = await _token(client, city="Hyderabad")
    r = await client.put("/api/me/address", headers=h, json={"line1": "Flat 4, Road 12"})
    assert r.status_code == 200
    assert r.json()["address"]["line1"] == "Flat 4, Road 12"
    assert r.json()["address"]["lat"] == 17.385

    r = await client.put(
        "/api/me/address", headers=h, json={"line1": "Office", "lat": 17.4, "lng": 78.5}
    )
    assert r.json()["address"]["lat"] == 17.4

    r = await client.put("/api/me/address", headers=h, json={"line1": "Office", "lat": 17.4})
    assert r.status_code == 422
