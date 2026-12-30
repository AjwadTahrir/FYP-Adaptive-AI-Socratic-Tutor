"""The regular expressions course: the first implementation of course.base.CourseModule."""
from __future__ import annotations

from app.checker import check_pattern, clean_pattern, matches_of
from app.course.base import CheckResult, CourseModule, Diagnosis, Wording
from app.course.regex import content
from app.course.regex.diagnosis import diagnose
from app.course.regex.lessons import LESSONS
from app.course.regex.mutants import coverage
from app.course.regex.replies import leaks_answer


class RegexCourse(CourseModule):
    course = "regex"
    title = "Regular expressions"
    summary = "Describe the text you are looking for, and find it."
    wording = Wording(
        subject="regular expressions", answer="pattern", an_answer="a pattern", item="regular expression",
        items="regular expressions", concept_example="the right quantifier",
        fallback_ask="Let's look at it one step at a time. Pick one example string and follow your pattern through it from "
                     "left to right. At which character do they stop agreeing?",
        fallback_explain="Try building the pattern in small pieces. Write the part that matches the first few characters, "
                         "check it against one example, and then add the next part. Which part would you write first?")
    skills = content.SKILLS
    misconceptions = content.MISCONCEPTIONS
    lessons = LESSONS
    general_hints = content.HINTS
    practice, checks = content.PRACTICE, content.CHECKS

    def check(self, answer: str, tests: list[dict]) -> CheckResult:
        return check_pattern(answer, tests)

    def diagnose(self, answer: str, tests: list[dict], **limits) -> Diagnosis:
        return diagnose(answer, tests, **limits)

    def clean(self, answer: str) -> str:
        return clean_pattern(answer)

    def reveals_answer(self, text: str, problem: dict, allowed: tuple = ()) -> bool:
        return leaks_answer(text, problem, allowed)

    def coverage(self, reference: str, tests: list[dict]) -> list[dict]:
        return coverage(reference, tests)

    def matches(self, answer: str, options: list[str]) -> list[str]:
        return matches_of(answer, options)

    def error_text(self, res: CheckResult) -> str:
        return (res.error or "").replace("not a valid pattern: ", "")


REGEX = RegexCourse()
