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


def test_0002_to_0003_keys_scrub_and_downgrade(db_url):
    """0003: one active report keeps the dedup key, rejected ones get none, rows withdrawn under the
    0002 soft delete lose their text and evidence. Downgrade works (scrubbed text stays scrubbed)."""
    from datetime import datetime, timedelta, timezone

    from sqlalchemy import text

    from app.services.dedup import dedup_key, fingerprint

    cfg = alembic_config(db_url)
    command.upgrade(cfg, "0002")
    engine = make_engine(db_url)
    t0 = datetime.now(timezone.utc)
    fp = fingerprint("lib", "1", "same claim")
    with engine.begin() as c:
        c.execute(text("INSERT INTO users (id, handle, auth_provider, is_moderator, created_at) "
                       "VALUES ('u1', 'x', 'apikey', :f, :n)"), {"f": False, "n": t0})
        rows = [("old", "public", "PENDING", None, 0), ("dup", "public", "PENDING", None, 1),
                ("rej", "public", "REJECTED", None, 2), ("gone", "public", "PENDING", t0, 3),
                ("priv", "private", "POTENTIAL", None, 4)]
        for rid, vis, mod, wd, i in rows:
            c.execute(text(
                "INSERT INTO reports (id, owner_id, visibility, moderation, ai_verdict, claim, wrong_fact, library, "
                "library_version, summary, redaction_count, payload_hash, fingerprint, duplicate_count, "
                "created_at, updated_at, withdrawn_at) VALUES (:id, 'u1', :v, :m, 'INSUFFICIENT_EVIDENCE', "
                "'same claim', 'secret-ish text', 'lib', '1', 'long summary', 0, :h, :fp, 0, :n, :n, :w)"),
                {"id": rid, "v": vis, "m": mod, "h": "a" * 64, "fp": fp, "n": t0 + timedelta(seconds=i), "w": wd})
        c.execute(text("INSERT INTO report_evidence (id, report_id, url, domain, kind, added_by, added_at) "
                       "VALUES ('e1', 'gone', 'https://x.org/a', 'x.org', 'docs', 'u1', :n)"), {"n": t0})
        c.execute(text("INSERT INTO report_transitions (id, report_id, from_state, to_state, actor_id, reason, "
                       "created_at) VALUES ('t1', 'gone', 'PENDING', 'POTENTIAL', 'u1', 'quoted text', :n)"), {"n": t0})

    command.upgrade(cfg, "0003")
    with engine.connect() as c:
        got = {r[0]: r[1:] for r in c.execute(text(
            "SELECT id, dedup_key, claim, wrong_fact, payload_hash, fingerprint FROM reports"))}
        assert got["old"][0] == dedup_key(fp, "public", "u1")
        assert got["dup"][0] is None and got["rej"][0] is None          # only the oldest active copy is keyed
        assert got["priv"][0] == dedup_key(fp, "private", "u1")
        assert got["gone"] == (None, "[withdrawn]", None, None, None)
        assert c.execute(text("SELECT count(*) FROM report_evidence")).scalar() == 0
        assert c.execute(text("SELECT reason FROM report_transitions")).scalar() is None
        assert got["old"][1] == "same claim"                            # active rows untouched

    command.downgrade(cfg, "0002")
    with engine.connect() as c:
        from sqlalchemy import inspect as sa_inspect
        assert "dedup_key" not in {col["name"] for col in sa_inspect(c).get_columns("reports")}  # any database
        assert c.execute(text("SELECT claim FROM reports WHERE id = 'gone'")).scalar() == "[withdrawn]"
    engine.dispose()
    command.upgrade(cfg, "head")


def test_full_chain_up_and_down_one_step_at_a_time(db_url):
    cfg = alembic_config(db_url)
    for rev in ("0001", "0002", "0003"):
        command.upgrade(cfg, rev)
    for rev in ("0002", "0001", "base"):
        command.downgrade(cfg, rev)
    command.upgrade(cfg, "head")


def test_migrations_never_force_table_rebuild():
    """recreate='always' rebuilds tables on PostgreSQL/YugabyteDB too (DROP TABLE fails on FKs).
    Only the default 'auto' is allowed: it rebuilds on SQLite and uses plain ALTER elsewhere."""
    from .conftest import BACKEND

    versions = BACKEND.parent / "database" / "migrations" / "versions"
    for path in versions.glob("*.py"):
        assert "recreate=" not in path.read_text(encoding="utf-8"), path.name


def test_migrations_do_not_import_app_code():
    from .conftest import BACKEND

    for path in (BACKEND.parent / "database" / "migrations" / "versions").glob("*.py"):
        src = path.read_text(encoding="utf-8")
        assert "from app" not in src and "import app" not in src, path.name


def test_frozen_migration_helpers_match_app_rule_today():
    """The migrations carry frozen copies of the dedup rule. If the app rule changes on purpose,
    this fails: that is the reminder to add a NEW migration, not to edit the old ones."""
    import importlib.util

    from app.services import dedup

    from .conftest import BACKEND

    def load(name):
        p = BACKEND.parent / "database" / "migrations" / "versions" / name
        spec = importlib.util.spec_from_file_location(name[:4], p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    m2 = load("0002_moderation_ai_verdict_dedup_consent.py")
    m3 = load("0003_dedup_unique_withdrawal_scrub.py")
    for lib, ver, claim in [("Requests", " 2.32 ", "Foo.bar() exists!"), (None, None, "ünï  cödé"), ("x", "1", "")]:
        assert m2.fingerprint(lib, ver, claim) == dedup.fingerprint(lib, ver, claim)
    fp = dedup.fingerprint("a", "1", "c")
    for vis in ("public", "private"):
        assert m3.dedup_key(fp, vis, "u1") == dedup.dedup_key(fp, vis, "u1")
    assert m3.dedup_key(None, "public", "u1") is None
