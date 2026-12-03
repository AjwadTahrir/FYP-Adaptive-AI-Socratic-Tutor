"""Settings from environment variables (see .env.example)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field

try:  # optional: load backend/.env during local development
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # pragma: no cover
    pass


def _f(name: str, default: str | None) -> float | None:
    v = os.getenv(name, default)
    return None if v in (None, "", "none") else float(v)


@dataclass
class Settings:
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./tutor.db")
    study_code: str = os.getenv("STUDY_CODE", "REGEX2027")
    jwt_secret: str = os.getenv("JWT_SECRET", "change-me")
    cors_origins: list = field(default_factory=lambda: [o.strip() for o in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()])

    llm_provider: str = os.getenv("LLM_PROVIDER", "mock")          # mock | anthropic | openai | gemini
    llm_model: str = os.getenv("LLM_MODEL", "mock")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_base_url: str = os.getenv("LLM_BASE_URL", "")
    llm_temperature: float | None = _f("LLM_TEMPERATURE", "0.2")
    llm_max_tokens: int = int(os.getenv("LLM_MAX_TOKENS", "300"))
    llm_timeout_s: float = float(os.getenv("LLM_TIMEOUT_S", "20"))
    score_reasoning_with_llm: bool = os.getenv("SCORE_REASONING_WITH_LLM", "1") == "1"

    session_minutes: int = int(os.getenv("SESSION_MINUTES", "25"))
    checkin_every: int = int(os.getenv("CHECKIN_EVERY", "3"))
    delayed_days: int = int(os.getenv("DELAYED_DAYS", "7"))
    pretest_cut: float = float(os.getenv("PRETEST_CUT", "4"))       # stratum split on the 8-point pre-test
    review_sample_size: int = int(os.getenv("REVIEW_SAMPLE_SIZE", "100"))


settings = Settings()
