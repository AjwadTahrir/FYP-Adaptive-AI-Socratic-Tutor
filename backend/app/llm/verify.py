"""Checks on every LLM reply before it is shown (FR7-3, FR7-4, FR7-7)."""
from __future__ import annotations

import json
import re

from app.checker import check_pattern

# Phrasings that describe the learner rather than the answer (FR7-7). Over-blocking
# only costs a regeneration; missing one shows a labelling reply to the learner.
_YOU = r"\byou(?:'re| are| seem| seem to be| appear| appear to be| look| sound| might be| may be)"
NO_LABEL = [
    r"\byou (?:do not|don't|didn't|did not|still don't|still do not|may not|might not)"
    r" (?:really |fully |quite |yet |seem to |appear to )?(?:understand|get|grasp|know)\b",
    r"\byou (?:haven't|have not|hadn't) (?:yet |really |fully |quite )?(?:understood|grasped|got|learned|learnt)\b",
    r"\byou(?:'ve| have)? misunderstood\b",
    r"\byour (?:confusion|misunderstanding|lack of understanding)\b",
    _YOU + r" (?:clearly |still |a (?:bit|little) |quite |very |really |rather |getting )?"
           r"(?:confused|lost|stuck|struggling|frustrated)\b",
    _YOU + r" (?:having|to have) (?:trouble|difficulty|difficulties|a hard time)\b",
    r"\byou (?:lack|have no) (?:understanding|idea|clue)\b",
    _YOU + r" (?:bad|weak|slow|not good|terrible|hopeless) at\b",
    r"\b(?:that|this) (?:is|was) (?:a )?(?:stupid|dumb|silly)\b",
]
_NO_LABEL_RX = [re.compile(p, re.I) for p in NO_LABEL]
_SOLUTION_RX = re.compile(r"<solution>(.*?)</solution>", re.S | re.I)
_CODE_RX = re.compile(r"`([^`\n]{1,200})`")


def labels_learner(text: str) -> bool:
    return any(rx.search(text) for rx in _NO_LABEL_RX)


def solutions(text: str) -> list[str]:
    return [s.strip().strip("`").strip() for s in _SOLUTION_RX.findall(text)]


def code_spans(text: str) -> list[str]:
    return [c.strip() for c in _CODE_RX.findall(text)]


_META = set("\\[]^$*+?{}|()")
_EDGE = "\"'.,;:!?)("


def bare_patterns(text: str) -> list[str]:
    """Pattern-like words outside backticks: single words and pairs of neighbouring
    words (for patterns with a space), with and without surrounding punctuation.
    Only candidates containing a regex metacharacter are kept, so plain words are skipped."""
    words = _CODE_RX.sub(" ", _SOLUTION_RX.sub(" ", text)).split()
    chunks = words + [f"{a} {b}" for a, b in zip(words, words[1:])]
    out = []
    for c in chunks:
        for cand in {c, c.strip(_EDGE), c.rstrip(_EDGE), c[:-1] if c[-1:] in ".,;:!?" else c}:
            if len(cand) >= 2 and _META & set(cand) and cand not in out:
                out.append(cand)
    return out


def leaks_answer(text: str, problem: dict, allowed: tuple = ()) -> bool:
    """Ask mode: any pattern in the reply that already solves the problem is a leak,
    in backticks or not. Patterns the learner wrote themselves (allowed) may be quoted back."""
    if solutions(text):
        return True
    for c in code_spans(text) + bare_patterns(text):
        if c in allowed:
            continue
        if c == problem["reference"] or (len(c) >= 2 and check_pattern(c, problem["tests"], timeout_s=0.2).is_correct):
            return True
    return False


def wrong_solution(text: str, problem: dict) -> bool:
    """Explain mode: a pattern presented as the solution must actually pass the tests."""
    return any(not check_pattern(s, problem["tests"], timeout_s=0.2).is_correct for s in solutions(text))


def problems_with(text: str, mode: str, problem: dict, allowed: tuple = ()) -> list[str]:
    issues = []
    if not text or not text.strip():
        issues.append("empty")
        return issues
    if labels_learner(text):
        issues.append("labels the learner")
    if mode == "ask" and leaks_answer(text, problem, allowed):
        issues.append("reveals the answer in ask mode")
    if mode == "explain" and wrong_solution(text, problem):
        issues.append("solution fails the tests")
    return issues


_CATEGORY_RX = re.compile(r"\bmisconceptions?\b|\bdiagnos\w+", re.I)


def problems_with_klass(text: str, problem: dict, allowed: tuple, max_words: int) -> list[str]:
    """Checks for both Klass policies (Table 4.48). Stricter than the report on one point: explanations may not
    show a passing pattern either, so no reply hands over the answer. Quoting the learner's own pattern is fine."""
    if not text or not text.strip():
        return ["empty"]
    issues = []
    if leaks_answer(text, problem, allowed):
        issues.append("reveals a pattern that solves the problem")
    if labels_learner(text) or _CATEGORY_RX.search(text):
        issues.append("labels the learner")
    if len(text.split()) > max_words * 1.5:
        issues.append("is too long")
    return issues


def for_display(text: str) -> str:
    return _SOLUTION_RX.sub(lambda m: "`" + m.group(1).strip().strip("`") + "`", text).strip()


def parse_score(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
        lvl = int(d.get("reasoning_level"))
        if 1 <= lvl <= 4:
            return {"reasoning_level": lvl, "reasoning_score": d.get("reasoning_score"),
                    "concept_level": d.get("concept_level")}
    except (ValueError, TypeError):
        return None
    return None
