from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, SessionDep
from app.schemas.catalog import MenuOut, MenuParams, SearchOut, SearchParams
from app.services import search

router = APIRouter(prefix="/api/restaurants", tags=["catalog"])


@router.get("/search", response_model=SearchOut)
async def search_restaurants(
    params: Annotated[SearchParams, Query()], user: CurrentUser, session: SessionDep
) -> SearchOut:
    """Restaurants with the dishes that match, already filtered by the user's diet/allergens."""
    return await search.search_restaurants(session, user, params)


@router.get("/{restaurant_id}/menu", response_model=MenuOut)
async def get_menu(
    restaurant_id: str,
    params: Annotated[MenuParams, Query()],
    user: CurrentUser,
    session: SessionDep,
) -> MenuOut:
    return await search.get_menu(session, user, restaurant_id, params)
