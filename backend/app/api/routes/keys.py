from datetime import datetime
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ...api.deps import get_db
from ...auth import get_current_user
from ...models import ApiKey, User, as_utc
from ...services import keys

router = APIRouter(prefix="/v1/keys", tags=["keys"])


class KeyOut(BaseModel):
    """No key and no hash, only an id to revoke by."""
    id: str
    label: Optional[str]
    created_at: datetime
    last_used_at: Optional[datetime]
    revoked_at: Optional[datetime]


def _out(k: ApiKey) -> KeyOut:
    return KeyOut(id=k.id, label=k.label, created_at=as_utc(k.created_at),
                  last_used_at=as_utc(k.last_used_at) if k.last_used_at else None,
                  revoked_at=as_utc(k.revoked_at) if k.revoked_at else None)


@router.get("", response_model=list[KeyOut])
def list_my_keys(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [_out(k) for k in keys.list_keys(db, user)]


@router.delete("/{key_id}", response_model=KeyOut)
def revoke_my_key(key_id: Annotated[str, Path(max_length=64, pattern=r"^[A-Za-z0-9_-]+$")], user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Revoke one of your own keys (including the one used for this call)."""
    return _out(keys.revoke(db, user, key_id))
