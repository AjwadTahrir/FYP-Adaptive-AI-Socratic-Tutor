"""Deliberately wrong versions of a reference solution, one misconception each (FR13-4).

The problem editor and the tests use them to check that the hidden test strings can tell the intended
idea from a likely mistake. They are the reverse of the repairs in edits.py."""
from __future__ import annotations

import re

from app.checker import check_pattern
from app.course.regex import edits as ed
from app.course.regex.tokens import CLASS, CLOSE, OPEN, QUANT, Unsupported, tokenize


def mutants(reference: str) -> list[tuple[str, str]]:
    """(misconception code, wrong pattern) pairs."""
    try:
        ts = tokenize(reference)
    except (Unsupported, ValueError):
        return []
    out: list[tuple[str, str]] = []
    cut = lambda a, b, new="": reference[:a] + new + reference[b:]  # noqa: E731

    stack = []
    for i, t in enumerate(ts):
        if t.kind == OPEN:
            stack.append(i)
        elif t.kind == CLOSE and stack:
            o = ts[stack.pop()]
            body = reference[o.end:t.start]
            plain = body.replace("|", "")
            if plain.isalnum():
                if "|" in body:
                    out += [(ed.CLASS_AS_GROUP, cut(o.start, t.end, f"[{body}]")),
                            (ed.ALTERNATION_SCOPE, cut(o.start, t.end, body))]
                elif i + 1 < len(ts) and ts[i + 1].kind == QUANT and len(body) > 1:
                    out.append((ed.QUANTIFIER_SCOPE, cut(o.start, t.end, body)))
        elif t.kind == CLASS and len(re.findall(r".-.", t.text)) > 1:
            for r in re.finditer(r"(?<!\\).-.", t.text):
                out.append((ed.INCOMPLETE_RANGE, cut(t.start + r.start(), t.start + r.end())))
        elif t.text == r"\.":
            out.append((ed.UNESCAPED_DOT, cut(t.start, t.end, ".")))
        elif t.text in "*+" and t.kind == QUANT:
            out.append((ed.STAR_PLUS, cut(t.start, t.end, "+" if t.text == "*" else "*")))
        elif t.kind == QUANT and t.text[0] == "{":
            m = re.fullmatch(r"\{(\d+)(,?)(\d*)\}", t.text)
            if m:
                lo, comma, hi = int(m[1]), m[2], m[3]
                wrong = [f"{{{lo},}}"] if not comma else [f"{{{lo + 1},}}"] if not hi else [f"{{{lo},}}", f"{{{lo + 1},{hi}}}"]
                out += [(ed.REPEAT_COUNT, cut(t.start, t.end, w)) for w in wrong if w != t.text]
    starts, ends = reference.startswith("^"), reference.endswith("$") and not reference.endswith(r"\$")
    if starts:
        out.append((ed.ANCHORS, reference[1:]))
    if ends:
        out.append((ed.ANCHORS, reference[:-1]))
    if starts != ends:
        out.append((ed.ANCHORS, reference + "$" if starts else "^" + reference))
    return list(dict.fromkeys(out))


def suggest_string(reference: str, wrong: str, tests: list[dict]) -> dict | None:
    """The shortest nearby string on which the two patterns disagree, with its expected result."""
    have = {t["text"] for t in tests}
    base = sorted({t["text"] for t in tests}, key=len)[:12]
    chars = sorted({c for s in base for c in s})[:12] + ["x", "7", "Z", " "]
    pool = {""}
    for s in base:
        pool |= {s + c for c in chars} | {c + s for c in chars} | {s[:i] + s[i + 1:] for i in range(len(s))}
        pool |= {s[:i] + s[i] + s[i:] for i in range(len(s))} | {s[:i] + "x" + s[i + 1:] for i in range(len(s))}
        pool |= {s + t for t in base[:6]}
    for s in sorted(pool - have, key=lambda x: (len(x), x)):
        a = check_pattern(reference, [{"text": s, "match": True}], timeout_s=0.05)
        b = check_pattern(wrong, [{"text": s, "match": True}], timeout_s=0.05)
        if a.valid and b.valid and a.is_correct != b.is_correct:
            return {"text": s, "match": a.is_correct}
    return None


def coverage(reference: str, tests: list[dict]) -> list[dict]:
    """Each wrong pattern, whether the strings reject it, and a string to add when they do not."""
    rows = []
    for code, wrong in mutants(reference):
        rejected = not check_pattern(wrong, tests).is_correct
        fix = None if rejected else suggest_string(reference, wrong, tests)
        if not rejected and fix is None:
            continue                            # no difference found: the "wrong" pattern looks equivalent
        rows.append({"code": code, "pattern": wrong, "rejected": rejected, "suggestion": fix})
    return rows
