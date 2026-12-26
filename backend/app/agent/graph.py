"""The Genie agent as a LangGraph: model -> (tools -> model)* -> answer.

            +-------+  tool calls?  +-------+
   start -> | agent | ------------> | tools | --+
            +-------+ <------------ +-------+   |
                |  no tool calls        ^-------+
                v
               end

If a turn ends with a changed cart and no real preview, a "nudge" step (once per turn) sends the
model back to call preview_order; if it still does not, the code calls preview_order itself.

The `tools` node never calls a tool directly: every call first goes through the OrderGate.
"""

from typing import Annotated, Any, TypedDict

from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages

from app.agent.gate import OrderGate
from app.agent.mcp_tools import Toolbox

NUDGE = (
    "[Automatic reminder from the system, not from the user] You changed the cart but never "
    "called preview_order. A preview must come "
    "from the preview_order tool, never from your own text. Call preview_order now, then show "
    "the user what it returned."
)


def _text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            b if isinstance(b, str) else b.get("text", "")
            for b in content
            if isinstance(b, (str, dict))
        )
    return ""


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]


def build_graph(llm: Any, toolbox: Toolbox, gate: OrderGate, system_prompt: str) -> Any:
    """`llm` already has the tools bound (see Llm.bind_tools)."""

    async def agent(state: AgentState) -> dict:
        response = await llm.ainvoke([SystemMessage(system_prompt), *state["messages"]])
        return {"messages": [response]}

    async def tools(state: AgentState) -> dict:
        last = state["messages"][-1]
        assert isinstance(last, AIMessage)
        results: list[ToolMessage] = []
        for call in last.tool_calls:
            decision = gate.authorize(call["name"], call["args"])
            if decision.allowed:
                outcome = await toolbox.call(call["name"], decision.args)
            else:
                assert decision.refusal is not None
                outcome = decision.refusal
            gate.record(call["name"], outcome)
            results.append(
                ToolMessage(
                    content=outcome.text,
                    tool_call_id=call["id"],
                    name=call["name"],
                    artifact=outcome.as_artifact(),
                )
            )
        return {"messages": results}

    async def nudge(state: AgentState) -> dict:
        gate.mark_nudged()
        return {"messages": [HumanMessage(NUDGE, additional_kwargs={"genie_nudge": True})]}

    async def auto_preview(state: AgentState) -> dict:
        """The model ignored the reminder: the code makes the preview_order call itself."""
        gate.mark_auto_previewed()
        call = {"name": "preview_order", "args": {}, "id": f"auto-preview-{gate.turn}"}
        return {"messages": [AIMessage(content="", tool_calls=[call])]}

    def route(state: AgentState) -> str:
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        if isinstance(last, AIMessage) and gate.needs_preview_nudge(_text(last.content)):
            return "nudge"
        if isinstance(last, AIMessage) and gate.needs_auto_preview():
            return "auto_preview"
        return END

    graph = StateGraph(AgentState)
    graph.add_node("agent", agent)
    graph.add_node("tools", tools)
    graph.set_entry_point("agent")
    graph.add_node("nudge", nudge)
    graph.add_node("auto_preview", auto_preview)
    graph.add_conditional_edges(
        "agent",
        route,
        {"tools": "tools", "nudge": "nudge", "auto_preview": "auto_preview", END: END},
    )
    graph.add_edge("auto_preview", "tools")
    graph.add_edge("tools", "agent")
    graph.add_edge("nudge", "agent")
    return graph.compile()
