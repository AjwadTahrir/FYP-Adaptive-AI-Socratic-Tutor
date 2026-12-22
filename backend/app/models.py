"""Database tables (report Section 4.4, Table 4.29)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (JSON, BigInteger, Boolean, DateTime, Float, ForeignKey, Integer, String, Text,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def now() -> datetime:
    return datetime.now(timezone.utc)


class Participant(Base):
    __tablename__ = "participants"
    participant_id: Mapped[str] = mapped_column(String(16), primary_key=True)      # pseudonymous code
    seq: Mapped[int] = mapped_column(Integer, index=True, unique=True)              # join order: sets the form order
    condition: Mapped[Optional[str]] = mapped_column(String(16))                    # set after the pre-test
    stratum: Mapped[Optional[str]] = mapped_column(String(8))
    form_order: Mapped[str] = mapped_column(String(3))                               # e.g. "BCA"
    year_of_study: Mapped[Optional[int]] = mapped_column(Integer)
    prior_experience: Mapped[Optional[str]] = mapped_column(String(64))
    learning_preference: Mapped[Optional[str]] = mapped_column(String(64))
    webcam_consent: Mapped[bool] = mapped_column(Boolean, default=False)
    consented_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    session1_completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    lesson_completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class Problem(Base):
    __tablename__ = "problems"
    problem_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(32), unique=True)
    kind: Mapped[str] = mapped_column(String(8))              # tutor | test
    form: Mapped[Optional[str]] = mapped_column(String(1))    # test forms A/B/C
    item_no: Mapped[Optional[int]] = mapped_column(Integer)
    item_type: Mapped[Optional[str]] = mapped_column(String(8))   # write | predict
    topic: Mapped[str] = mapped_column(String(64))
    title: Mapped[Optional[str]] = mapped_column(String(128))
    prompt: Mapped[str] = mapped_column(Text)
    answer_key: Mapped[dict] = mapped_column(JSON)            # {"tests": [...]} or {"pattern":..., "options":[...], "key":[...]}
    reference_solution: Mapped[Optional[str]] = mapped_column(String(256))
    hints: Mapped[list] = mapped_column(JSON, default=list)
    difficulty: Mapped[int] = mapped_column(Integer, default=1)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class PolicyVersion(Base):
    __tablename__ = "policy_versions"
    version_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    weights: Mapped[dict] = mapped_column(JSON)
    lower_threshold: Mapped[float] = mapped_column(Float)
    upper_threshold: Mapped[float] = mapped_column(Float)
    frozen: Mapped[bool] = mapped_column(Boolean, default=False)
    active: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Session(Base):
    __tablename__ = "sessions"
    session_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.participant_id", ondelete="CASCADE"), index=True)
    condition: Mapped[str] = mapped_column(String(16))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    webcam_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    current_problem_id: Mapped[Optional[int]] = mapped_column(ForeignKey("problems.problem_id"))
    problems_solved: Mapped[int] = mapped_column(Integer, default=0)
    policy_level: Mapped[str] = mapped_column(String(16), default="guided")
    policy_pending: Mapped[Optional[str]] = mapped_column(String(16))


class Turn(Base):
    __tablename__ = "turns"
    turn_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.session_id", ondelete="CASCADE"), index=True)
    problem_id: Mapped[Optional[int]] = mapped_column(ForeignKey("problems.problem_id"))
    turn_no: Mapped[int] = mapped_column(Integer)
    role: Mapped[str] = mapped_column(String(8))           # learner | tutor | system
    kind: Mapped[str] = mapped_column(String(12))          # attempt | reply | hint | checkin | skip | message
    message: Mapped[Optional[str]] = mapped_column(Text)
    pattern: Mapped[Optional[str]] = mapped_column(String(256))
    is_correct: Mapped[Optional[bool]] = mapped_column(Boolean)
    correctness_level: Mapped[Optional[int]] = mapped_column(Integer)
    reasoning_level: Mapped[Optional[int]] = mapped_column(Integer)
    response_time_ms: Mapped[Optional[int]] = mapped_column(Integer)
    client_shown_at: Mapped[Optional[int]] = mapped_column(BigInteger)
    client_submitted_at: Mapped[Optional[int]] = mapped_column(BigInteger)
    flagged: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Signal(Base):
    __tablename__ = "signals"
    turn_id: Mapped[int] = mapped_column(ForeignKey("turns.turn_id", ondelete="CASCADE"), primary_key=True)
    errors_norm: Mapped[Optional[float]] = mapped_column(Float)
    hints_norm: Mapped[Optional[float]] = mapped_column(Float)
    rt_norm: Mapped[Optional[float]] = mapped_column(Float)
    quality: Mapped[Optional[int]] = mapped_column(Integer)           # reasoning level 1-4
    quality_source: Mapped[Optional[str]] = mapped_column(String(12)) # llm | heuristic | none (no explanation)
    self_report: Mapped[Optional[str]] = mapped_column(String(8))     # stuck | fine
    webcam_conf: Mapped[Optional[float]] = mapped_column(Float)       # mean over overlapping windows
    struggle_score: Mapped[Optional[float]] = mapped_column(Float)
    support_level: Mapped[Optional[str]] = mapped_column(String(16))
    consecutive_errors: Mapped[int] = mapped_column(Integer, default=0)
    behaviour: Mapped[Optional[str]] = mapped_column(String(24))
    new_problem: Mapped[bool] = mapped_column(Boolean, default=False)


class Decision(Base):
    __tablename__ = "decisions"
    decision_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    turn_id: Mapped[int] = mapped_column(ForeignKey("turns.turn_id", ondelete="CASCADE"), index=True)
    reply_turn_id: Mapped[Optional[int]] = mapped_column(ForeignKey("turns.turn_id", ondelete="CASCADE"))
    policy_version_id: Mapped[Optional[int]] = mapped_column(ForeignKey("policy_versions.version_id"))
    suggested_level: Mapped[Optional[str]] = mapped_column(String(16))
    support_level: Mapped[str] = mapped_column(String(16))
    mode: Mapped[str] = mapped_column(String(8))
    action: Mapped[str] = mapped_column(String(32))
    reason: Mapped[Optional[str]] = mapped_column(String(16))
    llm_model: Mapped[Optional[str]] = mapped_column(String(64))
    temperature: Mapped[Optional[float]] = mapped_column(Float)
    tokens_in: Mapped[Optional[int]] = mapped_column(Integer)
    tokens_out: Mapped[Optional[int]] = mapped_column(Integer)
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer)
    generation_status: Mapped[Optional[str]] = mapped_column(String(16))   # ok | regenerated | fallback
    generation_issues: Mapped[Optional[str]] = mapped_column(Text)
    in_review_sample: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class WebcamWindow(Base):
    __tablename__ = "webcam_windows"
    window_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.session_id", ondelete="CASCADE"), index=True)
    window_start: Mapped[int] = mapped_column(BigInteger)        # client epoch ms
    window_end: Mapped[int] = mapped_column(BigInteger)
    confusion_prob: Mapped[Optional[float]] = mapped_column(Float)
    disengaged_prob: Mapped[Optional[float]] = mapped_column(Float)
    face_ratio: Mapped[Optional[float]] = mapped_column(Float)


class TestAttempt(Base):
    __tablename__ = "test_attempts"
    __test__ = False          # not a pytest test class
    attempt_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.participant_id", ondelete="CASCADE"), index=True)
    test_type: Mapped[str] = mapped_column(String(8))     # pre | post | delayed
    form: Mapped[str] = mapped_column(String(1))
    score: Mapped[float] = mapped_column(Float)
    max_score: Mapped[float] = mapped_column(Float)
    answers: Mapped[dict] = mapped_column(JSON)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (UniqueConstraint("participant_id", "test_type"),)


class SurveyResponse(Base):
    __tablename__ = "survey_responses"
    response_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.participant_id", ondelete="CASCADE"), index=True)
    instrument: Mapped[str] = mapped_column(String(16))   # SUS | UES | TRUST | OPEN
    item_no: Mapped[int] = mapped_column(Integer)
    value: Mapped[str] = mapped_column(Text)


class User(Base):
    __tablename__ = "users"
    user_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(128), unique=True)
    password_hash: Mapped[str] = mapped_column(String(128))
    role: Mapped[str] = mapped_column(String(16))         # researcher | collaborator


class DecisionRating(Base):
    __tablename__ = "decision_ratings"
    rating_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    decision_id: Mapped[int] = mapped_column(ForeignKey("decisions.decision_id", ondelete="CASCADE"), index=True)
    rater_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"))
    rating: Mapped[str] = mapped_column(String(24))       # appropriate | partly_appropriate | not_appropriate
    criteria: Mapped[Optional[dict]] = mapped_column(JSON)   # the three criteria in Section 3.3
    comment: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (UniqueConstraint("decision_id", "rater_id"),)
