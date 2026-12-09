from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect

from app.db import make_engine
from app.models import Base

from .conftest import alembic_config

TABLES = {
    "users", "api_keys", "reports", "report_evidence", "report_transitions",
    "consent_tokens", "meko_sync", "search_cache", "usage_counters",
}


def test_upgrade_creates_all_tables(migrated_url):
    engine = make_engine(migrated_url)
    assert TABLES <= set(inspect(engine).get_table_names())
    engine.dispose()


def test_migration_matches_models(migrated_url):
    engine = make_engine(migrated_url)
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    engine.dispose()
    assert diff == []


def test_downgrade_removes_tables_and_upgrade_again(db_url):
    cfg = alembic_config(db_url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    engine = make_engine(db_url)
    assert not (TABLES & set(inspect(engine).get_table_names()))
    engine.dispose()
    command.upgrade(cfg, "head")
