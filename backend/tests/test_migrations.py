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


def test_0001_to_0002_maps_data_and_back(db_url):
    """Phase 2 data survives 0002 (states mapped, fingerprint filled) and the downgrade."""
    from datetime import datetime, timezone

    from sqlalchemy import text

    from app.services.dedup import fingerprint

    cfg = alembic_config(db_url)
    command.upgrade(cfg, "0001")
    engine = make_engine(db_url)
    now = datetime.now(timezone.utc)
    with engine.begin() as c:
        c.execute(text("INSERT INTO users (id, handle, auth_provider, is_moderator, created_at) "
                       "VALUES ('u1', 'old', 'apikey', :f, :n)"), {"f": False, "n": now})
        for rid, moderation, verdict in [("r1", "confirmed", "CONFIRMED_HALLUCINATION"),
                                         ("r2", "submitted", "INSUFFICIENT_EVIDENCE"),
                                         ("r3", "under_review", "POTENTIAL_HALLUCINATION"),
                                         ("r4", "rejected", "INSUFFICIENT_EVIDENCE")]:
            c.execute(text(
                "INSERT INTO reports (id, owner_id, visibility, moderation, verdict, claim, library, "
                "library_version, summary, redaction_count, created_at, updated_at) "
                "VALUES (:id, 'u1', 'public', :m, :v, 'Foo.bar() exists', 'Lib', '1.0', 's', 0, :n, :n)"),
                {"id": rid, "m": moderation, "v": verdict, "n": now})
        c.execute(text("INSERT INTO report_transitions (id, report_id, from_state, to_state, actor_id, created_at) "
                       "VALUES ('t1', 'r1', 'under_review', 'confirmed', 'u1', :n)"), {"n": now})
        c.execute(text("INSERT INTO consent_tokens (id, user_id, payload_hash, expires_at) "
                       "VALUES ('c1', 'u1', :h, :n)"), {"h": "a" * 64, "n": now})

    command.upgrade(cfg, "0002")
    with engine.connect() as c:
        rows = {r[0]: r[1:] for r in c.execute(text(
            "SELECT id, moderation, ai_verdict, fingerprint, duplicate_count FROM reports"))}
        assert rows["r1"][:2] == ("VERIFIED", "CONFIRMED_HALLUCINATION")
        assert [rows[k][0] for k in ("r2", "r3", "r4")] == ["PENDING", "POTENTIAL", "REJECTED"]
        assert rows["r1"][2] == fingerprint("Lib", "1.0", "Foo.bar() exists") and rows["r1"][3] == 0
        assert c.execute(text("SELECT from_state, to_state FROM report_transitions")).one() == ("POTENTIAL", "VERIFIED")
        assert c.execute(text("SELECT count(*) FROM consent_tokens")).scalar() == 0

    command.downgrade(cfg, "0001")
    with engine.connect() as c:
        got = {r[0]: r[1:] for r in c.execute(text("SELECT id, moderation, verdict FROM reports"))}
        assert got["r1"] == ("confirmed", "CONFIRMED_HALLUCINATION")
        assert got["r2"][0] == "submitted" and got["r3"][0] == "under_review"
        assert c.execute(text("SELECT from_state, to_state FROM report_transitions")).one() == ("under_review", "confirmed")
    engine.dispose()
    command.upgrade(cfg, "head")
