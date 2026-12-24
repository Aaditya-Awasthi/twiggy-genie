"""The Genie agent as a LangGraph: model -> (tools -> model)* -> answer.

            +-------+  tool calls?  +-------+
   start -> | agent | ------------> | tools | --+
            +-------+ <------------ +-------+   |
                |  no tool calls        ^-------+
                v
               end

The `tools` node never calls a tool directly: every call first goes through the OrderGate.
"""

from typing import Annotated, Any, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, SystemMessage, ToolMessage
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages

from app.agent.gate import OrderGate
from app.agent.mcp_tools import Toolbox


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

    def route(state: AgentState) -> str:
        last = state["messages"][-1]
        return "tools" if isinstance(last, AIMessage) and last.tool_calls else END

    graph = StateGraph(AgentState)
    graph.add_node("agent", agent)
    graph.add_node("tools", tools)
    graph.set_entry_point("agent")
    graph.add_conditional_edges("agent", route, {"tools": "tools", END: END})
    graph.add_edge("tools", "agent")
    return graph.compile()
