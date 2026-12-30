"""Which course a skill belongs to. Add a second course to COURSES and nothing else here."""
from __future__ import annotations

from typing import Optional

from app.course.base import CourseModule
from app.course.regex import REGEX

COURSES: dict[str, CourseModule] = {REGEX.course: REGEX}
STUDY_COURSE = REGEX.course        # the study and its test forms are about this course only


def get(code: str) -> CourseModule:
    return COURSES[code]


def for_skill(skill_id: Optional[str]) -> CourseModule:
    """Records of the earlier design and unsorted test items have no skill. They belong to the study's course."""
    if skill_id is None:
        return COURSES[STUDY_COURSE]
    for course in COURSES.values():
        if any(s.code == skill_id for s in course.skills):
            return course
    raise LookupError(f"no course has the skill {skill_id}")
