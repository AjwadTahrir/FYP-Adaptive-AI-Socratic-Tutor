"""States of a misconception (report Section 4.4.2, Figure 4.18). Pure and course-independent.

"Targeted help" is a hint, an explanation or a worked example about the misconception. A Socratic
question is not: Section 3.4 names "a hint or an explanation", and counting questions would make the
state "repeated" impossible to reach."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

NEW, REPEATED, RETURNED, RESOLVED = "new", "repeated", "returned", "resolved"


@dataclass
class History:
    status: Optional[str] = None
    times_seen: int = 0
    last_help: Optional[str] = None       # last targeted help that the learner actually saw
    recurrences: int = 0                  # times it came back after being resolved


def seen(h: History) -> History:
    if h.status is None:
        status = NEW
    elif h.status == RESOLVED or h.last_help:
        status = RETURNED
    else:
        status = REPEATED
    return History(status, h.times_seen + 1, h.last_help, h.recurrences + (h.status == RESOLVED))


def helped(h: History, action: str) -> History:
    return History(h.status, h.times_seen, action, h.recurrences)


def resolved(h: History) -> History:
    return h if h.status is None else History(RESOLVED, h.times_seen, h.last_help, h.recurrences)
