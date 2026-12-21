"""Load restaurants and dishes from the dataset. Safe to run repeatedly (upsert).

Usage (from backend/):  uv run python -m app.scripts.seed
"""

import asyncio
import json
from itertools import batched
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.catalog import Dish, Restaurant


async def _upsert(session: AsyncSession, model: type, rows: list[dict], chunk: int) -> None:
    columns = [c.name for c in model.__table__.columns if c.name != "id"]
    for part in batched(rows, chunk, strict=False):
        stmt = insert(model).values(list(part))
        stmt = stmt.on_conflict_do_update(
            index_elements=["id"], set_={c: stmt.excluded[c] for c in columns}
        )
        await session.execute(stmt)


async def seed(
    data_dir: Path | None = None,
    session_factory: async_sessionmaker[AsyncSession] = SessionLocal,
) -> tuple[int, int]:
    folder = data_dir or settings.resolved_data_dir()
    restaurants = json.loads((folder / "restaurants.json").read_text(encoding="utf-8"))
    dishes = json.loads((folder / "dishes.json").read_text(encoding="utf-8"))
    async with session_factory() as session:
        await _upsert(session, Restaurant, restaurants, chunk=200)  # parents first (FK)
        await _upsert(session, Dish, dishes, chunk=500)
        await session.commit()
    return len(restaurants), len(dishes)


if __name__ == "__main__":
    r, d = asyncio.run(seed())
    print(f"Seeded {r} restaurants and {d} dishes")
