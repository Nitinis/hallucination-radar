"""Retry a whole write transaction when the database asks for it.

PostgreSQL/YugabyteDB report write conflicts and deadlocks as SQLSTATE 40001 (serialization
failure) or 40P01 (deadlock). The caller must retry the full transaction. Without this they
surface as 500s. A unique-key race (IntegrityError) is retried once, because the second pass
finds the winner's row.

UNVERIFIED on YugabyteDB: which error code a given race produces there depends on the
isolation level. Both paths are handled; neither has run against a server.
"""
import random
import time

from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from ..errors import ApiError

RETRYABLE_SQLSTATES = frozenset({"40001", "40P01"})
MAX_ATTEMPTS = 3


def sqlstate(exc: BaseException) -> str | None:
    orig = getattr(exc, "orig", exc)
    return getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)


def is_retryable(exc: BaseException) -> bool:
    return isinstance(exc, DBAPIError) and sqlstate(exc) in RETRYABLE_SQLSTATES


def busy() -> ApiError:
    return ApiError(503, "busy", "The database is busy. Try again.", headers={"Retry-After": "1"})


def run_write(db: Session, fn, *, retry_integrity: bool = False, sleep=time.sleep):
    """Call fn() (it must commit) and retry the whole thing on 40001/40P01.

    Rolls the session back before each retry, so fn must re-read what it needs.
    After MAX_ATTEMPTS it raises a 503 `busy` error, never a 500.
    """
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return fn()
        except IntegrityError:
            db.rollback()
            if not retry_integrity or attempt >= 2:
                raise
        except DBAPIError as exc:
            db.rollback()
            if not is_retryable(exc):
                raise
            if attempt >= MAX_ATTEMPTS:
                raise busy() from None
            sleep(random.uniform(0.01, 0.05) * attempt)
    raise busy()
