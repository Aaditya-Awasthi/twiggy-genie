"""A stand-in language model that follows a script, so agent tests need no API key or network.

Each script entry is an AIMessage, or a function (messages -> AIMessage) when the reply depends
on earlier tool results (for example the confirmation id from preview_order).
"""

import json
import uuid
from collections.abc import Callable, Iterator
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from pydantic import Field, PrivateAttr


def say(text: str) -> AIMessage:
    return AIMessage(content=text)


def call(name: str, **args: Any) -> AIMessage:
    return AIMessage(
        content="", tool_calls=[{"name": name, "args": args, "id": f"call_{uuid.uuid4().hex[:8]}"}]
    )


def last_tool_json(messages: list[BaseMessage], name: str) -> dict:
    for m in reversed(messages):
        if isinstance(m, ToolMessage) and m.name == name:
            return json.loads(m.content)
    raise AssertionError(f"no {name} result in the conversation yet")


class ScriptedLlm(BaseChatModel):
    script: list[Any] = Field(default_factory=list)
    prompts: list[str] = Field(default_factory=list)  # every system prompt the model was shown
    bound: list[str] = Field(default_factory=list)  # names of the tools it was given
    _next: int = PrivateAttr(default=0)

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools: Any, **_: Any) -> "ScriptedLlm":
        self.bound = [t.name for t in tools]
        return self

    def _pick(self, messages: list[BaseMessage]) -> AIMessage:
        self.prompts.append(str(messages[0].content))
        if self._next >= len(self.script):
            raise AssertionError("the scripted model was called more often than planned")
        entry: Callable | AIMessage = self.script[self._next]
        self._next += 1
        return entry(messages) if callable(entry) else entry

    def _generate(self, messages: list[BaseMessage], stop=None, run_manager=None, **kw):
        return ChatResult(generations=[ChatGeneration(message=self._pick(messages))])

    def _stream(
        self, messages: list[BaseMessage], stop=None, run_manager=None, **kw
    ) -> Iterator[ChatGenerationChunk]:
        msg = self._pick(messages)
        if msg.tool_calls:
            chunks = [
                AIMessageChunk(
                    content="",
                    tool_call_chunks=[
                        {
                            "name": c["name"],
                            "args": json.dumps(c["args"]),
                            "id": c["id"],
                            "index": i,
                        }
                        for i, c in enumerate(msg.tool_calls)
                    ],
                )
            ]
        else:
            words = str(msg.content).split(" ")
            chunks = [AIMessageChunk(content=w + (" " if i < len(words) - 1 else ""))
                      for i, w in enumerate(words)]  # fmt: skip
        for chunk in chunks:
            yield ChatGenerationChunk(message=chunk)
