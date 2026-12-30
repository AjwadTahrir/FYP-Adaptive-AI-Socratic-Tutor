"""Which course a skill belongs to. Add a second course here."""
from __future__ import annotations

from app.course.regex import REGEX

COURSES = {REGEX.course: REGEX}
DEFAULT = REGEX
