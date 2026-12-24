"""Conversation memory for the running server (one entry per user + conversation id).

In memory on purpose: a restart starts fresh chats, but orders and carts live in the database.
"""

import asyncio
from collections import OrderedDict
from dataclasses import dataclass, field

from langchain_core.messages import BaseMessage, HumanMessage

from app.agent.gate import OrderGate

MAX_MESSAGES = 60
MAX_SESSIONS = 500


@dataclass
class Session:
    history: list[BaseMessage] = field(default_factory=list)
    gate: OrderGate = field(default_factory=OrderGate)
    asked_clarifying_last_turn: bool = False
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)  # one turn at a time per chat


def trim_history(history: list[BaseMessage], limit: int = MAX_MESSAGES) -> list[BaseMessage]:
    """Drop the oldest turns. Always cut at a user message so tool calls keep their results."""
    if len(history) <= limit:
        return history
    for i in range(len(history) - limit, len(history)):
        if isinstance(history[i], HumanMessage):
            return history[i:]
    return history[-1:] if isinstance(history[-1], HumanMessage) else []


class SessionStore:
    def __init__(self, max_sessions: int = MAX_SESSIONS) -> None:
        self._sessions: OrderedDict[tuple[str, str], Session] = OrderedDict()
        self._max = max_sessions

    def get(self, user_id: str, conversation_id: str) -> Session:
        key = (user_id, conversation_id)
        session = self._sessions.get(key)
        if session is None:
            session = self._sessions[key] = Session()
            while len(self._sessions) > self._max:
                self._sessions.popitem(last=False)
        self._sessions.move_to_end(key)
        return session

    def drop(self, user_id: str, conversation_id: str) -> None:
        self._sessions.pop((user_id, conversation_id), None)


store = SessionStore()
