"""Tokeniser for the regular expression syntax the diagnosis engine can edit.

Every token keeps its position in the source, so joining the tokens gives the pattern back
unchanged. Valid Python syntax outside the supported set (look-around, back-references, named
groups, flags) raises Unsupported: the answer is still checked, but not diagnosed."""
from __future__ import annotations

import re
from dataclasses import dataclass

LITERAL, DOT, CLASS, SHORTHAND, QUANT, ANCHOR, OPEN, CLOSE, ALT = (
    "literal", "dot", "class", "shorthand", "quant", "anchor", "open", "close", "alt")
ATOMS = (LITERAL, DOT, CLASS, SHORTHAND)


class Unsupported(ValueError):
    pass


@dataclass(frozen=True)
class Token:
    kind: str
    text: str
    start: int

    @property
    def end(self) -> int:
        return self.start + len(self.text)


_BRACES = re.compile(r"\{(\d*)(,?)(\d*)\}")


def tokenize(pattern: str) -> list[Token]:
    out: list[Token] = []
    i, n = 0, len(pattern)

    def add(kind: str, length: int) -> None:
        nonlocal i
        out.append(Token(kind, pattern[i:i + length], i))
        i += length

    while i < n:
        c = pattern[i]
        if c == "\\":
            nxt = pattern[i + 1:i + 2]
            if not nxt:
                raise ValueError("pattern ends with a backslash")
            if nxt in "dDwWsS":
                add(SHORTHAND, 2)
            elif nxt in "bBAZ" or nxt.isdigit() or nxt in "xuUN":
                raise Unsupported(f"\\{nxt}")
            else:
                add(LITERAL, 2)
        elif c == "[":
            j = i + 1
            if pattern[j:j + 1] == "^":
                j += 1
            if pattern[j:j + 1] == "]":
                j += 1
            while j < n and pattern[j] != "]":
                j += 2 if pattern[j] == "\\" else 1
            if j >= n:
                raise ValueError("unterminated character class")
            add(CLASS, j + 1 - i)
        elif c == "(":
            if pattern[i:i + 3] == "(?:":
                add(OPEN, 3)
            elif pattern[i:i + 2] == "(?":
                raise Unsupported(pattern[i:i + 3])
            else:
                add(OPEN, 1)
        elif c == ")":
            add(CLOSE, 1)
        elif c == "|":
            add(ALT, 1)
        elif c in "^$":
            add(ANCHOR, 1)
        elif c == ".":
            add(DOT, 1)
        elif c in "*+?" or (c == "{" and _is_quant(pattern, i)):
            size = 1 if c != "{" else _BRACES.match(pattern, i).end() - i
            if pattern[i + size:i + size + 1] in ("?", "+"):
                raise Unsupported("lazy or possessive quantifier")
            add(QUANT, size)
        else:
            add(LITERAL, 1)
    return out


def _is_quant(pattern: str, i: int) -> bool:
    m = _BRACES.match(pattern, i)
    return bool(m and (m.group(1) or m.group(3)))


@dataclass(frozen=True)
class Item:
    """An atom or a whole group, with its quantifier: token indexes [start, end)."""
    start: int
    end: int
    quant: int | None      # index of the quantifier token


def branches(tokens: list[Token]) -> list[tuple[int, int, bool]]:
    """Every bracket level as (start, end, has_alternation) over token indexes. The first is the top level."""
    spans, stack = [], []
    for i, t in enumerate(tokens):
        if t.kind == OPEN:
            stack.append(i)
        elif t.kind == CLOSE and stack:
            spans.append((stack.pop() + 1, i))
    levels = [(0, len(tokens)), *sorted(spans)]
    return [(a, b, any(True for _ in _alts(tokens, a, b))) for a, b in levels]


def _alts(tokens: list[Token], a: int, b: int):
    depth = 0
    for i in range(a, b):
        k = tokens[i].kind
        depth += (k == OPEN) - (k == CLOSE)
        if k == ALT and depth == 0:
            yield i


def items(tokens: list[Token], a: int, b: int) -> list[list[Item]]:
    """Runs of neighbouring items on one level. Anchors and | end a run."""
    runs: list[list[Item]] = [[]]
    i = a
    while i < b:
        t = tokens[i]
        if t.kind in (ANCHOR, ALT):
            runs.append([])
            i += 1
            continue
        j = i + 1
        if t.kind == OPEN:
            depth = 1
            while j < b and depth:
                depth += (tokens[j].kind == OPEN) - (tokens[j].kind == CLOSE)
                j += 1
        q = j if j < b and tokens[j].kind == QUANT else None
        end = j + 1 if q is not None else j
        runs[-1].append(Item(i, end, q))
        i = end
    return [r for r in runs if r]
