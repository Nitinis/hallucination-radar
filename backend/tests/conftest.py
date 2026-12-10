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


# ---- API fixtures (SQLite temp DB built by Alembic) ----

class Api:
    def __init__(self, client, url, app):
        self.client, self.url, self.app = client, url, app

    def session(self):
        engine = make_engine(self.url)
        return make_session_factory(engine)()

    def user(self, handle, moderator=False, disabled=False):
        """Create a user and one API key (as the CLI would). Returns the key."""
        from datetime import datetime, timezone

        from app.models import ApiKey, User, generate_api_key, hash_api_key
        key = generate_api_key()
        with self.session() as s:
            u = User(handle=handle, is_moderator=moderator,
                     disabled_at=datetime.now(timezone.utc) if disabled else None)
            s.add(u)
            s.flush()
            s.add(ApiKey(user_id=u.id, key_hash=hash_api_key(key)))
            s.commit()
        return key

    @staticmethod
    def h(key):
        return {"Authorization": f"Bearer {key}"}

    def preview(self, key, draft):
        return self.client.post("/v1/consent/preview", json={"draft": draft}, headers=self.h(key))

    def submit(self, key, draft):
        """Preview then submit. Returns the submit response."""
        p = self.preview(key, draft)
        assert p.status_code == 200, p.text
        b = p.json()
        return self.client.post("/v1/reports", headers=self.h(key),
                                json={"consent_token": b["consent_token"], "payload": b["payload"]})


def draft(**kw):
    d = {"claim": "requests.get_json() returns parsed JSON", "summary": "The assistant used a method that does not exist.",
         "library": "requests", "language": "python", "library_version": "2.32.0"}
    d.update(kw)
    return d


@pytest.fixture
def api(migrated_url):
    """API on a migrated database: SQLite always, YugabyteDB too when YUGABYTE_TEST_DATABASE_URL is set."""
    from fastapi.testclient import TestClient

    from app.config import Settings
    from app.main import create_app

    url = migrated_url
    app = create_app(Settings(database_url=url, preview_rate_per_min=1000, submit_rate_per_min=1000))
    with TestClient(app) as client:
        yield Api(client, url, app)
