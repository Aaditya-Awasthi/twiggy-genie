"""Run one chat turn and turn what happens into a stream of small events for the UI.

Events (each a dict with a "type"):
  start        {conversation_id}
  token        {text}                       a piece of the assistant's answer
  tool_call    {id, name, args}             the model decided to call a tool
  tool_result  {id, name, ok, blocked, data|error}
  cart         {cart}                       the cart after a tool that changed or showed it
  done         {latency_ms, tool_calls, input_tokens, output_tokens}
  error        {message}
"""

import time
from collections.abc import AsyncIterator
from typing import Any

from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage
from langgraph.errors import GraphRecursionError
from starlette.types import ASGIApp

from app.agent.graph import build_graph
from app.agent.llm import AllModelsFailed
from app.agent.mcp_tools import open_toolbox
from app.agent.prompts import Profile, system_prompt
from app.agent.sessions import Session, trim_history
from app.core.config import settings

CART_TOOLS = {"add_to_cart", "update_cart_item", "clear_cart", "view_cart"}


def content_text(content: Any) -> str:
    """Models return a string or a list of blocks. Keep only the visible text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(block.get("text", ""))
        return "".join(parts)
    return ""


async def run_turn(
    session: Session,
    user_text: str,
    *,
    llm: Any,
    mcp_app: ASGIApp,
    token: str,
    profile: Profile,
) -> AsyncIterator[dict]:
    started = time.perf_counter()
    session.gate.start_turn(user_text)
    prompt = system_prompt(profile, session.asked_clarifying_last_turn)
    history = trim_history(session.history)
    new_messages: list = [HumanMessage(user_text)]
    tool_calls = input_tokens = output_tokens = 0
    streamed = ""  # text streamed since the last finished model call
    turn_text = ""
    try:
        async with open_toolbox(mcp_app, token) as toolbox:
            graph = build_graph(llm.bind_tools(toolbox.tools), toolbox, session.gate, prompt)
            inputs = {"messages": [*history, *new_messages]}
            config = {"recursion_limit": settings.agent_max_steps * 2 + 1}
            async for mode, payload in graph.astream(
                inputs, config, stream_mode=["messages", "updates"]
            ):
                if mode == "messages":
                    chunk, meta = payload
                    if isinstance(chunk, AIMessageChunk) and meta.get("langgraph_node") == "agent":
                        text = content_text(chunk.content)
                        if text:
                            streamed += text
                            turn_text += text
                            yield {"type": "token", "text": text}
                    continue
                for node_update in payload.values():
                    for message in (node_update or {}).get("messages", []):
                        new_messages.append(message)
                        if isinstance(message, AIMessage):
                            usage = message.usage_metadata or {}
                            input_tokens += usage.get("input_tokens", 0)
                            output_tokens += usage.get("output_tokens", 0)
                            full = content_text(message.content)
                            if full and not streamed:  # the model did not stream: send it whole
                                turn_text += full
                                yield {"type": "token", "text": full}
                            streamed = ""
                            for call in message.tool_calls:
                                tool_calls += 1
                                yield {
                                    "type": "tool_call",
                                    "id": call["id"],
                                    "name": call["name"],
                                    "args": call["args"],
                                }
                        elif isinstance(message, ToolMessage):
                            for event in _tool_events(message):
                                yield event
    except Exception as exc:
        root = _root_cause(exc)
        if isinstance(root, GraphRecursionError):
            message = "That took too many steps. Please try a simpler ask."
        elif isinstance(root, AllModelsFailed):
            message = str(root)
        else:
            message = f"{type(root).__name__}: {root}"[:300]
        yield {"type": "error", "message": message}
        return

    last = next((m for m in reversed(new_messages) if isinstance(m, AIMessage)), None)
    if last is None or not (content_text(last.content) or last.tool_calls):
        yield {"type": "token", "text": "Sorry, I could not come up with a reply. Please retry."}
    # A question with no tool use in this turn counts as "I asked for clarification".
    session.asked_clarifying_last_turn = (
        tool_calls == 0 and turn_text.strip().endswith("?") and bool(turn_text.strip())
    )
    kept = [m for m in new_messages if not m.additional_kwargs.get("genie_nudge")]
    session.history = trim_history([*history, *kept])
    yield {
        "type": "done",
        "latency_ms": round((time.perf_counter() - started) * 1000),
        "tool_calls": tool_calls,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
    }


def _root_cause(exc: BaseException) -> BaseException:
    """The MCP client runs in a task group, which wraps errors in an ExceptionGroup."""
    while isinstance(exc, BaseExceptionGroup) and len(exc.exceptions) == 1:
        exc = exc.exceptions[0]
    return exc


def _tool_events(message: ToolMessage) -> list[dict]:
    artifact = message.artifact if isinstance(message.artifact, dict) else {}
    ok = bool(artifact.get("ok"))
    event: dict = {
        "type": "tool_result",
        "id": message.tool_call_id,
        "name": message.name,
        "ok": ok,
        "blocked": bool(artifact.get("blocked")),
    }
    if ok:
        event["data"] = artifact.get("data")
    else:
        event["error"] = artifact.get("error")
    events = [event]
    if ok and message.name in CART_TOOLS and artifact.get("data"):
        events.append({"type": "cart", "cart": artifact["data"]})
    return events
