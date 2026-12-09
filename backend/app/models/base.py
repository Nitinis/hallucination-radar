"""Shared declarative base and portable column helpers (SQLite + YugabyteDB YSQL)."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, String
from sqlalchemy.orm import DeclarativeBase, mapped_column

NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    pass


Base.metadata.naming_convention = NAMING


def new_id() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def id_col():
    return mapped_column(String(36), primary_key=True, default=new_id)


def ts_col(**kw):
    return mapped_column(DateTime(timezone=True), **kw)


def in_list(column: str, values) -> str:
    """CHECK text: column IN ('a','b'). Values are fixed constants, never user input."""
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def as_utc(dt: datetime) -> datetime:
    """SQLite returns naive datetimes; treat them as UTC."""
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
