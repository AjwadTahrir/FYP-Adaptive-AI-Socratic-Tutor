"""The regular expressions course: the first implementation of course.base.CourseModule."""
from __future__ import annotations

from app.checker import CheckResult, check_pattern, clean_pattern
from app.course.base import Diagnosis, Misconception
from app.course.regex import content
from app.course.regex.diagnosis import diagnose
from app.course.regex.lessons import LESSONS
from app.course.regex.mutants import coverage


class RegexCourse:
    course = "regex"
    topic = "regular expressions (Python re syntax, tested with re.search)"
    skills = content.SKILLS
    misconceptions = content.MISCONCEPTIONS
    lessons = LESSONS
    general_hints = content.HINTS
    practice, checks = content.PRACTICE, content.CHECKS

    def check(self, answer: str, tests: list[dict]) -> CheckResult:
        return check_pattern(answer, tests)

    def diagnose(self, answer: str, tests: list[dict], **limits) -> Diagnosis:
        return diagnose(answer, tests, **limits)

    def coverage(self, reference: str, tests: list[dict]) -> list[dict]:
        return coverage(reference, tests)

    def misconception(self, code: str) -> Misconception:
        return next(m for m in self.misconceptions if m.code == code)

    def clean(self, answer: str) -> str:
        return clean_pattern(answer)

    def example_results(self, answer: str, examples: list[dict]) -> list[dict]:
        """The visible examples, with what the submitted pattern did on each."""
        return [{**e, "actual": check_pattern(answer, [{"text": e["text"], "match": True}]).is_correct}
                for e in examples]


REGEX = RegexCourse()
