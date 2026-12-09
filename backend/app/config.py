"""Database settings only. Other settings are added by their owners."""
import os

DEFAULT_DATABASE_URL = "sqlite:///./halradar-dev.db"


def get_database_url() -> str:
    """Read DATABASE_URL at call time. Empty value falls back to local SQLite."""
    return os.environ.get("DATABASE_URL") or DEFAULT_DATABASE_URL
