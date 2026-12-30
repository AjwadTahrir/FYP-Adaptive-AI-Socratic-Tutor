"""Hosted LLM access (FR7-2: called only from the backend).

One fixed provider, model and generation settings for the whole study (C006,
FR7-8). Set them with LLM_PROVIDER, LLM_MODEL, LLM_TEMPERATURE and
LLM_MAX_TOKENS. LLM_PROVIDER=mock gives deterministic offline replies for
development and tests.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Optional

from app.config import settings


@dataclass
class LLMResult:
    text: str
    model: str
    tokens_in: Optional[int] = None
    tokens_out: Optional[int] = None
    latency_ms: Optional[int] = None
    error: Optional[str] = None


class LLMError(RuntimeError):
    pass


async def complete(system: str, messages: list[dict], *, max_tokens: Optional[int] = None,
                   temperature: Optional[float] = None) -> LLMResult:
    provider = settings.llm_provider
    max_tokens = max_tokens or settings.llm_max_tokens
    temperature = settings.llm_temperature if temperature is None else temperature
    start = time.perf_counter()
    try:
        if provider == "mock":
            res = _mock(system, messages)
        elif provider == "anthropic":
            res = await _anthropic(system, messages, max_tokens, temperature)
        elif provider == "openai":
            res = await _openai(system, messages, max_tokens, temperature)
        elif provider == "gemini":
            res = await _gemini(system, messages, max_tokens, temperature)
        else:
            raise LLMError(f"unknown LLM_PROVIDER {provider}")
    except LLMError:
        raise
    except Exception as exc:  # network errors, bad responses
        raise LLMError(str(exc)) from exc
    res.latency_ms = int((time.perf_counter() - start) * 1000)
    return res


async def _post(url: str, headers: dict, body: dict) -> dict:
    import httpx
    async with httpx.AsyncClient(timeout=settings.llm_timeout_s) as client:
        r = await client.post(url, headers=headers, json=body)
    if r.status_code >= 400:
        raise LLMError(f"{r.status_code}: {r.text[:300]}")
    return r.json()


async def _anthropic(system, messages, max_tokens, temperature) -> LLMResult:
    # Current Claude models think before answering and the thinking counts toward max_tokens,
    # so keep max_tokens well above the reply length and use a low effort for short replies.
    # They also reject temperature, so it is only sent when LLM_TEMPERATURE is set explicitly.
    body = {"model": settings.llm_model, "max_tokens": max_tokens, "system": system, "messages": messages}
    if temperature is not None:
        body["temperature"] = temperature
    if settings.llm_effort:
        body["output_config"] = {"effort": settings.llm_effort}
    data = await _post(f"{settings.llm_base_url or 'https://api.anthropic.com'}/v1/messages",
                       {"x-api-key": settings.llm_api_key, "anthropic-version": "2023-06-01"}, body)
    if data.get("stop_reason") == "refusal":      # HTTP 200, but the model declined: use the fallback
        raise LLMError(f"refusal: {(data.get('stop_details') or {}).get('category')}")
    text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    u = data.get("usage", {})
    return LLMResult(text, data.get("model", settings.llm_model), u.get("input_tokens"), u.get("output_tokens"))


async def _openai(system, messages, max_tokens, temperature) -> LLMResult:
    body = {"model": settings.llm_model, "max_completion_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, *messages]}
    if temperature is not None:
        body["temperature"] = temperature
    data = await _post(f"{settings.llm_base_url or 'https://api.openai.com/v1'}/chat/completions",
                       {"Authorization": f"Bearer {settings.llm_api_key}"}, body)
    text = data["choices"][0]["message"].get("content") or ""
    u = data.get("usage", {})
    return LLMResult(text, data.get("model", settings.llm_model), u.get("prompt_tokens"), u.get("completion_tokens"))


async def _gemini(system, messages, max_tokens, temperature) -> LLMResult:
    contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
                for m in messages]
    gen = {"maxOutputTokens": max_tokens}
    if temperature is not None:
        gen["temperature"] = temperature
    body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents, "generationConfig": gen}
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.llm_model}:generateContent"
    data = await _post(url, {"x-goog-api-key": settings.llm_api_key}, body)
    cand = (data.get("candidates") or [{}])[0]
    text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []))
    u = data.get("usageMetadata", {})
    return LLMResult(text, data.get("modelVersion", settings.llm_model),
                     u.get("promptTokenCount"), u.get("candidatesTokenCount"))


# ---------------------------------------------------------------- mock

_MOCK = {
    "challenge": "Nice work: your pattern passes every test, and your explanation names the right idea. Ready for a harder one? {next}",
    "ask_why": "Your pattern passes all the tests. Can you explain in your own words why it works, for example what each part does?",
    "guiding_question": "You have made a start. Look at the test strings: which one does your pattern handle differently from what the problem asks?",
    "give_hint": "Good that you asked. Hint: {hint} What would you change in your pattern?",
    "simplify_or_worked_step": "Let's take it one step at a time. {hint} Can you write just that first part?",
    "simpler_question": "Let's try a smaller piece. Which single character class or symbol would cover the first part of the strings?",
    "offer_hint": "Take your time. If it helps: {hint} What would the first part of your pattern be?",
    "explain_then_check": "You are close. {hint} Quick check: how would you change your pattern using that idea?",
    "explain_why_it_works": "Well done, it passes every test. Each part of your pattern handles one requirement of the problem. {next}",
    "direct_answer": "Here is a pattern that works: <solution>{ref}</solution> Each part matches one requirement in the problem.",
}


def _mock_klass(action: str, last: str) -> str:
    """Canned replies for development: the teaching material word for word, or a general text."""
    from app.llm.klass_prompts import MOCK_GENERAL
    if (m := re.search(r"^MATERIAL: (.*)$", last, re.M)):
        return m.group(1)
    if (h := re.search(r"^GENERAL HINT: (.*)$", last, re.M)):
        return h.group(1) + " What would you change?"
    return MOCK_GENERAL[action]


def _mock(system: str, messages: list[dict]) -> LLMResult:
    last = messages[-1]["content"] if messages else ""
    if "reasoning_level" in last:                       # scoring request
        expl = re.search(r"Learner's explanation: (.*)\n", last)
        words = len((expl.group(1) if expl else "").split())
        lvl = 1 if words < 3 else 2 if words < 8 else 3 if words < 20 else 4
        return LLMResult(f'{{"reasoning_level": {lvl}, "reasoning_score": {lvl * 2 + 1}, "concept_level": {lvl}}}', "mock")
    if (kl := re.search(r"KLASS ACTION (\w+): ", last)):
        text = _mock_klass(kl.group(1), last)
        return LLMResult(text, "mock", len(system.split()), len(text.split()))
    action = re.search(r"ACTION: (.*)", last)
    key = next((k for k, v in _ACTION_TEXT.items() if action and action.group(1).startswith(v[:40])), "guiding_question")
    ref = re.search(r"Reference solution \(never show it in ask mode\): (.*)", system)
    hints = re.search(r"HINTS \(use hint \d+ next\): ([^|\n]*)", last)
    nxt = re.search(r"NEXT PROBLEM: (.*)", last)
    text = _MOCK[key].format(ref=ref.group(1).strip() if ref else "", hint=(hints.group(1).strip() if hints else
                             "Look again at what each part of your pattern matches."),
                             next=("Next: " + nxt.group(1)) if nxt else "")
    text += " Keep going - patience pays off."
    return LLMResult(text.strip(), "mock", len(system.split()), len(text.split()))


from app.llm.prompts import ACTIONS as _ACTION_TEXT  # noqa: E402
