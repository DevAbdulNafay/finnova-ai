"""Environment-driven settings (docs/SPEC.md section 10).

Plain os.getenv: the stack does not include a settings library, and the values
are few and simple. Model names stay here so a provider change needs no code edit.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_DATABASE_URL = "sqlite:///./dev.db"

_ENV_PATH = Path(__file__).resolve().parents[1] / ".env"


def load_dotenv(path: Path = _ENV_PATH) -> None:
    """Populate os.environ from a .env file for local dev.

    Only sets names that are not already in the environment, so real environment
    variables (CI, the host) always win. A missing file is a no-op, so tests and
    CI are unaffected. Deliberately dependency-free: KEY=VALUE lines, '#' comments,
    optional surrounding quotes. Values are never logged.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def normalize_database_url(url: str) -> str:
    """Make a bare Postgres URL use the installed psycopg 3 driver.

    Hosts hand out ``postgres://`` or ``postgresql://``; SQLAlchemy needs the
    driver named explicitly for psycopg 3. SQLite and already-qualified URLs are
    returned unchanged (docs/DECISIONS.md D14).
    """
    for prefix in ("postgresql+", "postgres+"):
        if url.startswith(prefix):
            return url
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    return url


def parse_origins(raw: str) -> tuple[str, ...]:
    """Split WEB_ORIGIN into one or more allowed CORS origins.

    Accepts a single origin or a comma-separated list so the production web
    host, preview deployments, and local development can all be allowed at once.
    Trailing slashes are trimmed because browsers send the bare origin.
    """
    origins = tuple(part.strip().rstrip("/") for part in raw.split(",") if part.strip())
    return origins or ("http://localhost:3000",)


@dataclass(frozen=True)
class Settings:
    database_url: str
    web_origin: str
    web_origins: tuple[str, ...]
    llm_provider: str
    narration_model: str
    groq_model: str
    groq_base_url: str
    adaption_model: str
    adaption_chat_model: str
    adaption_base_url: str
    adaption_agentic_memory: bool
    chat_model: str
    number_mode: str
    fixture_mode: bool
    replay_enabled: bool
    max_retries: int
    llm_timeout_s: float
    retention_days: int
    generate_limit_per_hour: int


def load_settings() -> Settings:
    origins = parse_origins(os.getenv("WEB_ORIGIN", "http://localhost:3000"))
    adaption_model = os.getenv("ADAPTION_MODEL", "gemma-4-31b-it").strip() or "gemma-4-31b-it"
    adaption_chat_model = os.getenv("ADAPTION_CHAT_MODEL", "").strip() or adaption_model
    return Settings(
        database_url=normalize_database_url(os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)),
        web_origin=origins[0],
        web_origins=origins,
        llm_provider=os.getenv("LLM_PROVIDER", "anthropic").strip().lower() or "anthropic",
        narration_model=os.getenv("NARRATION_MODEL", "claude-sonnet-5-5"),
        groq_model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
        groq_base_url=os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
        adaption_model=adaption_model,
        adaption_chat_model=adaption_chat_model,
        adaption_base_url=os.getenv("ADAPTION_BASE_URL", "https://api.prod.adaptionlabs.ai/api/v1"),
        adaption_agentic_memory=os.getenv("ADAPTION_AGENTIC_MEMORY", "1").strip() != "0",
        chat_model=os.getenv("CHAT_MODEL", "claude-haiku-5-5"),
        number_mode=os.getenv("NUMBER_MODE", "literal"),
        fixture_mode=os.getenv("FIXTURE_MODE", "0") == "1",
        replay_enabled=os.getenv("REPLAY_ENABLED", "1") == "1",
        max_retries=int(os.getenv("MAX_RETRIES", "2")),
        llm_timeout_s=float(os.getenv("LLM_TIMEOUT_S", "40")),
        retention_days=int(os.getenv("RETENTION_DAYS", "7")),
        generate_limit_per_hour=int(os.getenv("GENERATE_LIMIT_PER_HOUR", "5")),
    )


load_dotenv()
settings = load_settings()
