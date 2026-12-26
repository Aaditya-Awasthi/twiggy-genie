import json
import uuid
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from app.agent.llm import LlmNotConfigured, build_llm
from app.agent.prompts import Profile
from app.agent.sessions import store
from app.agent.stream import run_turn
from app.api.deps import CurrentUser, SessionDep
from app.core.errors import DomainError
from app.services import context as context_service
from app.services import memory as memory_service

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = Field(None, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


def get_llm():
    try:
        return build_llm()
    except LlmNotConfigured as exc:
        raise DomainError("llm_not_configured", str(exc), status_code=503) from None


def sse(event: dict) -> str:
    return f"event: {event['type']}\ndata: {json.dumps(event, default=str)}\n\n"


@router.post("")
async def chat(
    body: ChatIn,
    request: Request,
    user: CurrentUser,
    session_db: SessionDep,
    llm: Annotated[object, Depends(get_llm)],
) -> StreamingResponse:
    """Talk to Genie. The answer streams back as server-sent events (see app/agent/stream.py)."""
    # Read everything we need from the user NOW: the database session ends with this request.
    memories = tuple(m.text for m in await memory_service.list_memories(session_db, user))
    favourites = tuple(await memory_service.favourites(session_db, user))
    moment = (await context_service.context_for(user.city))["hint"]
    profile = Profile(
        name=user.name,
        diet=user.diet,
        allergens=list(user.allergens),
        city=user.city,
        budget=user.default_budget,
        memories=memories,
        favourites=favourites,
        moment=moment,
    )
    token = request.headers["authorization"].split(" ", 1)[1].strip()
    conversation_id = body.conversation_id or uuid.uuid4().hex[:16]
    session = store.get(str(user.id), conversation_id)
    mcp_app = request.app.state.mcp_app

    async def events() -> AsyncIterator[str]:
        yield sse({"type": "start", "conversation_id": conversation_id})
        if session.lock.locked():
            yield sse({"type": "error", "message": "Genie is still answering. Wait a moment."})
            return
        async with session.lock:
            async for event in run_turn(
                session, body.message, llm=llm, mcp_app=mcp_app, token=token, profile=profile
            ):
                yield sse(event)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.delete("/{conversation_id}", status_code=204)
async def reset_chat(conversation_id: str, user: CurrentUser) -> None:
    """Forget a conversation (the 'new chat' button)."""
    store.drop(str(user.id), conversation_id)
