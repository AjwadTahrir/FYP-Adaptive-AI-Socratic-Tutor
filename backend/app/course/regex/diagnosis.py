"""Repair-based diagnosis (report Section 4.9.1, Algorithm 4.1).

Finds the smallest set of labelled edits that makes a wrong pattern pass every hidden test string.
Deterministic and bounded: the same pattern and tests give the same candidates in the same order.
The time limit is a safety net above the edit limit; a search it stops is always UNKNOWN."""
from __future__ import annotations

import re
import time

from app.checker import check_pattern, clean_pattern
from app.course.base import Diagnosis
from app.course.regex.edits import Edit, create_edits
from app.course.regex.tokens import Unsupported

MAX_EDITS = 1500
TIME_LIMIT_S = 0.8              # NFR08: under one second
MATCH_LIMIT_S = 0.05            # for one test string of one candidate

SEVERAL, NO_REPAIR, LIMIT, UNSUPPORTED, INVALID = "several_labels", "no_repair", "limit", "unsupported", "invalid"


class _Stopped(Exception):
    pass


def diagnose(answer: str, tests: list[dict], *, max_edits: int = MAX_EDITS, time_limit_s: float = TIME_LIMIT_S,
             clock=time.perf_counter) -> Diagnosis:
    start = clock()
    pattern = clean_pattern(answer)
    out = Diagnosis()

    def finish(reason: str | None = None) -> Diagnosis:
        out.reason = reason
        out.time_ms = int((clock() - start) * 1000)
        return out

    def passes(candidate: str) -> bool:
        left = time_limit_s - (clock() - start)
        if out.edits_tried >= max_edits or left <= 0:
            raise _Stopped
        out.edits_tried += 1
        res = check_pattern(candidate, tests, timeout_s=max(0.001, min(MATCH_LIMIT_S, left)))
        if res.timed_out:
            raise _Stopped                      # cannot be ruled out, so the level is not complete
        return res.is_correct

    try:
        re.compile(pattern)
    except re.error:
        return finish(INVALID)
    try:
        singles = create_edits(pattern, tests)
    except Unsupported:
        return finish(UNSUPPORTED)
    except ValueError:
        return finish(INVALID)

    working: list[Edit] = []
    try:
        out.level = 1
        working = [e for e in singles if passes(e.pattern)]
        if not working:
            out.level = 2
            tried = {(e.label, e.pattern) for e in singles}
            for first in singles:
                for second in create_edits(first.pattern, tests, first.label):
                    key = (second.label, second.pattern)
                    if key in tried or second.pattern == pattern:
                        continue
                    tried.add(key)
                    if passes(second.pattern):
                        working.append(Edit(second.label, second.pattern, first.start, first.end))
    except _Stopped:
        return finish(LIMIT)                    # even if a repair already worked (Section 4.9.1)

    out.working = [(e.label, e.pattern) for e in working]
    labels = {e.label for e in working}
    if not labels:
        return finish(NO_REPAIR)
    if len(labels) > 1:
        return finish(SEVERAL)
    best = min(working, key=lambda e: len(e.pattern))       # ties: the first one tried
    out.code, out.repair, out.focus = best.label, best.pattern, (best.start, best.end)
    return finish()
