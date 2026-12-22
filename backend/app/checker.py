"""Automatic answer checking for regular expression items (FR2-4, FR4-1).

A learner's pattern is run with Python's re semantics (search) against the
item's hidden test strings. Learner patterns can backtrack catastrophically,
so every check runs with a time limit: through the `regex` package's timeout
when it is installed, otherwise in a separate process that is killed on timeout.
"""
from __future__ import annotations

import multiprocessing as mp
import re
from dataclasses import dataclass, field
from typing import Optional

MAX_PATTERN_LEN = 200
TIMEOUT_S = 0.5

try:  # preferred: per-call timeout, no extra process
    import regex as _rx  # type: ignore
except ImportError:  # pragma: no cover - depends on environment
    _rx = None


@dataclass
class CheckResult:
    valid: bool
    error: Optional[str] = None
    passed: int = 0
    total: int = 0
    failing: list = field(default_factory=list)   # [(text, expected_match)]
    timed_out: bool = False

    @property
    def is_correct(self) -> bool:
        return self.valid and self.total > 0 and self.passed == self.total

    @property
    def correctness_level(self) -> int:
        """Rubric Table 3.3, correctness row (4 = fully correct ... 1 = incorrect)."""
        if not self.valid or self.total == 0:
            return 1
        ratio = self.passed / self.total
        if ratio == 1:
            return 4
        if ratio >= 0.75:
            return 3
        if ratio >= 0.4:
            return 2
        return 1


def clean_pattern(p: str) -> str:
    p = (p or "").strip()
    if len(p) >= 2 and p[0] == "/" and p.rfind("/") > 0:   # accept /pattern/ style
        p = p[1:p.rfind("/")]
    if len(p) >= 2 and p[0] == p[-1] and p[0] in "\"'`":
        p = p[1:-1]
    if p.startswith("r\"") or p.startswith("r'"):
        p = p[2:-1]
    return p


def _run_tests(pattern: str, tests: list[dict]) -> list[bool]:
    rx = re.compile(pattern)
    return [bool(rx.search(t["text"])) == bool(t["match"]) for t in tests]


def _worker(pattern, tests, q):  # pragma: no cover - runs in a child process
    try:
        q.put(("ok", _run_tests(pattern, tests)))
    except Exception as exc:  # noqa: BLE001
        q.put(("err", str(exc)))


def check_pattern(pattern: str, tests: list[dict], timeout_s: float = TIMEOUT_S) -> CheckResult:
    pattern = clean_pattern(pattern)
    total = len(tests)
    if not pattern:
        return CheckResult(False, "empty pattern", total=total)
    if len(pattern) > MAX_PATTERN_LEN:
        return CheckResult(False, "pattern is too long", total=total)
    try:
        re.compile(pattern)
    except re.error as exc:
        return CheckResult(False, f"not a valid pattern: {exc.msg}", total=total)

    if _rx is not None:
        try:
            rx = _rx.compile(pattern, flags=_rx.VERSION0)
            results = [bool(rx.search(t["text"], timeout=timeout_s)) == bool(t["match"]) for t in tests]
        except TimeoutError:
            return CheckResult(False, "pattern took too long to run", total=total, timed_out=True)
        except Exception as exc:  # noqa: BLE001
            return CheckResult(False, str(exc), total=total)
    else:
        ctx = mp.get_context("fork") if "fork" in mp.get_all_start_methods() else mp.get_context()
        q = ctx.Queue()
        proc = ctx.Process(target=_worker, args=(pattern, tests, q), daemon=True)
        proc.start()
        proc.join(timeout_s * max(1, total))
        if proc.is_alive():
            proc.kill()
            proc.join()
            return CheckResult(False, "pattern took too long to run", total=total, timed_out=True)
        status, payload = q.get() if not q.empty() else ("err", "checker failed")
        if status == "err":
            return CheckResult(False, payload, total=total)
        results = payload

    failing = [(t["text"], bool(t["match"])) for t, ok in zip(tests, results) if not ok]
    return CheckResult(True, None, sum(results), total, failing)


def matches_of(pattern: str, options: list[str]) -> list[str]:
    """Which of the options a (trusted, author-written) pattern matches."""
    rx = re.compile(pattern)
    return [o for o in options if rx.search(o)]


def score_predict(selected: list[str], key: list[str]) -> bool:
    return set(selected or []) == set(key or [])
