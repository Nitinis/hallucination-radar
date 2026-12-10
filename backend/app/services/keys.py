"""API key listing and revocation. Responses never hold the key or its hash."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import ApiKey, User, utcnow
from .retry import run_write


def list_keys(db: Session, user: User) -> list[ApiKey]:
    return list(db.scalars(select(ApiKey).where(ApiKey.user_id == user.id)
                           .order_by(ApiKey.created_at, ApiKey.id)))


def revoke(db: Session, user: User, key_id: str) -> ApiKey:
    """Revoke one of the caller's own keys. Takes effect on the next request (auth reads the DB each time).

    Another user's key id gets the same 404 as an unknown id. Revoking twice is harmless.
    """
    def attempt():
        row = db.get(ApiKey, key_id)
        if row is None or row.user_id != user.id:
            raise ApiError(404, "not_found", "Not found.")
        if row.revoked_at is None:
            row.revoked_at = utcnow()
            db.commit()
        return row

    return run_write(db, attempt)
