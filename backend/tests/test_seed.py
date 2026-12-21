from sqlalchemy import func, select

from app.models.catalog import Dish, Restaurant
from app.scripts.seed import seed


async def test_seed_loads_dataset_and_is_idempotent(session_factory):
    assert await seed(session_factory=session_factory) == (120, 3000)
    assert await seed(session_factory=session_factory) == (120, 3000)  # run twice: no duplicates

    async with session_factory() as s:
        assert await s.scalar(select(func.count()).select_from(Restaurant)) == 120
        assert await s.scalar(select(func.count()).select_from(Dish)) == 3000
        r001 = await s.get(Restaurant, "R001")
        d0001 = await s.get(Dish, "D0001")
        assert r001 is not None and r001.city == "Bengaluru"
        assert d0001 is not None and d0001.restaurant_id == "R001"
        closed = await s.scalar(
            select(func.count()).select_from(Restaurant).where(Restaurant.is_open.is_(False))
        )
        assert closed == 9
