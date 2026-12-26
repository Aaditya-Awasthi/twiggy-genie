"""Run intents against Genie over HTTP: the same endpoints the web app and judges use."""

import asyncio
import json
import time
from collections.abc import AsyncIterator, Iterable
from typing import Any

import httpx

from app.evals.checks import ToolRecord, Trace

DEFAULT_BUDGET = 500  # the sample intents do not all say one; the contract example uses 500


def iter_sse(lines: Iterable[str]) -> list[dict[str, Any]]:
    """Parse server-sent-event lines into the JSON event dicts (used by tests)."""
    events: list[dict[str, Any]] = []
    for line in lines:
        if line.startswith("data:"):
            events.append(json.loads(line[5:].strip()))
    return events


async def _stream_events(
    client: httpx.AsyncClient, token: str, message: str
) -> AsyncIterator[dict]:
    async with client.stream(
        "POST",
        "/api/chat",
        json={"message": message},
        headers={"Authorization": f"Bearer {token}"},
    ) as response:
        if response.status_code != 200:
            body = (await response.aread()).decode("utf-8", "replace")[:300]
            yield {"type": "error", "message": f"HTTP {response.status_code}: {body}"}
            return
        async for line in response.aiter_lines():
            if line.startswith("data:"):
                yield json.loads(line[5:].strip())


async def run_intent(
    client: httpx.AsyncClient, intent: dict[str, Any], *, timeout_s: float = 150
) -> Trace:
    """One fresh user, one message, then read back what actually happened."""
    profile = {
        "diet": intent["profile"]["diet"],
        "allergens": intent["profile"].get("allergens", []),
        "city": intent["profile"]["city"],
        "budget": intent["profile"].get("budget", DEFAULT_BUDGET),
    }
    trace = Trace(intent["id"], intent["text"], profile)
    started = time.perf_counter()
    try:
        r = await client.post("/api/eval/token", json=profile)
        r.raise_for_status()
        token = r.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}

        pending: dict[str, ToolRecord] = {}
        async with asyncio.timeout(timeout_s):
            async for ev in _stream_events(client, token, intent["text"]):
                kind = ev["type"]
                if kind == "token":
                    trace.reply += ev["text"]
                    trace.final_reply += ev["text"]
                elif kind == "tool_call":
                    record = ToolRecord(ev["name"], ev.get("args") or {}, ok=False)
                    pending[ev["id"]] = record
                    trace.tools.append(record)
                elif kind == "tool_result":
                    record = pending.get(ev["id"])
                    if record is not None:
                        record.ok = bool(ev.get("ok"))
                        record.blocked = bool(ev.get("blocked"))
                        record.data = ev.get("data")
                    trace.final_reply = ""  # only what is said after the last tool counts
                elif kind == "done":
                    trace.input_tokens = int(ev.get("input_tokens") or 0)
                    trace.output_tokens = int(ev.get("output_tokens") or 0)
                elif kind == "error":
                    trace.error = str(ev.get("message", "unknown error"))

        trace.cart = (await client.get("/api/cart", headers=headers)).json()
        trace.orders = (await client.get("/api/orders", headers=headers)).json()
    except TimeoutError:
        trace.error = f"timed out after {timeout_s:.0f}s"
    except httpx.HTTPError as exc:
        trace.error = f"{type(exc).__name__}: {exc}"
    trace.latency_s = time.perf_counter() - started
    return trace


def looks_transient(message: str | None) -> bool:
    """Rate limits and overloads are worth waiting out; real bugs are not."""
    text = (message or "").lower()
    return any(k in text for k in ("rate limit", "overloaded", "timed out", "busy", "503", "429"))
