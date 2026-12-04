import asyncio
import json

import httpx
import pytest

from app.services import ai_service
from app.services.ai_service import _call_gemini as real_call_gemini  # importé avant le patch de conftest


def _patch_transport(monkeypatch, handler):
    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        ai_service.httpx,
        "AsyncClient",
        lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw),
    )


def test_call_gemini_builds_request_and_returns_text(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "cle-gemini-test")
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["key"] = request.headers.get("x-goog-api-key")
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"text": "réflexion interne", "thought": True},
                                {"text": ' {"ok": true} '},
                            ]
                        },
                        "finishReason": "STOP",
                    }
                ]
            },
        )

    _patch_transport(monkeypatch, handler)

    text = asyncio.run(real_call_gemini("Bonjour", max_tokens=1000, temperature=0.3))

    assert text == '{"ok": true}'
    assert seen["url"].endswith(f"/models/{ai_service.GEMINI_MODEL}:generateContent")
    assert "key=" not in seen["url"]  # clé en en-tête, jamais dans l'URL
    assert seen["key"] == "cle-gemini-test"
    assert seen["body"]["contents"][0]["parts"][0]["text"] == "Bonjour"
    config = seen["body"]["generationConfig"]
    assert config["temperature"] == 0.3
    assert config["maxOutputTokens"] == 1000 + ai_service.GEMINI_THINKING_HEADROOM


def test_call_gemini_without_key_fails_clearly(monkeypatch):
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        asyncio.run(real_call_gemini("Bonjour"))


def test_call_gemini_http_error_includes_google_message(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "mauvaise")
    _patch_transport(
        monkeypatch,
        lambda request: httpx.Response(400, json={"error": {"message": "API key not valid"}}),
    )
    with pytest.raises(RuntimeError, match="400.*API key not valid"):
        asyncio.run(real_call_gemini("Bonjour"))


def test_gemini_text_reports_truncation_and_blocking():
    with pytest.raises(RuntimeError, match="MAX_TOKENS"):
        ai_service._gemini_text({"candidates": [{"content": {"parts": []}, "finishReason": "MAX_TOKENS"}]})
    with pytest.raises(RuntimeError, match="SAFETY"):
        ai_service._gemini_text({"promptFeedback": {"blockReason": "SAFETY"}})


def test_ai_routes_to_gemini_and_reports_info(monkeypatch):
    monkeypatch.setattr(ai_service, "AI_PROVIDER", "gemini")
    calls = []

    async def fake_gemini(prompt, max_tokens=2048, temperature=0.2):
        calls.append(prompt)
        return '{"ok": true}'

    monkeypatch.setattr(ai_service, "_call_gemini", fake_gemini)

    assert asyncio.run(ai_service._call_ai_json("Prompt", task="test")) == {"ok": True}
    assert calls == ["Prompt"]
    assert ai_service.get_ai_info() == {"provider": "gemini", "model": ai_service.GEMINI_MODEL}
