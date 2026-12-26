"""Pick the language models. LLM_PRIMARY answers first; the others are backups, in order."""

import logging
import time
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.core.config import settings

log = logging.getLogger("genie.llm")

COOLDOWN_SECONDS = 45.0
# model name -> time until which it is tried last (it just said "rate limit" or "overloaded")
_cooldown: dict[str, float] = {}


class LlmNotConfigured(Exception):
    pass


class AllModelsFailed(Exception):
    """Every configured model failed. Says why for each one, so the person sees the real story."""

    def __init__(self, failures: list[tuple[str, str]]) -> None:
        self.failures = failures
        detail = ", ".join(f"{name}: {why}" for name, why in failures)
        super().__init__(
            f"Genie's AI models could not answer right now ({detail}). Try again soon."
        )


def describe_failure(exc: BaseException) -> str:
    text = f"{type(exc).__name__} {exc}".lower()
    if "429" in text or "resource_exhausted" in text or "rate" in text and "limit" in text:
        return "rate limit reached"
    if "503" in text or "unavailable" in text or "overloaded" in text:
        return "overloaded"
    if "timeout" in text or "timed out" in text:
        return "timed out"
    if "thought_signature" in text:
        return "cannot continue another model's tool calls"
    if "404" in text or "not found" in text:
        return "model name not found"
    if "401" in text or "403" in text or "api key" in text or "permission" in text:
        return "API key rejected"
    detail = " ".join(str(exc).split())[:110]
    return f"{type(exc).__name__}: {detail}" if detail else type(exc).__name__


def is_gemini(name: str | None) -> bool:
    return bool(name) and name.lower().startswith("gemini")


def flatten_foreign_tool_history(messages: list[Any], target_is_gemini: bool) -> list[Any]:
    """Make a conversation that another provider's model started safe to send to Gemini.

    Gemini insists that every earlier tool call carries a "thought signature" that only Gemini
    itself can make. If Groq (or any other model) made the tool calls so far in this turn and we
    then fall back to Gemini, it answers 400. So those calls and their results are replaced by a
    plain-text note of what already happened. Gemini's own tool calls are left untouched.
    """
    if not target_is_gemini:
        return messages
    out: list[Any] = []
    i = 0
    while i < len(messages):
        m = messages[i]
        origin = (getattr(m, "response_metadata", None) or {}).get("genie_model")
        if isinstance(m, AIMessage) and m.tool_calls and origin and not is_gemini(origin):
            results: list[ToolMessage] = []
            j = i + 1
            while j < len(messages) and isinstance(messages[j], ToolMessage):
                results.append(messages[j])
                j += 1
            by_id = {r.tool_call_id: r for r in results}
            lines = ["[Tool calls already made in this conversation by another model]"]
            for call in m.tool_calls:
                reply = by_id.get(call["id"])
                answer = str(reply.content)[:4000] if reply is not None else "(no result)"
                lines.append(f"- {call['name']}({call['args']}) returned: {answer}")
            out.append(HumanMessage("\n".join(lines)))
            i = j
        else:
            out.append(m)
            i += 1
    return out


class _Fallback:
    """Try each model in turn; the first one that answers wins.

    A model that was just rate limited or overloaded is tried last for a short while, so a
    quota-exhausted primary does not slow down every message.
    """

    def __init__(self, bound: list[Any], names: list[str]) -> None:
        self.bound = bound
        self.names = names

    async def ainvoke(self, messages: Any, *args: Any, **kwargs: Any) -> Any:
        now = time.monotonic()
        ready = [i for i, n in enumerate(self.names) if _cooldown.get(n, 0.0) <= now]
        resting = [i for i in range(len(self.names)) if i not in ready]
        failures: list[tuple[str, str]] = []
        for i in [*ready, *resting]:
            try:
                sent = flatten_foreign_tool_history(list(messages), is_gemini(self.names[i]))
                result = await self.bound[i].ainvoke(sent, *args, **kwargs)
                if isinstance(result, AIMessage):  # remember who wrote it, for a later fallback
                    result.response_metadata = {
                        **(result.response_metadata or {}),
                        "genie_model": self.names[i],
                    }
                return result
            except Exception as exc:  # any provider problem: move on to the next model
                why = describe_failure(exc)
                log.warning("model %s failed: %s", self.names[i], exc)
                failures.append((self.names[i], why))
                if why in ("rate limit reached", "overloaded"):
                    _cooldown[self.names[i]] = time.monotonic() + COOLDOWN_SECONDS
        raise AllModelsFailed(failures)


class Llm:
    """A primary model plus fallbacks. `bind_tools` gives something you can `ainvoke`."""

    def __init__(self, models: list[Any], names: list[str]) -> None:
        self.models = models
        self.names = names

    def bind_tools(self, tools: list[Any]) -> Any:
        return _Fallback([m.bind_tools(tools) for m in self.models], self.names)


def _groq() -> tuple[Any, str] | None:
    if not settings.groq_api_key:
        return None
    from langchain_groq import ChatGroq

    extra: dict[str, Any] = {}
    if "gpt-oss" in settings.groq_model and settings.groq_reasoning_effort:
        extra["reasoning_effort"] = settings.groq_reasoning_effort  # fewer hidden tokens
    model = ChatGroq(
        model=settings.groq_model,
        api_key=settings.groq_api_key,
        temperature=0.2,
        max_tokens=1500,  # also lowers the tokens Groq reserves per request
        max_retries=0,
        timeout=20,
        **extra,
    )
    return model, settings.groq_model


def _gemini() -> tuple[Any, str] | None:
    if not settings.google_api_key:
        return None
    from langchain_google_genai import ChatGoogleGenerativeAI

    extra: dict[str, Any] = {}
    if settings.gemini_reasoning_effort:
        extra["reasoning_effort"] = settings.gemini_reasoning_effort
    model = ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.google_api_key,
        max_retries=0,
        timeout=20,
        **extra,
    )
    return model, settings.gemini_model


def build_llm() -> Llm:
    # No retries and a short timeout: if one provider is slow or overloaded we move on at once.
    order = [_gemini, _groq] if settings.llm_primary.lower() == "gemini" else [_groq, _gemini]
    built = [b for b in (make() for make in order) if b is not None]
    if not built:
        raise LlmNotConfigured(
            "No language model is configured. Set GROQ_API_KEY and/or GOOGLE_API_KEY."
        )
    return Llm([m for m, _ in built], [n for _, n in built])
