"""Request bodies (pydantic v2, ships with FastAPI)."""
from __future__ import annotations

from typing import Literal, Optional, Union

from pydantic import BaseModel, Field


class CodeIn(BaseModel):
    study_code: str = Field(max_length=64)


class JoinIn(BaseModel):
    study_code: str = Field(max_length=64)
    consent: bool
    year_of_study: int = Field(ge=1, le=8)
    prior_experience: str = Field(min_length=1, max_length=64)
    learning_preference: str = Field(default="not asked", min_length=1, max_length=64)   # FR1-6; not sent to the Klass prompts
    webcam_consent: bool = False


class TestIn(BaseModel):
    # item_no -> pattern (write items) or list of selected strings (predict items)
    answers: dict[int, Union[str, list[str], None]]


class SkillIn(BaseModel):
    skill: Optional[str] = Field(default=None, max_length=16)


class CheckIn(BaseModel):
    pattern: str = Field(max_length=256)
    client_shown_at: Optional[int] = Field(default=None, ge=0)
    client_submitted_at: Optional[int] = Field(default=None, ge=0)


class TurnBody(BaseModel):
    kind: Literal["attempt", "reply", "hint", "checkin", "skip"]
    pattern: Optional[str] = Field(default=None, max_length=256)
    explanation: Optional[str] = Field(default=None, max_length=2000)
    message: Optional[str] = Field(default=None, max_length=2000)
    checkin: Optional[Literal["stuck", "fine"]] = None
    client_shown_at: Optional[int] = Field(default=None, ge=0)
    client_submitted_at: Optional[int] = Field(default=None, ge=0)


class WebcamIn(BaseModel):
    """One 10-second window. Probabilities only: no frames or features leave the browser."""
    window_start: int = Field(ge=0)
    window_end: int = Field(ge=0)
    confusion_prob: Optional[float] = Field(default=None, ge=0, le=1)
    disengaged_prob: Optional[float] = Field(default=None, ge=0, le=1)
    face_ratio: Optional[float] = Field(default=None, ge=0, le=1)


class SurveyItemIn(BaseModel):
    instrument: Literal["SUS", "UES", "TRUST", "OPEN"]
    item_no: int
    value: str = Field(max_length=2000)


class SurveyIn(BaseModel):
    responses: list[SurveyItemIn]


# ---------------------------------------------------------------- admin

class LoginIn(BaseModel):
    email: str = Field(max_length=128)
    password: str = Field(max_length=256)


class TestString(BaseModel):
    text: str = Field(max_length=500)
    match: bool


class ProblemIn(BaseModel):
    key: str = Field(min_length=1, max_length=32)
    kind: Literal["tutor", "practice", "check", "test"] = "tutor"
    skill: Optional[str] = Field(default=None, max_length=16)
    expected: list[str] = []                                         # misconception codes (practice and check)
    examples: list[str] = Field(default=[], max_length=6)            # test strings shown to the learner
    check_for_id: Optional[int] = None                               # the practice problem that a check follows
    form: Optional[Literal["A", "B", "C"]] = None
    item_no: Optional[int] = Field(default=None, ge=1)
    item_type: Optional[Literal["write", "predict"]] = None
    topic: str = Field(min_length=1, max_length=64)
    title: Optional[str] = Field(default=None, max_length=128)
    prompt: str = Field(min_length=1, max_length=2000)
    reference_solution: str = Field(min_length=1, max_length=256)   # the pattern for predict items
    tests: list[TestString] = []                                     # tutor and write items
    options: list[str] = []                                          # predict items
    hints: list[str] = []
    difficulty: int = Field(default=1, ge=1, le=5)
    sort_order: int = 0
    active: bool = True


class PolicyIn(BaseModel):
    weights: dict[str, float]
    lower: float
    upper: float
    notes: Optional[str] = Field(default=None, max_length=2000)


class ReplayIn(BaseModel):
    drop_webcam: bool = False
    conditions: list[Literal["adaptive", "socratic", "direct"]] = ["adaptive"]


class SampleIn(BaseModel):
    n: Optional[int] = Field(default=None, ge=1, le=10000)
    seed: Optional[int] = None


class RatingIn(BaseModel):
    rating: Literal["appropriate", "partly_appropriate", "not_appropriate"]
    criteria: dict[str, Literal["yes", "partly", "no"]]
    comment: Optional[str] = Field(default=None, max_length=4000)


# ---------------------------------------------------------------- Klass staff

class CoverageIn(BaseModel):
    skill: Optional[str] = Field(default=None, max_length=16)       # decides the course; empty = the study's course
    reference_solution: str = Field(min_length=1, max_length=256)
    tests: list[TestString] = Field(max_length=60)


class KlassPolicyIn(BaseModel):
    lower: float = Field(ge=0, le=1)
    upper: float = Field(ge=0, le=1)
    uses_diagnosis: bool = True
    bkt: dict[Literal["initial", "slip", "guess", "guess_helped", "learn", "ready"], float] = {}
    notes: Optional[str] = Field(default=None, max_length=2000)


class KlassReplayIn(BaseModel):
    use_diagnosis: bool = True


class CollectIn(BaseModel):
    n: int = Field(default=50, ge=1, le=500)
    seed: Optional[int] = None


class LabelIn(BaseModel):
    label: str = Field(max_length=32)


class AgreedIn(LabelIn):
    pass


class ReplyRatingIn(BaseModel):
    rating: Literal["appropriate", "partly_appropriate", "not_appropriate"]
    comment: Optional[str] = Field(default=None, max_length=2000)
