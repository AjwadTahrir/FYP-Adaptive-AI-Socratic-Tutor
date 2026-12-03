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
    learning_preference: str = Field(min_length=1, max_length=64)
    webcam_consent: bool = False


class TestIn(BaseModel):
    # item_no -> pattern (write items) or list of selected strings (predict items)
    answers: dict[int, Union[str, list[str], None]]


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
