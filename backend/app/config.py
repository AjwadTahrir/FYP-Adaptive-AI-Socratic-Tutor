"""Settings from environment variables (see .env.example)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field

if os.getenv("TUTOR_NO_DOTENV") != "1":   # tests set this to ignore a developer's .env
    try:  # optional: load backend/.env during local development
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:  # pragma: no cover
        pass


def _f(name: str, default: str | None) -> float | None:
    v = os.getenv(name, default)
    return None if v in (None, "", "none") else float(v)


def _s(name: str, default: str = "") -> str | None:
    v = os.getenv(name, default).strip()
    return v or None


_PROVIDER = os.getenv("LLM_PROVIDER", "mock")
# Current Claude models reject sampling parameters (400), so Anthropic defaults to no temperature.
_DEFAULT_TEMPERATURE = "none" if _PROVIDER == "anthropic" else "0.2"


@dataclass
class Settings:
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./tutor.db")
    study_code: str = os.getenv("STUDY_CODE", "REGEX2027")
    jwt_secret: str = os.getenv("JWT_SECRET", "change-me")
    cors_origins: list = field(default_factory=lambda: [o.strip() for o in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()])

    llm_provider: str = _PROVIDER                                    # mock | anthropic | openai | gemini
    llm_model: str = os.getenv("LLM_MODEL", "mock")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_base_url: str = os.getenv("LLM_BASE_URL", "")
    llm_temperature: float | None = _f("LLM_TEMPERATURE", _DEFAULT_TEMPERATURE)
    llm_effort: str | None = _s("LLM_EFFORT", "low" if _PROVIDER == "anthropic" else "")   # anthropic only
    llm_max_tokens: int = int(os.getenv("LLM_MAX_TOKENS", "1024"))
    llm_timeout_s: float = float(os.getenv("LLM_TIMEOUT_S", "30"))
    score_reasoning_with_llm: bool = os.getenv("SCORE_REASONING_WITH_LLM", "1") == "1"

    # klass: two tutor versions compared within each learner (revised FYP1 report).
    # three_condition: the earlier between-learner design, kept so that its records stay usable.
    study_design: str = os.getenv("STUDY_DESIGN", "klass")
    class_code: str | None = _s("CLASS_CODE")                       # joins outside the study (no tests, diagnosis on)
    skill_minutes: int = int(os.getenv("SKILL_MINUTES", "10"))      # practice time for one skill in the study
    session_minutes: int = int(os.getenv("SESSION_MINUTES", "25"))
    checkin_every: int = int(os.getenv("CHECKIN_EVERY", "3"))
    delayed_days: int = int(os.getenv("DELAYED_DAYS", "7"))
    pretest_cut: float = float(os.getenv("PRETEST_CUT", "4"))       # stratum split on the 8-point pre-test
    review_sample_size: int = int(os.getenv("REVIEW_SAMPLE_SIZE", "100"))

    researcher_email: str | None = _s("RESEARCHER_EMAIL")
    researcher_password: str | None = _s("RESEARCHER_PASSWORD")
    collaborator_email: str | None = _s("COLLABORATOR_EMAIL")
    collaborator_password: str | None = _s("COLLABORATOR_PASSWORD")
    lecturer_email: str | None = _s("LECTURER_EMAIL")
    lecturer_password: str | None = _s("LECTURER_PASSWORD")
    seed_on_startup: bool = os.getenv("SEED_ON_STARTUP", "1") == "1"


settings = Settings()


def check_production_settings(s: Settings = settings) -> tuple[list[str], list[str]]:
    """(errors, warnings) for a deployment on a real database. SQLite (local dev) is not checked."""
    if s.database_url.startswith("sqlite"):
        return [], []
    errors, warnings = [], []
    if len(s.jwt_secret) < 32:
        errors.append("JWT_SECRET must be a random string of at least 32 characters")
    if s.llm_provider == "mock":
        warnings.append("LLM_PROVIDER is 'mock': tutor replies are canned test text")
    elif not s.llm_api_key:
        warnings.append("LLM_API_KEY is empty: every reply will use the fallback text")
    return errors, warnings
