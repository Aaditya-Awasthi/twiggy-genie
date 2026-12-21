SIGNUP = {
    "email": "Asha@Example.com",
    "password": "correct-horse-battery",
    "name": "Asha",
    "city": "Bangalore",  # alias is accepted and normalised
    "diet": "veg",
    "allergens": ["peanuts"],
    "default_budget": 400,
}


async def test_signup_login_me_roundtrip(client):
    r = await client.post("/api/auth/signup", json=SIGNUP)
    assert r.status_code == 201
    body = r.json()
    assert body["user"]["email"] == "asha@example.com"
    assert body["user"]["city"] == "Bengaluru"
    assert body["user"]["allergens"] == ["peanut"]
    assert body["user"]["address"]["city"] == "Bengaluru"
    assert "password" not in str(body)

    r = await client.post(
        "/api/auth/login", json={"email": "ASHA@example.com", "password": SIGNUP["password"]}
    )
    assert r.status_code == 200
    token = r.json()["access_token"]

    me = await client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["default_budget"] == 400


async def test_duplicate_email_is_409(client):
    assert (await client.post("/api/auth/signup", json=SIGNUP)).status_code == 201
    assert (await client.post("/api/auth/signup", json=SIGNUP)).status_code == 409


async def test_wrong_password_and_unknown_email_look_identical(client):
    await client.post("/api/auth/signup", json=SIGNUP)
    bad_pw = await client.post(
        "/api/auth/login", json={"email": SIGNUP["email"], "password": "nope-nope-nope"}
    )
    unknown = await client.post(
        "/api/auth/login", json={"email": "ghost@example.com", "password": "nope-nope-nope"}
    )
    assert bad_pw.status_code == unknown.status_code == 401
    assert bad_pw.json() == unknown.json()


async def test_weak_password_and_bad_city_rejected(client):
    assert (
        await client.post("/api/auth/signup", json={**SIGNUP, "password": "short"})
    ).status_code == 422
    assert (
        await client.post("/api/auth/signup", json={**SIGNUP, "city": "Atlantis"})
    ).status_code == 422


async def test_protected_routes_need_a_valid_token(client):
    assert (await client.get("/api/me")).status_code == 401
    bad = {"Authorization": "Bearer not.a.token"}
    assert (await client.get("/api/me", headers=bad)).status_code == 401


async def test_users_only_see_their_own_profile(client):
    a = (await client.post("/api/auth/signup", json=SIGNUP)).json()
    b = (
        await client.post(
            "/api/auth/signup", json={**SIGNUP, "email": "ravi@example.com", "name": "Ravi"}
        )
    ).json()
    me_a = await client.get("/api/me", headers={"Authorization": f"Bearer {a['access_token']}"})
    me_b = await client.get("/api/me", headers={"Authorization": f"Bearer {b['access_token']}"})
    assert me_a.json()["name"] == "Asha"
    assert me_b.json()["name"] == "Ravi"
    assert me_a.json()["id"] != me_b.json()["id"]


async def test_eval_token_contract(client):
    r = await client.post(
        "/api/eval/token",
        json={"diet": "jain", "allergens": ["peanut", "Tree Nut"], "city": "Mumbai", "budget": 300},
    )
    assert r.status_code == 200
    token = r.json()["token"]
    me = await client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    profile = me.json()
    assert profile["diet"] == "jain"
    assert profile["allergens"] == ["peanut", "tree_nut"]
    assert profile["city"] == "Mumbai"
    assert profile["default_budget"] == 300
    assert profile["address"] is not None


async def test_eval_token_creates_a_fresh_user_each_time(client):
    body = {"diet": "veg", "allergens": [], "city": "Delhi", "budget": 500}
    t1 = (await client.post("/api/eval/token", json=body)).json()["token"]
    t2 = (await client.post("/api/eval/token", json=body)).json()["token"]
    h1, h2 = {"Authorization": f"Bearer {t1}"}, {"Authorization": f"Bearer {t2}"}
    assert (await client.get("/api/me", headers=h1)).json()["id"] != (
        await client.get("/api/me", headers=h2)
    ).json()["id"]


async def test_eval_token_rejects_unknown_diet(client):
    r = await client.post(
        "/api/eval/token", json={"diet": "carnivore", "allergens": [], "city": "Pune", "budget": 1}
    )
    assert r.status_code == 422
