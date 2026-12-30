"""Does a tutor reply hand over a working pattern?"""
from __future__ import annotations

import re

from app.checker import check_pattern

_SOLUTION_RX = re.compile(r"<solution>(.*?)</solution>", re.S | re.I)
_CODE_RX = re.compile(r"`([^`\n]{1,200})`")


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
    """Any pattern in the reply that already solves the problem is a leak,
    in backticks or not. Patterns the learner wrote themselves (allowed) may be quoted back."""
    if solutions(text):
        return True
    for c in code_spans(text) + bare_patterns(text):
        if c in allowed:
            continue
        if c == problem["reference"] or (len(c) >= 2 and check_pattern(c, problem["tests"], timeout_s=0.2).is_correct):
            return True
    return False
