"""Request shapes and response parsing for each provider, without network calls."""
import asyncio

import pytest

from app.config import settings
from app.llm import client

MSGS = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"},
        {"role": "user", "content": "help"}]


@pytest.fixture
def fake_post(monkeypatch):
    calls = []

    def install(response: dict):
        async def _post(url, headers, body):
            calls.append({"url": url, "headers": headers, "body": body})
            return response
        monkeypatch.setattr(client, "_post", _post)
        return calls
    return install


def use(monkeypatch, provider, **kw):
    monkeypatch.setattr(settings, "llm_provider", provider)
    monkeypatch.setattr(settings, "llm_model", kw.get("model", "m-1"))
    monkeypatch.setattr(settings, "llm_api_key", "KEY")
    monkeypatch.setattr(settings, "llm_base_url", "")
    monkeypatch.setattr(settings, "llm_temperature", kw.get("temperature"))
    monkeypatch.setattr(settings, "llm_effort", kw.get("effort"))
    monkeypatch.setattr(settings, "llm_max_tokens", 1024)


def run(coro):
    return asyncio.run(coro)


def test_anthropic(monkeypatch, fake_post):
    use(monkeypatch, "anthropic", model="claude-opus-5-5", effort="low")
    calls = fake_post({"model": "claude-opus-5-5", "stop_reason": "end_turn",
                       "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": "Good start."}],
                       "usage": {"input_tokens": 50, "output_tokens": 7}})
    res = run(client.complete("SYS", MSGS))
    body, headers = calls[0]["body"], calls[0]["headers"]
    assert calls[0]["url"] == "https://api.anthropic.com/v1/messages"
    assert headers["x-api-key"] == "KEY" and "anthropic-version" in headers
    assert body["system"] == "SYS" and body["messages"] == MSGS and body["max_tokens"] == 1024
    assert body["output_config"] == {"effort": "low"} and "temperature" not in body
    assert (res.text, res.model, res.tokens_in, res.tokens_out) == ("Good start.", "claude-opus-5-5", 50, 7)
    assert res.latency_ms is not None


def test_anthropic_refusal_is_an_error(monkeypatch, fake_post):
    use(monkeypatch, "anthropic")
    fake_post({"stop_reason": "refusal", "stop_details": {"type": "refusal", "category": "cyber"}, "content": []})
    with pytest.raises(client.LLMError, match="refusal: cyber"):
        run(client.complete("SYS", MSGS))


def test_openai(monkeypatch, fake_post):
    use(monkeypatch, "openai", temperature=0.2)
    calls = fake_post({"model": "m-1-2026", "choices": [{"message": {"content": "Try again."}}],
                       "usage": {"prompt_tokens": 9, "completion_tokens": 3}})
    res = run(client.complete("SYS", MSGS))
    body = calls[0]["body"]
    assert calls[0]["url"].endswith("/chat/completions") and calls[0]["headers"]["Authorization"] == "Bearer KEY"
    assert body["messages"][0] == {"role": "system", "content": "SYS"} and body["messages"][1:] == MSGS
    assert body["temperature"] == 0.2 and body["max_completion_tokens"] == 1024
    assert (res.text, res.model, res.tokens_in, res.tokens_out) == ("Try again.", "m-1-2026", 9, 3)


def test_gemini(monkeypatch, fake_post):
    use(monkeypatch, "gemini", temperature=0.2)
    calls = fake_post({"modelVersion": "m-1-001",
                       "candidates": [{"content": {"parts": [{"text": "Look "}, {"text": "closer."}]}}],
                       "usageMetadata": {"promptTokenCount": 11, "candidatesTokenCount": 2}})
    res = run(client.complete("SYS", MSGS))
    body = calls[0]["body"]
    assert calls[0]["url"].endswith("/models/m-1:generateContent")
    assert body["systemInstruction"] == {"parts": [{"text": "SYS"}]}
    assert [c["role"] for c in body["contents"]] == ["user", "model", "user"]
    assert body["generationConfig"] == {"maxOutputTokens": 1024, "temperature": 0.2}
    assert (res.text, res.model, res.tokens_in, res.tokens_out) == ("Look closer.", "m-1-001", 11, 2)


def test_unknown_provider_and_transport_errors(monkeypatch):
    use(monkeypatch, "nope")
    with pytest.raises(client.LLMError, match="unknown LLM_PROVIDER"):
        run(client.complete("SYS", MSGS))

    use(monkeypatch, "openai")

    async def broken(*a):
        raise ConnectionError("no network")
    monkeypatch.setattr(client, "_post", broken)
    with pytest.raises(client.LLMError, match="no network"):
        run(client.complete("SYS", MSGS))


def test_http_error_status(monkeypatch):
    import httpx
    use(monkeypatch, "anthropic")
    transport = httpx.MockTransport(lambda req: httpx.Response(429, text="rate limited"))
    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(transport=transport, **kw))
    with pytest.raises(client.LLMError, match="429"):
        run(client.complete("SYS", MSGS))
