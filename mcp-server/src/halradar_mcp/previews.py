"""In-memory store of previews. The consent token never leaves this process."""
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable

MAX_PREVIEWS = 20
DEFAULT_TTL = timedelta(minutes=10)


@dataclass
class Preview:
    token: str = field(repr=False)
    payload: dict
    payload_hash: str
    visibility: str
    expires_at: datetime


def _now() -> datetime:
    return datetime.now(timezone.utc)


def parse_expiry(value: str | None, now: datetime) -> datetime:
    try:
        dt = datetime.fromisoformat(value) if value else None
    except ValueError:
        dt = None
    if dt is None:
        return now + DEFAULT_TTL
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


class PreviewStore:
    def __init__(self, clock: Callable[[], datetime] = _now):
        self._clock = clock
        self._items: dict[str, Preview] = {}

    def _purge(self) -> None:
        now = self._clock()
        for k in [k for k, p in self._items.items() if p.expires_at <= now]:
            del self._items[k]

    def add(self, token: str, payload: dict, payload_hash: str, expires_at: str | None) -> str:
        self._purge()
        while len(self._items) >= MAX_PREVIEWS:  # drop the oldest
            del self._items[next(iter(self._items))]
        pid = "prev_" + secrets.token_urlsafe(16)
        self._items[pid] = Preview(token, payload, payload_hash, payload.get("visibility", "private"),
                                   parse_expiry(expires_at, self._clock()))
        return pid

    def get(self, pid: str) -> Preview | None:
        self._purge()
        return self._items.get(pid)

    def discard(self, pid: str) -> None:
        self._items.pop(pid, None)
