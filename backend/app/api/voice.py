"""Speech to text for the mic button, used when the browser's own speech service is unavailable.

The browser records a short clip and posts the raw bytes here. Groq's Whisper turns it into text.
Nothing is stored. The text goes back to the browser, which sends it to Genie like typed text.
"""

from typing import Literal

import httpx
from fastapi import APIRouter, Query, Request

from app.api.deps import CurrentUser
from app.core.config import settings
from app.core.errors import DomainError

router = APIRouter(prefix="/api/voice", tags=["voice"])

MAX_AUDIO_BYTES = 4 * 1024 * 1024
GROQ_STT_URL = "https://api.groq.com/openai/v1/audio/transcriptions"


async def transcribe_audio(data: bytes, content_type: str, lang: str) -> str:
    """Call Groq Whisper. Kept separate so tests can replace it."""
    extension = "mp4" if "mp4" in content_type else "ogg" if "ogg" in content_type else "webm"
    try:
        async with httpx.AsyncClient(timeout=30) as http:
            r = await http.post(
                GROQ_STT_URL,
                headers={"Authorization": f"Bearer {settings.groq_api_key}"},
                files={"file": (f"clip.{extension}", data, content_type or "audio/webm")},
                data={
                    "model": settings.groq_stt_model,
                    "language": lang,
                    "response_format": "json",
                    "temperature": "0",
                },
            )
    except httpx.HTTPError:
        raise DomainError(
            "voice_unavailable", "Could not reach the speech service.", status_code=502
        ) from None
    if r.status_code == 429:
        raise DomainError(
            "voice_busy", "The speech service is busy. Try again in a moment.", status_code=429
        )
    if r.status_code >= 400:
        raise DomainError(
            "voice_unavailable", "The speech service could not read that clip.", status_code=502
        )
    return str(r.json().get("text", "")).strip()


@router.post("/transcribe")
async def transcribe(
    request: Request,
    _: CurrentUser,
    lang: Literal["en", "hi"] = Query("en"),
) -> dict[str, str]:
    if not settings.groq_api_key:
        raise DomainError(
            "voice_not_configured", "Voice needs GROQ_API_KEY on the server.", status_code=503
        )
    data = await request.body()
    if not data:
        raise DomainError("empty_audio", "No audio was received.", status_code=400)
    if len(data) > MAX_AUDIO_BYTES:
        raise DomainError("audio_too_large", "That clip is too long.", status_code=413)
    content_type = request.headers.get("content-type", "audio/webm").split(";")[0].strip()
    return {"text": await transcribe_audio(data, content_type, lang)}
