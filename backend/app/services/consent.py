"""Backend-issued, single-use consent tokens. Only the SHA-256 of a token is stored."""
import hashlib
import hmac
import secrets
from datetime import timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import ConsentToken, User, as_utc, utcnow
from .retry import run_write


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue(db: Session, user: User, payload_hash: str, ttl_seconds: int):
    raw = "halc_" + secrets.token_urlsafe(32)
    expires = utcnow() + timedelta(seconds=ttl_seconds)

    def attempt():
        # Purge: tokens that expired over an hour ago can never be redeemed or audited usefully.
        db.execute(delete(ConsentToken).where(ConsentToken.expires_at < utcnow() - timedelta(hours=1)))
        db.add(ConsentToken(user_id=user.id, token_hash=_hash(raw), payload_hash=payload_hash, expires_at=expires))
        db.commit()

    run_write(db, attempt)
    return raw, expires


def _deny(code: str, message: str) -> ApiError:
    return ApiError(403, code, message)


def consume(db: Session, user: User, raw: str | None, payload_hash: str) -> None:
    """Mark the token used (not committed: the caller commits with the report).

    Raises consent_required, consent_invalid, consent_expired, consent_used or
    consent_mismatch. A payload mismatch burns the token.
    """
    if not raw:
        raise _deny("consent_required", "A consent_token from POST /v1/consent/preview is required.")
    row = db.scalar(select(ConsentToken).where(ConsentToken.token_hash == _hash(raw)))
    if row is None or row.user_id != user.id:
        raise _deny("consent_invalid", "The consent token is not valid.")
    if row.used_at is not None:
        raise _deny("consent_used", "The consent token was already used.")
    if as_utc(row.expires_at) < utcnow():
        raise _deny("consent_expired", "The consent token has expired. Request a new preview.")
    if not hmac.compare_digest(row.payload_hash, payload_hash):
        db.execute(update(ConsentToken).where(ConsentToken.id == row.id).values(used_at=utcnow()))
        db.commit()
        raise _deny("consent_mismatch", "The payload differs from the one previewed. Request a new preview.")
    claimed = db.execute(
        update(ConsentToken)
        .where(ConsentToken.id == row.id, ConsentToken.used_at.is_(None))
        .values(used_at=utcnow())
    )
    if claimed.rowcount != 1:  # lost a race with a parallel request
        raise _deny("consent_used", "The consent token was already used.")
