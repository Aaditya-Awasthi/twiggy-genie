"""Pick the language model. LLM_PRIMARY (groq or gemini) answers first, the other is the backup."""

from typing import Any

from app.core.config import settings


class LlmNotConfigured(Exception):
    pass


class Llm:
    """A primary model plus fallbacks. `bind_tools` gives something you can `ainvoke`."""

    def __init__(self, models: list[Any], names: list[str]) -> None:
        self.models = models
        self.names = names

    def bind_tools(self, tools: list[Any]) -> Any:
        bound = [m.bind_tools(tools) for m in self.models]
        return bound[0].with_fallbacks(bound[1:]) if len(bound) > 1 else bound[0]


def _groq() -> tuple[Any, str] | None:
    if not settings.groq_api_key:
        return None
    from langchain_groq import ChatGroq

    extra: dict[str, Any] = {}
    if "gpt-oss" in settings.groq_model:
        extra["reasoning_effort"] = "low"  # fewer hidden "thinking" tokens, faster answers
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

    model = ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.google_api_key,
        max_retries=0,
        timeout=20,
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
