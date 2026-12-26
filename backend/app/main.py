import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import auth, cart, chat, groups, memory, orders, restaurants, users, voice
from app.core.config import settings
from app.core.errors import DomainError
from app.db.session import SessionLocal
from app.mcp_server.server import build_app, mcp
from app.services.simulator import run_simulator


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    simulator = None
    if settings.simulator_enabled:
        simulator = asyncio.create_task(run_simulator(SessionLocal))
    async with mcp.session_manager.run():
        yield
    if simulator is not None:
        simulator.cancel()
        with suppress(asyncio.CancelledError):
            await simulator


mcp_app = build_app()  # must exist before the lifespan runs (creates the session manager)
app = FastAPI(title="Twiggy Commerce API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    # The browser app lives on another origin. Auth is a bearer header, so no cookies are shared.
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(restaurants.router)
app.include_router(cart.router)
app.include_router(orders.router)
app.include_router(chat.router)
app.include_router(voice.router)
app.include_router(memory.router)
app.include_router(groups.router)
app.state.mcp_app = mcp_app  # the agent talks to MCP through this, in-process


@app.exception_handler(DomainError)
async def domain_error_handler(_: Request, exc: DomainError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content=exc.as_dict())


@app.get("/health", tags=["meta"])
async def health() -> dict[str, str]:
    return {"status": "ok"}


# Mounted last so every /api route wins; the MCP app answers only /mcp.
app.mount("/", mcp_app)
