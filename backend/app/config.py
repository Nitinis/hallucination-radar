"""Settings read from the environment. No secrets have defaults."""
import os
from dataclasses import dataclass
from urllib.parse import urlsplit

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
    cors_origins: tuple[str, ...] = ()       # browser origins allowed to call the API; empty = CORS off

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            database_url=get_database_url(),
            max_body_bytes=_int("HALRADAR_MAX_BODY_BYTES", 32 * 1024),
            consent_ttl_seconds=_int("HALRADAR_CONSENT_TTL_SECONDS", 600),
            preview_rate_per_min=_int("HALRADAR_PREVIEW_RATE_PER_MIN", 20),
            submit_rate_per_min=_int("HALRADAR_SUBMIT_RATE_PER_MIN", 10),
            enable_docs=os.environ.get("HALRADAR_ENABLE_DOCS", "").lower() in ("1", "true", "yes"),
            cors_origins=parse_cors_origins(os.environ.get("HALRADAR_CORS_ORIGINS", "")),
        )


def parse_cors_origins(raw: str) -> tuple[str, ...]:
    """Comma list of exact origins, e.g. 'http://localhost:5173'. A wildcard is refused (fail closed)."""
    out = tuple(o.strip().rstrip("/") for o in raw.split(",") if o.strip())
    if any("*" in o for o in out):
        raise ValueError("HALRADAR_CORS_ORIGINS must list exact origins, not '*'")
    for o in out:
        try:
            u = urlsplit(o)
            u.port  # raises ValueError on a bad port
        except ValueError:
            raise ValueError(f"HALRADAR_CORS_ORIGINS has an invalid origin: {o!r}") from None
        if (u.scheme not in ("http", "https") or not u.hostname or u.path or u.query or u.fragment
                or u.username or u.password):
            raise ValueError(f"HALRADAR_CORS_ORIGINS entries must look like https://host[:port]: {o!r}")
    return out
