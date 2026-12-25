import pytest

from app.api import voice
from app.core.config import settings


@pytest.fixture
def groq_key(monkeypatch):
    monkeypatch.setattr(settings, "groq_api_key", "test-key")


async def test_voice_needs_a_login(client, groq_key):
    r = await client.post("/api/voice/transcribe", content=b"abc")
    assert r.status_code == 401


async def test_voice_returns_the_transcript(client, make_user, groq_key, monkeypatch):
    seen = {}

    async def fake(data, content_type, lang):
        seen.update(size=len(data), content_type=content_type, lang=lang)
        return "veg biryani under 300"

    monkeypatch.setattr(voice, "transcribe_audio", fake)
    headers = await make_user()
    r = await client.post(
        "/api/voice/transcribe?lang=hi",
        content=b"x" * 100,
        headers={**headers, "Content-Type": "audio/webm;codecs=opus"},
    )
    assert r.status_code == 200
    assert r.json() == {"text": "veg biryani under 300"}
    assert seen == {"size": 100, "content_type": "audio/webm", "lang": "hi"}


async def test_voice_rejects_empty_and_huge_clips(client, make_user, groq_key):
    headers = {**await make_user(), "Content-Type": "audio/webm"}
    empty = await client.post("/api/voice/transcribe", content=b"", headers=headers)
    assert empty.status_code == 400
    big = await client.post(
        "/api/voice/transcribe", content=b"x" * (voice.MAX_AUDIO_BYTES + 1), headers=headers
    )
    assert big.status_code == 413


async def test_voice_without_a_groq_key_says_so(client, make_user, monkeypatch):
    monkeypatch.setattr(settings, "groq_api_key", "")
    headers = {**await make_user(), "Content-Type": "audio/webm"}
    r = await client.post("/api/voice/transcribe", content=b"abc", headers=headers)
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "voice_not_configured"


async def test_unknown_language_is_refused(client, make_user, groq_key):
    headers = {**await make_user(), "Content-Type": "audio/webm"}
    r = await client.post("/api/voice/transcribe?lang=fr", content=b"abc", headers=headers)
    assert r.status_code == 422
