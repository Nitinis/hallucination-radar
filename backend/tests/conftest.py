"""Fixtures. Runs on a temp SQLite file; also on YugabyteDB when YUGABYTE_TEST_DATABASE_URL is set."""
import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.db import make_engine, make_session_factory

BACKEND = Path(__file__).resolve().parents[1]
YB_URL = os.environ.get("YUGABYTE_TEST_DATABASE_URL", "")
YB_SKIP = "YUGABYTE_TEST_DATABASE_URL is not set; no YugabyteDB available to test against"


def alembic_config(url: str) -> Config:
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND.parent / "database" / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return cfg


def _drop_everything(engine) -> None:
    from app.models import Base
    Base.metadata.drop_all(engine)
    with engine.begin() as c:
        c.execute(text("DROP TABLE IF EXISTS alembic_version"))


@pytest.fixture(
    params=["sqlite", pytest.param("yugabyte", marks=pytest.mark.skipif(not YB_URL, reason=YB_SKIP))]
)
def db_url(request, tmp_path):
    if request.param == "sqlite":
        yield f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    else:
        engine = make_engine(YB_URL)
        _drop_everything(engine)
        yield YB_URL
        _drop_everything(engine)
        engine.dispose()


@pytest.fixture
def migrated_url(db_url):
    command.upgrade(alembic_config(db_url), "head")
    return db_url


@pytest.fixture
def session(migrated_url):
    engine = make_engine(migrated_url)
    with make_session_factory(engine)() as s:
        yield s
    engine.dispose()
