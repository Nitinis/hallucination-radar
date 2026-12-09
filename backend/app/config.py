"""Settings read from the environment. No secrets have defaults."""
import os
from dataclasses import dataclass

DEFAULT_DATABASE_URL = "sqlite:///./halradar-dev.db"


def get_database_url() -> str:
    """Read DATABASE_URL at call time. Empty value falls back to local SQLite."""
    return os.environ.get("DATABASE_URL") or DEFAULT_DATABASE_URL


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, "") or default)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    database_url: str = DEFAULT_DATABASE_URL
    max_body_bytes: int = 32 * 1024          # request body cap
    consent_ttl_seconds: int = 600           # consent token lifetime (~10 min)
    preview_rate_per_min: int = 20           # per user, per process
    submit_rate_per_min: int = 10            # per user, per process
    enable_docs: bool = False                # /docs and /openapi.json, off by default

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            database_url=get_database_url(),
            max_body_bytes=_int("HALRADAR_MAX_BODY_BYTES", 32 * 1024),
            consent_ttl_seconds=_int("HALRADAR_CONSENT_TTL_SECONDS", 600),
            preview_rate_per_min=_int("HALRADAR_PREVIEW_RATE_PER_MIN", 20),
            submit_rate_per_min=_int("HALRADAR_SUBMIT_RATE_PER_MIN", 10),
            enable_docs=os.environ.get("HALRADAR_ENABLE_DOCS", "").lower() in ("1", "true", "yes"),
        )
