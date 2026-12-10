"""API-key authentication. Header:  Authorization: Bearer <key>

Only the SHA-256 of a key is stored. Every failure returns the same 401 so a caller
cannot tell a wrong key from a revoked key or a disabled user. The moderator flag is
read from the users table only.
"""
from datetime import timedelta

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from .api.deps import get_db
from .errors import ApiError
from .models import ApiKey, User, as_utc, hash_api_key, utcnow, verify_api_key

_LAST_USED_EVERY = timedelta(minutes=1)


def _unauthorized() -> ApiError:
    return ApiError(401, "unauthorized", "Missing or invalid API key.", headers={"WWW-Authenticate": "Bearer"})


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    header = request.headers.get("authorization", "")
    scheme, _, key = header.partition(" ")
    key = key.strip()
    if scheme.lower() != "bearer" or not key or len(key) > 256:
        raise _unauthorized()
    key_hash = hash_api_key(key)
    row = db.scalar(select(ApiKey).where(ApiKey.key_hash == key_hash))
    if row is None or not verify_api_key(key, row.key_hash) or row.revoked_at is not None:
        raise _unauthorized()
    user = db.get(User, row.user_id)
    if user is None or user.disabled_at is not None:
        raise _unauthorized()
    now = utcnow()
    if row.last_used_at is None or now - as_utc(row.last_used_at) > _LAST_USED_EVERY:
        # Best effort: a write conflict here (hot key, serialization failure) must not fail the request.
        try:
            row.last_used_at = now
            db.commit()
        except DBAPIError:
            db.rollback()
    return user


def require_moderator(user: User = Depends(get_current_user)) -> User:
    if not user.is_moderator:
        raise ApiError(403, "forbidden", "Moderator access is required.")
    return user
