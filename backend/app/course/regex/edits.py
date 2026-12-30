"""Labelled single edits (report Table 4.46). Each edit corrects one misconception."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterator

from app.course.regex.tokens import (ALT, ANCHOR, ATOMS, CLASS, CLOSE, DOT, QUANT, Token, branches, items,
                                     tokenize)

CLASS_AS_GROUP = "class_as_group"
INCOMPLETE_RANGE = "incomplete_range"
UNESCAPED_DOT = "unescaped_dot"
STAR_PLUS = "star_plus"
REPEAT_COUNT = "repeat_count"
ANCHORS = "anchor"
QUANTIFIER_SCOPE = "quantifier_scope"
ALTERNATION_SCOPE = "alternation_scope"
LABELS = (CLASS_AS_GROUP, INCOMPLETE_RANGE, UNESCAPED_DOT, STAR_PLUS, REPEAT_COUNT, ANCHORS,
          QUANTIFIER_SCOPE, ALTERNATION_SCOPE)

MAX_COUNT = 6                       # repeat counts tried: 0..6 and the neighbours of the learner's numbers
_RANGE = re.compile(r"(.)-(.)")


@dataclass(frozen=True)
class Edit:
    label: str
    pattern: str
    start: int                      # part of the edited pattern that the edit concerns
    end: int


def create_edits(pattern: str, tests: list[dict], label: str | None = None) -> list[Edit]:
    """All single edits, in a fixed order and without duplicates. Raises Unsupported or ValueError."""
    tokens = tokenize(pattern)
    makers = {CLASS_AS_GROUP: _class_as_group, INCOMPLETE_RANGE: _incomplete_range, UNESCAPED_DOT: _unescaped_dot,
              STAR_PLUS: _star_plus, REPEAT_COUNT: _repeat_count, ANCHORS: _anchors,
              QUANTIFIER_SCOPE: _quantifier_scope, ALTERNATION_SCOPE: _alternation_scope}
    out, seen = [], set()
    for name in LABELS if label is None else (label,):
        for e in makers[name](pattern, tokens, tests):
            if e.pattern != pattern and (name, e.pattern) not in seen:
                seen.add((name, e.pattern))
                out.append(e)
    return out


def _sub(pattern: str, start: int, end: int, new: str) -> str:
    return pattern[:start] + new + pattern[end:]


def _class_as_group(p: str, ts: list[Token], _tests) -> Iterator[Edit]:
    for t in ts:
        body = t.text[1:-1]
        if t.kind != CLASS or body.startswith("^") or len(body) < 2 or _RANGE.search(body) or "\\" in body:
            continue
        inner = "|".join(re.escape(x) for x in body.split("|"))
        yield Edit(CLASS_AS_GROUP, _sub(p, t.start, t.end, f"({inner})"), t.start, t.end)


def _incomplete_range(p: str, ts: list[Token], tests: list[dict]) -> Iterator[Edit]:
    wanted = sorted({c for s in tests if s["match"] for c in s["text"]})
    for t in ts:
        body = t.text[1:-1]
        if t.kind != CLASS or body.startswith("^") or "|" in body:
            continue
        adds = ["a-z", "A-Z", "0-9"]
        adds += [f"{a.swapcase()}-{b.swapcase()}" for a, b in _RANGE.findall(body) if a.isalpha() and b.isalpha()]
        adds += ["\\" + c if c in "\\]^-" else c for c in wanted if not re.search(t.text, c)]
        for a in dict.fromkeys(adds):
            if a not in body:
                yield Edit(INCOMPLETE_RANGE, _sub(p, t.end - 1, t.end - 1, a), t.start, t.end)


def _unescaped_dot(p: str, ts: list[Token], _tests) -> Iterator[Edit]:
    for t in ts:
        if t.kind == DOT:
            yield Edit(UNESCAPED_DOT, _sub(p, t.start, t.end, r"\."), t.start, t.end)


def _star_plus(p: str, ts: list[Token], _tests) -> Iterator[Edit]:
    for i, t in enumerate(ts):
        if t.kind == QUANT and t.text in "*+?":
            for q in ("*", "+", "?", ""):
                if q != t.text:
                    yield Edit(STAR_PLUS, _sub(p, t.start, t.end, q), ts[i - 1].start if i else t.start, t.end)
        elif (t.kind in ATOMS or t.kind == CLOSE) and not (i + 1 < len(ts) and ts[i + 1].kind == QUANT):
            for q in "*+?":
                yield Edit(STAR_PLUS, _sub(p, t.end, t.end, q), t.start, t.end)


def _repeat_count(p: str, ts: list[Token], _tests) -> Iterator[Edit]:
    for t in ts:
        if t.kind != QUANT or t.text[0] != "{":
            continue
        used = [int(x) for x in re.findall(r"\d+", t.text)]
        near = sorted({*range(MAX_COUNT + 1), *(n + d for n in used for d in (-1, 0, 1) if n + d >= 0)})
        for q in ([f"{{{a}}}" for a in near if a] + [f"{{{a},}}" for a in near]
                  + [f"{{{a},{b}}}" for a in near for b in near if a < b]):
            yield Edit(REPEAT_COUNT, _sub(p, t.start, t.end, q), t.start, t.end)


def _anchors(p: str, ts: list[Token], _tests) -> Iterator[Edit]:
    if not p.startswith("^"):
        yield Edit(ANCHORS, "^" + p, 0, ts[0].end if ts else 0)
    if not (ts and ts[-1].kind == ANCHOR and ts[-1].text == "$"):
        yield Edit(ANCHORS, p + "$", ts[-1].start if ts else 0, len(p))
    for t in ts:
        if t.kind == ANCHOR:
            yield Edit(ANCHORS, _sub(p, t.start, t.end, ""), t.start, t.end)


def _quantifier_scope(p: str, ts: list[Token], _tests) -> Iterator[Edit]:
    for a, b, _ in branches(ts):
        for run in items(ts, a, b):
            for k, it in enumerate(run):
                if it.quant is None:
                    continue
                q = ts[it.quant]
                for first in range(k - 1, -1, -1):          # group two or more items before the quantifier
                    s = ts[run[first].start].start
                    yield Edit(QUANTIFIER_SCOPE, p[:s] + "(" + p[s:q.start] + ")" + p[q.start:], q.start, q.end)


def _alternation_scope(p: str, ts: list[Token], _tests) -> Iterator[Edit]:
    for a, b, has_alt in branches(ts):
        if not has_alt:
            continue
        lo = a + 1 if a < b and ts[a].kind == ANCHOR and ts[a].text == "^" else a
        hi = b - 1 if b > lo and ts[b - 1].kind == ANCHOR and ts[b - 1].text == "$" else b
        if (lo, hi) == (a, b):
            continue                                        # no anchor outside: brackets would change nothing
        s, e = ts[lo].start, ts[hi - 1].end
        bar = next(t for t in ts[lo:hi] if t.kind == ALT)
        yield Edit(ALTERNATION_SCOPE, p[:s] + "(" + p[s:e] + ")" + p[e:], bar.start, bar.end)
