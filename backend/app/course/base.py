"""The contract between a course and the rest of the platform (report Section 4.5).

The tutor, the learner model and the policy use only this interface, so a second course needs a new module here
and no change there. A course must supply `check`, `diagnose`, `clean` and `reveals_answer`, its content and its
wording. Everything else has a default that is built from those."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional

UNKNOWN = "unknown"        # the label of a wrong answer that fits no misconception, or several equally well


@dataclass
class CheckResult:
    """What checking one answer against the test strings of a problem gave."""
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


@dataclass(frozen=True)
class Misconception:
    code: str              # label used by the diagnosis engine; no two courses may share one
    skill: str             # skill code
    name: str              # shown to staff only (FR5-6)
    idea: str              # neutral wording for the learner's own progress page (open mode only)
    description: str
    example: str           # a typical wrong answer
    example_task: str
    question: str          # teaching material; {focus} = the part of the learner's answer concerned
    hint: str
    explanation: str
    worked_example: str    # always on a different problem
    note: str              # short margin note beside the learner's answer


@dataclass(frozen=True)
class Skill:
    code: str              # no two courses may share one
    letter: str            # A-D in the allocation schedule of the study
    name: str
    summary: str
    sort_order: int


@dataclass(frozen=True)
class Wording:
    """The words of a subject. The prompts and the tutor's own sentences are shared and filled in with these."""
    subject: str           # "a university student learning {subject}"
    answer: str            # what the learner writes: "your {answer}"
    an_answer: str         # the same with its article
    item: str              # one answer named in full, for the scoring and labelling prompts
    items: str             # the same in the plural: "Put {items} inside backticks"
    concept_example: str   # "uses the construct that fits the task, such as {concept_example}"
    fallback_ask: str      # shown when both drafts are refused: a question that fits every problem
    fallback_explain: str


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
    working: list[tuple[str, str]] = field(default_factory=list)   # (label, repaired answer)

    @property
    def is_unknown(self) -> bool:
        return self.code is None


RUBRIC = """Reasoning (Table 3.3):
Level 4 (8-10): explains why the answer works, clearly and in own words, using the right concepts.
Level 3 (5-7): explains partly; the key idea is present but some steps are missing.
Level 2 (3-4): restates the code or gives a vague reason.
Level 1 (0-2): no reasoning, or reasoning that contradicts the answer.
Concept use:
Level 4: uses the construct that fits the task, such as {concept_example}.
Level 3: uses the right construct, but awkwardly.
Level 2: uses an unsuitable construct that still partly works.
Level 1: does not use the relevant concept."""


class CourseModule(ABC):
    # ---- content
    course: str                                 # short code, stored with every skill
    title: str
    summary: str
    wording: Wording
    skills: tuple[Skill, ...]
    misconceptions: tuple[Misconception, ...]
    lessons: dict[str, dict]
    practice: tuple[dict, ...]
    checks: tuple[dict, ...]
    general_hints: tuple[str, ...]              # about the task, never about a particular mistake

    # ---- what every course must be able to do
    @abstractmethod
    def check(self, answer: str, tests: list[dict]) -> CheckResult: ...

    @abstractmethod
    def diagnose(self, answer: str, tests: list[dict], **limits) -> Diagnosis: ...

    @abstractmethod
    def clean(self, answer: str) -> str:
        """The answer without what a learner may add around it, such as quotes."""

    @abstractmethod
    def reveals_answer(self, text: str, problem: dict, allowed: tuple = ()) -> bool:
        """Does a reply hand over a solution? The learner's own answers (allowed) may be quoted back."""

    # ---- defaults
    def misconception(self, code: str) -> Misconception:
        return next(m for m in self.misconceptions if m.code == code)

    def coverage(self, reference: str, tests: list[dict]) -> list[dict]:
        """Likely wrong answers and whether the test strings reject them. A course that has none returns nothing."""
        return []

    def matches(self, answer: str, options: list[str]) -> list[str]:
        """Which options fit an answer written by an author. Raises if the answer cannot run."""
        out = []
        for o in options:
            res = self.check(answer, [{"text": o, "match": True}])
            if not res.valid:
                raise ValueError(res.error)
            if res.is_correct:
                out.append(o)
        return out

    def example_results(self, answer: str, examples: list[dict]) -> list[dict]:
        """The visible examples, with what the submitted answer did on each."""
        return [{**e, "actual": self.check(answer, [{"text": e["text"], "match": True}]).is_correct} for e in examples]

    def error_text(self, res: CheckResult) -> str:
        return res.error or ""

    def result_text(self, res: CheckResult) -> str:
        return f"{res.passed} of {res.total} test strings behave as the task asks"

    def feedback_text(self, res: CheckResult) -> str:
        """The factual result, the same in both versions. Hidden strings are counted but never named."""
        if res.timed_out:
            return f"That {self.wording.answer} takes too long to run."
        if not res.valid:
            return f"That {self.wording.answer} cannot run yet: {self.error_text(res)}"
        return "Every test string behaves as the task asks." if res.is_correct else self.result_text(res) + "."

    def scoring_messages(self, *, problem: dict, answer: str | None, explanation: str) -> tuple[str, list[dict]]:
        """Ask the model to score a learner's reasoning. It never scores the correctness."""
        w = self.wording
        system = (f"You score a learner's reasoning about a {w.item} against a fixed rubric. "
                  "Use only the rubric descriptors and the reference solution. Reply with JSON only.")
        user = (f"Problem: {problem['prompt']}\nReference solution: {problem['reference']}\n"
                f"Learner's {w.answer}: {answer or '(none)'}\nLearner's explanation: {explanation}\n\n"
                f"{RUBRIC.format(concept_example=w.concept_example)}\n\n"
                'Return exactly: {"reasoning_level": 1-4, "reasoning_score": 0-10, "concept_level": 1-4}')
        return system, [{"role": "user", "content": user}]

    def labelling_messages(self, *, prompt: str, reference: str, answer: str) -> tuple[str, list[dict]]:
        """Study 1, the LLM-only baseline: name the misconception from the same information as a rater."""
        menu = "\n".join(f"{m.code}: {m.description} Example: {m.example} for {m.example_task}."
                         for m in self.misconceptions)
        system = (f"Name the misconception behind a wrong {self.wording.item}. Answer with one code from the list, or "
                  f"'{UNKNOWN}' if none fits or several fit equally well. Answer with the code only.\n\n{menu}")
        return system, [{"role": "user", "content": f"Problem: {prompt}\nReference solution: {reference}\n"
                                                    f"Learner's {self.wording.answer}: {answer}\nDIAGNOSE"}]
