from fastapi import APIRouter, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import CurrentUser, SessionDep
from app.services import context as context_service
from app.services import memory as memory_service

router = APIRouter(prefix="/api", tags=["memory"])


class MemoryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=400)


class MemoryOut(BaseModel):
    id: str
    text: str


class MemoriesOut(BaseModel):
    memories: list[MemoryOut]
    favourites: list[str]  # what the user orders most, learned from real orders


@router.get("/me/memories", response_model=MemoriesOut)
async def list_memories(user: CurrentUser, session: SessionDep) -> MemoriesOut:
    rows = await memory_service.list_memories(session, user)
    return MemoriesOut(
        memories=[MemoryOut(id=str(m.id), text=m.text) for m in rows],
        favourites=await memory_service.favourites(session, user),
    )


@router.post("/me/memories", response_model=MemoryOut, status_code=status.HTTP_201_CREATED)
async def add_memory(body: MemoryIn, user: CurrentUser, session: SessionDep) -> MemoryOut:
    m = await memory_service.add_memory(session, user, body.text)
    return MemoryOut(id=str(m.id), text=m.text)


@router.delete("/me/memories/{memory_id}", status_code=204)
async def forget_memory(memory_id: str, user: CurrentUser, session: SessionDep) -> None:
    await memory_service.forget(session, user, memory_id)


@router.get("/suggestions")
async def suggestions(user: CurrentUser) -> dict:
    """Ideas that fit the time of day and the weather in the user's city."""
    ctx = await context_service.context_for(user.city)
    return {k: ctx[k] for k in ("daypart", "time", "weather", "chips")}
