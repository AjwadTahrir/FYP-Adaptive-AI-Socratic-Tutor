"""The contract between a course and the rest of the platform (report Section 4.5).

The tutor, the learner model and the policy use only this interface, so a second course
needs a new module here and no change there."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Protocol


@dataclass(frozen=True)
class Misconception:
    code: str              # label used by the diagnosis engine
    skill: str             # skill code
    name: str              # shown to staff only (FR5-6)
    idea: str              # neutral wording for the learner's own progress page (open mode only)
    description: str
    example: str           # a typical wrong pattern
    example_task: str
    question: str          # teaching material; {focus} = the part of the learner's answer concerned
    hint: str
    explanation: str
    worked_example: str    # always on a different problem
    note: str              # short margin note beside the learner's answer


@dataclass(frozen=True)
class Skill:
    code: str
    letter: str            # A-D in the allocation schedule
    name: str
    summary: str
    sort_order: int


@dataclass
class Diagnosis:
    """Result of one search. A repair that passes is evidence for a misconception, not proof."""
    code: Optional[str] = None                 # None = UNKNOWN
    repair: Optional[str] = None
    focus: Optional[tuple[int, int]] = None    # span of the learner's answer that the repair changes
    edits_tried: int = 0
    level: int = 0                             # 1 = single edits, 2 = pairs with the same label
    reason: Optional[str] = None               # why it is unknown
    time_ms: int = 0
    working: list[tuple[str, str]] = field(default_factory=list)   # (label, repaired pattern)

    @property
    def is_unknown(self) -> bool:
        return self.code is None


class CourseModule(Protocol):
    course: str
    skills: tuple[Skill, ...]
    misconceptions: tuple[Misconception, ...]

    def check(self, answer: str, tests: list[dict]): ...
    def diagnose(self, answer: str, tests: list[dict], **limits) -> Diagnosis: ...
