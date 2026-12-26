import os

os.environ.setdefault("WEATHER_ENABLED", "false")  # tests never call the weather service

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

import app.models  # noqa: F401  (registers tables on Base.metadata)
from app.db import session as db_session
from app.db.base import Base
from app.db.session import get_session
from app.main import app
from app.mcp_server.server import build_app, build_mcp
from app.scripts.seed import seed

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL", "postgresql+asyncpg://twiggy:twiggy@127.0.0.1:5433/twiggy_test"
)


@pytest_asyncio.fixture
async def engine():
    # create_all/drop_all below would wipe the database, so refuse to touch a non-test one.
    db_name = make_url(TEST_DATABASE_URL).database or ""
    assert "test" in db_name, "TEST_DATABASE_URL must point at a *test* database"
    eng: AsyncEngine = create_async_engine(TEST_DATABASE_URL)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def session_factory(engine):
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest_asyncio.fixture
async def client(session_factory):
    async def override_session():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def seeded(session_factory):
    """The real dataset (120 restaurants, 3000 dishes) loaded into the test database."""
    await seed(session_factory=session_factory)


@pytest_asyncio.fixture
async def make_user(client):
    """Create a fresh user through the eval-token endpoint; returns auth headers."""

    async def _make(diet="veg", allergens=None, city="Bengaluru", budget=500):
        r = await client.post(
            "/api/eval/token",
            json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
        )
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['token']}"}

    return _make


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
