"""Dedup is enforced by a UNIQUE column, not only by a check-then-insert."""
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import Report, User
from app.services import reports as reports_service
from app.services.dedup import dedup_key, fingerprint

from .conftest import draft

EV = {"url": "https://docs.example.org/x"}


def _row(owner_id, key, claim="c"):
    return Report(owner_id=owner_id, claim=claim, summary="s", dedup_key=key)


def test_unique_dedup_key_in_database(session):
    """Runs on SQLite, and on YugabyteDB when YUGABYTE_TEST_DATABASE_URL is set."""
    u = User(handle="u1")
    session.add(u)
    session.commit()
    session.add_all([_row(u.id, None, "a"), _row(u.id, None, "b")])  # NULLs never collide
    session.commit()
    session.add(_row(u.id, "k" * 64, "c"))
    session.commit()
    session.add(_row(u.id, "k" * 64, "d"))
    with pytest.raises(IntegrityError):
        session.commit()


def test_key_scope_public_vs_private():
    fp = fingerprint("lib", "1", "claim")
    assert dedup_key(fp, "public", "a") == dedup_key(fp, "public", "b")
    assert dedup_key(fp, "private", "a") != dedup_key(fp, "private", "b")
    assert dedup_key(fp, "private", "a") != dedup_key(fp, "public", "a")
    assert dedup_key(None, "public", "a") is None


def test_lost_race_becomes_duplicate_not_error(api, monkeypatch):
    """Both requests passed the lookup before either inserted: the INSERT must fail, and the
    loser must come back as a duplicate of the winner (token use rolled back and retried)."""
    a, b = api.user("alice"), api.user("bob")
    first = api.submit(a, draft(visibility="public")).json()["report"]
    real = reports_service.find_existing
    calls = {"n": 0}

    def blind_once(db, user, fp):
        calls["n"] += 1
        return None if calls["n"] == 1 else real(db, user, fp)

    monkeypatch.setattr(reports_service, "find_existing", blind_once)
    r = api.submit(b, draft(visibility="public"))
    assert r.status_code == 200 and r.json()["duplicate"] is True
    assert r.json()["report"]["id"] == first["id"] and r.json()["report"]["duplicate_count"] == 1
    assert calls["n"] == 2
    with api.session() as s:
        assert len(s.scalars(select(Report)).all()) == 1


def test_parallel_identical_submits_create_one_row(api):
    keys = [api.user(f"u{i}") for i in range(6)]
    tokens = []
    for k in keys:
        b = api.preview(k, draft(visibility="public")).json()
        tokens.append((k, {"consent_token": b["consent_token"], "payload": b["payload"]}))
    barrier = threading.Barrier(len(tokens))

    def go(item):
        k, body = item
        barrier.wait()
        return api.client.post("/v1/reports", headers=api.h(k), json=body)

    with ThreadPoolExecutor(len(tokens)) as ex:
        results = list(ex.map(go, tokens))
    codes = sorted(r.status_code for r in results)
    assert all(c in (200, 201) for c in codes), [r.text for r in results if r.status_code >= 400]
    assert codes.count(201) == 1
    with api.session() as s:
        rows = s.scalars(select(Report)).all()
        assert len(rows) == 1 and rows[0].duplicate_count == 5


def test_private_copies_of_different_users_coexist(api):
    a, b = api.user("alice"), api.user("bob")
    assert api.submit(a, draft(visibility="private")).status_code == 201
    assert api.submit(b, draft(visibility="private")).status_code == 201
    assert api.submit(a, draft(visibility="private")).json()["duplicate"] is True


def test_public_and_own_private_same_claim(api):
    a, b = api.user("alice"), api.user("bob")
    pub = api.submit(a, draft(visibility="public")).json()["report"]
    r = api.submit(b, draft(visibility="private")).json()   # bob's private matches the public one
    assert r["duplicate"] is True and r["report"]["id"] == pub["id"]


def test_reject_frees_key_and_reopen_conflicts(api):
    a, m = api.user("alice"), api.user("mod", moderator=True)
    rid = api.submit(a, draft(visibility="public")).json()["report"]["id"]
    url = f"/v1/reports/{rid}/moderation"
    assert api.client.post(url, json={"status": "REJECTED", "reason": "no"}, headers=api.h(m)).status_code == 200
    new = api.submit(a, draft(visibility="public")).json()
    assert new["duplicate"] is False
    # reopening the rejected one would give two active copies: refused
    r = api.client.post(url, json={"status": "PENDING", "reason": "again"}, headers=api.h(m))
    assert r.status_code == 409 and r.json()["error"]["code"] == "duplicate_active"
    with api.session() as s:
        assert s.get(Report, rid).moderation == "REJECTED" and s.get(Report, rid).dedup_key is None
    # after the active copy is withdrawn, reopening works and takes the key back
    api.client.delete(f"/v1/reports/{new['report']['id']}", headers=api.h(a))
    assert api.client.post(url, json={"status": "PENDING", "reason": "again"}, headers=api.h(m)).status_code == 200
    with api.session() as s:
        assert s.get(Report, rid).dedup_key is not None


def test_stale_moderation_write_is_refused(api, monkeypatch):
    """Two moderators: the second one's compare-and-set must fail with 409, not overwrite."""
    from app.services import moderation

    a, m = api.user("alice"), api.user("mod", moderator=True)
    rid = api.submit(a, draft(visibility="public")).json()["report"]["id"]
    real = moderation.Report.__table__  # noqa: F841 (keeps import used)
    with api.session() as s:           # another moderator already moved it
        s.get(Report, rid).moderation = "POTENTIAL"
        s.commit()
    orig_get = moderation.Session.get

    def stale_get(self, ent, ident, *a, **k):
        obj = orig_get(self, ent, ident, *a, **k)
        if ent is Report and obj is not None:
            self.expunge(obj)
            obj.moderation = "PENDING"      # what moderator 2 read before the other change
        return obj

    monkeypatch.setattr(moderation.Session, "get", stale_get)
    r = api.client.post(f"/v1/reports/{rid}/moderation", json={"status": "REJECTED", "reason": "x"}, headers=api.h(m))
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict"
    monkeypatch.undo()
    with api.session() as s:
        assert s.get(Report, rid).moderation == "POTENTIAL"
