"""Genie talks to Twiggy ONLY through the MCP server, exactly like an outside client would.

We wrote this small adapter ourselves because `langchain-mcp-adapters` does not work with
the current MCP SDK (it fails on import). It does three things:
  1. connects to the MCP server (in-process, with the user's own bearer token),
  2. turns each MCP tool into a LangChain tool the model can be shown,
  3. calls a tool and returns a uniform result (ok / data / error).
"""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

import httpx2
from langchain_core.tools import StructuredTool
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from starlette.types import ASGIApp

# Keys Gemini and Groq both understand. Everything else (title, default, ...) is dropped.
_KEEP = {
    "type", "properties", "required", "items", "enum", "description",
    "minimum", "maximum", "minLength", "maxLength",
}  # fmt: skip


def clean_schema(schema: Any) -> Any:
    """Make a pydantic JSON schema acceptable to every LLM provider.

    `int | None` becomes `anyOf: [integer, null]`, which Gemini rejects, so we keep the
    non-null branch. Optional-ness is carried by `required`, so nothing is lost.
    """
    if isinstance(schema, list):
        return [clean_schema(s) for s in schema]
    if not isinstance(schema, dict):
        return schema
    if "anyOf" in schema:
        options = [o for o in schema["anyOf"] if o.get("type") != "null"]
        merged = {k: v for k, v in schema.items() if k != "anyOf"}
        if len(options) >= 1:
            merged = {**options[0], **merged}
        return clean_schema(merged)
    out: dict[str, Any] = {}
    for key, value in schema.items():
        if key not in _KEEP:
            continue
        if key == "properties":
            out[key] = {name: clean_schema(sub) for name, sub in value.items()}
        else:
            out[key] = clean_schema(value)
    return out


# The model has a small token budget (Groq's free tier allows 8000 tokens a minute), so search and
# menu results are trimmed to what it needs to choose and order. The UI still gets the full data.
_TRIM_TOOLS = {"search_restaurants", "get_menu"}
_NOISE = {"description", "open_hours", "restaurant_id", "prep_minutes"}
MAX_SEARCH_RESULTS = 10


def trim_for_model(value: Any) -> Any:
    if isinstance(value, list):
        return [trim_for_model(v) for v in value]
    if not isinstance(value, dict):
        return value
    out: dict[str, Any] = {}
    for key, item in value.items():
        if key in _NOISE:
            continue
        if key == "description_flagged" and not item:
            continue
        if key == "conflicts" and not item:
            continue
        out[key] = trim_for_model(item)
    return out


@dataclass
class ToolOutcome:
    """What happened when a tool was called. `text` is what the model gets to read."""

    name: str
    ok: bool
    data: dict | None = None
    error: dict | None = None
    blocked: bool = False  # True when our own gate refused the call (see gate.py)
    text: str = field(default="")

    def as_artifact(self) -> dict:
        return {"ok": self.ok, "data": self.data, "error": self.error, "blocked": self.blocked}


def error_outcome(name: str, code: str, message: str, blocked: bool = False) -> ToolOutcome:
    err = {"code": code, "message": message}
    return ToolOutcome(name, False, error=err, blocked=blocked, text=json.dumps(err))


def _parse_error(text: str) -> dict:
    """The SDK writes 'Error executing tool x: {json}'. Pull the JSON back out."""
    start = text.find("{")
    if start != -1:
        try:
            parsed = json.loads(text[start:])
            if isinstance(parsed, dict) and "code" in parsed:
                return parsed
        except json.JSONDecodeError:
            pass
    return {"code": "tool_error", "message": text[:500]}


class Toolbox:
    def __init__(self, client: Client, tools: list[StructuredTool]) -> None:
        self._client = client
        self.tools = tools
        self.names = {t.name for t in tools}

    async def call(self, name: str, args: dict[str, Any]) -> ToolOutcome:
        if name not in self.names:
            return error_outcome(name, "unknown_tool", f"There is no tool called {name}")
        if name == "search_restaurants":
            args = {**args, "limit": min(int(args.get("limit") or 8), MAX_SEARCH_RESULTS)}
        try:
            result = await self._client.call_tool(name, args)
        except Exception as exc:  # a broken connection must not crash the whole chat turn
            return error_outcome(name, "tool_unavailable", f"{type(exc).__name__}: {exc}"[:300])
        if result.is_error:
            text = result.content[0].text if result.content else "tool failed"
            err = _parse_error(text)
            return ToolOutcome(name, False, error=err, text=json.dumps(err))
        data = result.structured_content
        if data is None and result.content:
            data = {"text": result.content[0].text}
        shown = trim_for_model(data) if name in _TRIM_TOOLS else data
        return ToolOutcome(name, True, data=data, text=json.dumps(shown, separators=(",", ":")))


async def _never_called(**_: Any) -> str:  # the graph runs tools itself, through the gate
    raise RuntimeError("tools are executed by the agent's tool node, not by LangChain")


@asynccontextmanager
async def open_toolbox(mcp_app: ASGIApp, token: str) -> AsyncIterator[Toolbox]:
    """Connect to the MCP app (in this same process) as the user who owns `token`."""
    http = httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app=mcp_app),
        base_url="http://twiggy.internal",
        headers={"Authorization": f"Bearer {token}"},
    )
    transport = streamable_http_client("http://twiggy.internal/mcp", http_client=http)
    async with Client(transport) as client:
        listed = await client.list_tools()
        tools = [
            StructuredTool(
                name=t.name,
                description=t.description or t.title or t.name,
                args_schema=clean_schema(t.input_schema),
                coroutine=_never_called,
            )
            for t in listed.tools
        ]
        yield Toolbox(client, tools)
    await http.aclose()


def parse_json(text: str) -> Any:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None
