"""Engine and session factory. Works with SQLite and PostgreSQL/YugabyteDB (YSQL, port 5433).

YugabyteDB: DATABASE_URL=postgresql+psycopg://user:pass@host:5433/dbname?sslmode=require
A plain postgresql:// or postgres:// URL is rewritten to the psycopg 3 driver.
"""
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session, sessionmaker

from .config import get_database_url


def normalize_url(url: str) -> str:
    u = make_url(url)
    if u.drivername in ("postgres", "postgresql"):
        u = u.set(drivername="postgresql+psycopg")
    return u.render_as_string(hide_password=False)


def make_engine(url: str | None = None) -> Engine:
    url = normalize_url(url or get_database_url())
    kwargs = {"hide_parameters": True}  # SQL errors must not carry report text (bound values)
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_pre_ping"] = True
    return create_engine(url, **kwargs)


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine, expire_on_commit=False)
