"""Database tables (report Section 4.4, Table 4.29)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (JSON, BigInteger, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text,
                        UniqueConstraint)
from sqlalchemy import false as sa_false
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
    # --- Klass (migration 0002). Columns added to existing tables have no foreign key: SQLite would have to
    # rebuild the whole table for one, and these tables hold research records.
    design: Mapped[str] = mapped_column(String(16), default="klass", server_default="three_condition")
    mode: Mapped[str] = mapped_column(String(8), default="study", server_default="study")   # study | open
    allocation_block: Mapped[Optional[int]] = mapped_column(Integer)
    skill_allocation: Mapped[Optional[str]] = mapped_column(String(4))   # skills practised with diagnosis, e.g. "AC"
    __table_args__ = (Index("uq_allocation", "allocation_block", "skill_allocation", unique=True),)


class Problem(Base):
    __tablename__ = "problems"
    problem_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(32), unique=True)
    kind: Mapped[str] = mapped_column(String(8))              # tutor (three-condition design) | practice | check | test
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
    skill_id: Mapped[Optional[str]] = mapped_column(String(16))              # Klass problems and test items
    check_for_id: Mapped[Optional[int]] = mapped_column(Integer)              # check question of this practice problem
    examples: Mapped[Optional[list]] = mapped_column(JSON)                    # the strings shown to the learner
    expected: Mapped[Optional[list]] = mapped_column(JSON)                    # expected misconception codes
    revision: Mapped[int] = mapped_column(Integer, default=1, server_default="1")


class PolicyVersion(Base):
    __tablename__ = "policy_versions"
    version_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    design: Mapped[str] = mapped_column(String(16), default="three_condition", server_default="three_condition")
    uses_diagnosis: Mapped[bool] = mapped_column(Boolean, default=False, server_default=sa_false())
    bkt: Mapped[Optional[dict]] = mapped_column(JSON)                         # learner model parameters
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
    skill_id: Mapped[Optional[str]] = mapped_column(String(16))              # one session per skill (null: old design)
    policy_version_id: Mapped[Optional[int]] = mapped_column(Integer)         # fixed when the session starts
    phase: Mapped[str] = mapped_column(String(8), default="practice", server_default="practice")   # practice | check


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
    help_used: Mapped[Optional[bool]] = mapped_column(Boolean)                # help was shown on this problem before
    problem_revision: Mapped[Optional[int]] = mapped_column(Integer)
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
    target: Mapped[Optional[str]] = mapped_column(String(32))                 # misconception the help was about
    target_status: Mapped[Optional[str]] = mapped_column(String(12))
    basis: Mapped[Optional[str]] = mapped_column(String(128))                 # why this action, in one phrase
    annotation: Mapped[Optional[dict]] = mapped_column(JSON)                  # mark shown on the learner's pattern
    drafts: Mapped[Optional[list]] = mapped_column(JSON)                      # every LLM draft and why it was refused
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
    role: Mapped[str] = mapped_column(String(16))         # researcher | collaborator | lecturer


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


# ---------------------------------------------------------------- Klass: course, learner model, diagnosis

class Skill(Base):
    __tablename__ = "skills"
    skill_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    course: Mapped[str] = mapped_column(String(16))
    letter: Mapped[str] = mapped_column(String(1))            # A-D in the allocation schedule
    name: Mapped[str] = mapped_column(String(64))
    summary: Mapped[str] = mapped_column(String(128))
    lesson: Mapped[dict] = mapped_column(JSON)
    sort_order: Mapped[int] = mapped_column(Integer)


class MisconceptionRow(Base):
    __tablename__ = "misconceptions"
    misconception_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.skill_id"))
    name: Mapped[str] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(Text)
    example: Mapped[str] = mapped_column(String(128))
    example_task: Mapped[str] = mapped_column(String(128))
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class LessonProgress(Base):
    __tablename__ = "lesson_progress"
    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.participant_id", ondelete="CASCADE"), primary_key=True)
    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.skill_id"), primary_key=True)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class DiagnosisRow(Base):
    """One search per wrong submission, stored in both versions of the tutor."""
    __tablename__ = "diagnoses"
    diagnosis_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    turn_id: Mapped[int] = mapped_column(ForeignKey("turns.turn_id", ondelete="CASCADE"), unique=True)
    misconception_id: Mapped[Optional[str]] = mapped_column(ForeignKey("misconceptions.misconception_id"))
    is_unknown: Mapped[bool] = mapped_column(Boolean)
    repair: Mapped[Optional[str]] = mapped_column(String(256))
    focus: Mapped[Optional[list]] = mapped_column(JSON)       # [start, end) of the submitted pattern
    level: Mapped[int] = mapped_column(Integer, default=0)
    edits_tried: Mapped[int] = mapped_column(Integer)
    reason: Mapped[Optional[str]] = mapped_column(String(24))
    working: Mapped[Optional[list]] = mapped_column(JSON)     # every repair that worked: [label, pattern]
    time_ms: Mapped[int] = mapped_column(Integer)
    engine_version: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class SkillState(Base):
    """Current estimate. A cache: learner_model.rebuild derives it again from the stored turns."""
    __tablename__ = "skill_state"
    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.participant_id", ondelete="CASCADE"), primary_key=True)
    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.skill_id"), primary_key=True)
    p_known: Mapped[float] = mapped_column(Float)
    answers_seen: Mapped[int] = mapped_column(Integer, default=0)
    updated_turn_id: Mapped[Optional[int]] = mapped_column(Integer)


class MisconceptionState(Base):
    __tablename__ = "misconception_state"
    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.participant_id", ondelete="CASCADE"), primary_key=True)
    misconception_id: Mapped[str] = mapped_column(ForeignKey("misconceptions.misconception_id"), primary_key=True)
    status: Mapped[str] = mapped_column(String(12))
    times_seen: Mapped[int] = mapped_column(Integer, default=0)
    last_help: Mapped[Optional[str]] = mapped_column(String(32))
    recurrences: Mapped[int] = mapped_column(Integer, default=0)
    updated_turn_id: Mapped[Optional[int]] = mapped_column(Integer)


class LearnerEvent(Base):
    """What one turn changed in the learner model, for the decision inspector and the export."""
    __tablename__ = "learner_events"
    event_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    turn_id: Mapped[int] = mapped_column(ForeignKey("turns.turn_id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(12))             # answer | check | seen | helped | resolved
    skill_id: Mapped[Optional[str]] = mapped_column(String(16))
    p_before: Mapped[Optional[float]] = mapped_column(Float)
    p_after: Mapped[Optional[float]] = mapped_column(Float)
    misconception_id: Mapped[Optional[str]] = mapped_column(String(32))
    status_before: Mapped[Optional[str]] = mapped_column(String(12))
    status_after: Mapped[Optional[str]] = mapped_column(String(12))


class ProblemRevision(Base):
    """The earlier content of a problem that learners had already answered (FR13-5)."""
    __tablename__ = "problem_revisions"
    revision_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.problem_id"), index=True)
    revision: Mapped[int] = mapped_column(Integer)
    content: Mapped[dict] = mapped_column(JSON)
    changed_by: Mapped[Optional[int]] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


# ---------------------------------------------------------------- Klass: Study 1 and Study 2

class DiagnosisItem(Base):
    """Study 1: one distinct wrong answer to label (same learner, problem and pattern count once)."""
    __tablename__ = "diagnosis_items"
    item_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    turn_id: Mapped[int] = mapped_column(ForeignKey("turns.turn_id", ondelete="CASCADE"), unique=True)
    agreed: Mapped[Optional[str]] = mapped_column(String(32))         # code or "unknown", after discussion
    llm_label: Mapped[Optional[str]] = mapped_column(String(32))      # LLM-only baseline
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class DiagnosisLabel(Base):
    __tablename__ = "diagnosis_labels"
    label_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("diagnosis_items.item_id", ondelete="CASCADE"))
    rater_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"))
    label: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (UniqueConstraint("item_id", "rater_id"),)


class PolicyReply(Base):
    """Study 2: what one version of the tutor would do at one recorded turn."""
    __tablename__ = "policy_replies"
    reply_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    turn_id: Mapped[int] = mapped_column(ForeignKey("turns.turn_id", ondelete="CASCADE"), index=True)
    condition: Mapped[str] = mapped_column(String(16))
    policy_version_id: Mapped[Optional[int]] = mapped_column(Integer)
    level: Mapped[str] = mapped_column(String(16))
    action: Mapped[str] = mapped_column(String(32))
    target: Mapped[Optional[str]] = mapped_column(String(32))
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (UniqueConstraint("turn_id", "condition"),)


class PolicyReplyRating(Base):
    __tablename__ = "policy_reply_ratings"
    rating_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reply_id: Mapped[int] = mapped_column(ForeignKey("policy_replies.reply_id", ondelete="CASCADE"))
    rater_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"))
    rating: Mapped[str] = mapped_column(String(24))
    comment: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (UniqueConstraint("reply_id", "rater_id"),)
