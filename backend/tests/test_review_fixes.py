"""Tests for the Phase 3 review-fix round. One group per finding."""
from datetime import datetime, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError

from app.errors import ApiError
from app.models import ConsentToken, Report, ReportEvidence, ReportTransition, hash_api_key
from app.services import consent as consent_service
from app.services import moderation, reports as reports_service
from app.services.retry import is_retryable, run_write
from app.schemas.reports import clean_text, parse_https_url

from .conftest import draft

EV = {"url": "https://docs.example.org/changelog", "kind": "changelog"}
PW = "supersecret" + "99"
NUL = "\x00"


def mod(api, key, rid, **body):
    return api.client.post(f"/v1/reports/{rid}/moderation", json=body, headers=api.h(key))


# ---- DB high: retry on serialization failures (fake error, no server needed) ----

class FakeSerializationError(Exception):
    sqlstate = "40001"


class FakeDeadlock(Exception):
    sqlstate = "40P01"


class FakeOther(Exception):
    sqlstate = "42P01"


def _op_error(orig):
    return OperationalError("UPDATE x", {}, orig)


def test_is_retryable_by_sqlstate():
    assert is_retryable(_op_error(FakeSerializationError()))
    assert is_retryable(_op_error(FakeDeadlock()))
    assert not is_retryable(_op_error(FakeOther()))
    assert not is_retryable(ValueError("x"))


class _Db:
    def __init__(self):
        self.rollbacks = 0

    def rollback(self):
        self.rollbacks += 1


def test_run_write_retries_then_succeeds():
    db, calls = _Db(), {"n": 0}

    def fn():
        calls["n"] += 1
        if calls["n"] < 3:
            raise _op_error(FakeSerializationError())
        return "ok"

    assert run_write(db, fn, sleep=lambda s: None) == "ok"
    assert calls["n"] == 3 and db.rollbacks == 2


def test_run_write_gives_503_after_three_tries():
    db, calls = _Db(), {"n": 0}

    def fn():
        calls["n"] += 1
        raise _op_error(FakeDeadlock())

    with pytest.raises(ApiError) as e:
        run_write(db, fn, sleep=lambda s: None)
    assert e.value.status_code == 503 and e.value.code == "busy" and calls["n"] == 3


def test_run_write_does_not_retry_other_errors():
    db, calls = _Db(), {"n": 0}

    def fn():
        calls["n"] += 1
        raise _op_error(FakeOther())

    with pytest.raises(OperationalError):
        run_write(db, fn, sleep=lambda s: None)
    assert calls["n"] == 1


def test_run_write_integrity_retry_only_when_asked():
    for flag, expected in ((False, 1), (True, 2)):
        db, calls = _Db(), {"n": 0}

        def fn():
            calls["n"] += 1
            raise IntegrityError("INSERT", {}, Exception("dup"))

        with pytest.raises(IntegrityError):
            run_write(db, fn, retry_integrity=flag, sleep=lambda s: None)
        assert calls["n"] == expected


def test_submit_survives_one_serialization_failure(api, monkeypatch):
    key = api.user("alice")
    b = api.preview(key, draft()).json()
    real = consent_service.consume
    calls = {"n": 0}

    def flaky(*a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise _op_error(FakeSerializationError())
        return real(*a, **k)

    monkeypatch.setattr(consent_service, "consume", flaky)
    r = api.client.post("/v1/reports", headers=api.h(key), json={"consent_token": b["consent_token"], "payload": b["payload"]})
    assert r.status_code == 201 and calls["n"] == 2
    with api.session() as s:
        assert len(s.scalars(select(Report)).all()) == 1


def test_submit_returns_503_not_500_when_database_stays_busy(api, monkeypatch):
    key = api.user("alice")
    b = api.preview(key, draft()).json()

    def always(*a, **k):
        raise _op_error(FakeSerializationError())

    monkeypatch.setattr(consent_service, "consume", always)
    monkeypatch.setattr("app.services.retry.time.sleep", lambda s: None)
    r = api.client.post("/v1/reports", headers=api.h(key), json={"consent_token": b["consent_token"], "payload": b["payload"]})
    assert r.status_code == 503 and r.json()["error"]["code"] == "busy" and r.headers["retry-after"] == "1"


def test_moderation_retries_serialization_failure(api, monkeypatch):
    a, m = api.user("alice"), api.user("mod", moderator=True)
    rid = api.submit(a, draft(visibility="public")).json()["report"]["id"]
    real = moderation._transition
    calls = {"n": 0}

    def flaky(*args, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise _op_error(FakeDeadlock())
        return real(*args, **k)

    monkeypatch.setattr(moderation, "_transition", flaky)
    assert mod(api, m, rid, status="POTENTIAL", reason="x").status_code == 200 and calls["n"] == 2


def test_unhandled_serialization_error_is_503_backstop(api, monkeypatch):
    from fastapi.testclient import TestClient

    import app.api.routes.reports as routes

    key = api.user("alice")

    def boom(*a, **k):
        raise _op_error(FakeSerializationError())

    monkeypatch.setattr(routes.reports, "search", boom)
    with TestClient(api.app, raise_server_exceptions=False) as c:
        r = c.get("/v1/reports", headers=api.h(key))
    assert r.status_code == 503 and r.json()["error"]["code"] == "busy"


# ---- real two-session races (run on SQLite, and on YugabyteDB when configured) ----

def test_consent_double_use_across_two_sessions(api):
    """Session B already holds the token row (used_at None) when A consumes it. B must lose at the UPDATE."""
    key = api.user("alice")
    b = api.preview(key, draft()).json()
    from app.models import User
    with api.session() as sa, api.session() as sb:
        ua = sa.scalars(select(User)).one()
        ub = sb.scalars(select(User)).one()
        stale = sb.scalars(select(ConsentToken)).one()               # B's stale view (keep a reference, or the identity map drops it)
        assert stale.used_at is None
        consent_service.consume(sa, ua, b["consent_token"], b["payload_hash"])
        sa.commit()
        with pytest.raises(ApiError) as e:
            consent_service.consume(sb, ub, b["consent_token"], b["payload_hash"])
        assert e.value.code == "consent_used"


def test_moderation_stale_write_across_two_sessions(api):
    a, m1, m2 = api.user("alice"), api.user("mod1", moderator=True), api.user("mod2", moderator=True)
    rid = api.submit(a, draft(visibility="public")).json()["report"]["id"]
    from app.models import User
    from app.schemas.reports import ModerationRequest
    with api.session() as s1, api.session() as s2:
        u1 = s1.scalars(select(User).where(User.handle == "mod1")).one()
        u2 = s2.scalars(select(User).where(User.handle == "mod2")).one()
        stale = s2.get(Report, rid)                                   # moderator 2 read PENDING (keep the reference)
        assert stale.moderation == "PENDING"
        moderation.transition(s1, rid, u1, ModerationRequest(status="POTENTIAL", reason="first"))
        with pytest.raises(ApiError) as e:
            moderation.transition(s2, rid, u2, ModerationRequest(status="REJECTED", reason="second"))
        assert e.value.status_code == 409 and e.value.code == "conflict"
    with api.session() as s:
        assert s.get(Report, rid).moderation == "POTENTIAL"
        rows = s.scalars(select(ReportTransition)).all()
        assert [(t.from_state, t.to_state) for t in rows] == [("PENDING", "POTENTIAL")]


# ---- Security medium: REJECTED public reports are hidden from other users ----

def test_rejected_public_report_hidden_from_others(api):
    a, b, m = api.user("alice"), api.user("bob"), api.user("mod", moderator=True)
    rid = api.submit(a, draft(visibility="public")).json()["report"]["id"]
    assert api.client.get(f"/v1/reports/{rid}", headers=api.h(b)).status_code == 200
    assert mod(api, m, rid, status="REJECTED", reason="spam").status_code == 200
    missing = api.client.get("/v1/reports/does-not-exist", headers=api.h(b))
    r = api.client.get(f"/v1/reports/{rid}", headers=api.h(b))
    assert r.status_code == 404 and r.json() == missing.json()
    assert api.client.get(f"/v1/reports/{rid}/transitions", headers=api.h(b)).status_code == 404
    for params in ({}, {"q": "get_json"}, {"moderation_status": "REJECTED"}, {"library": "requests"}):
        assert api.client.get("/v1/reports", params=params, headers=api.h(b)).json()["total"] == 0, params
    # owner and moderator still see it
    for k in (a, m):
        assert api.client.get(f"/v1/reports/{rid}", headers=api.h(k)).status_code == 200
    assert api.client.get("/v1/reports", params={"moderation_status": "REJECTED"}, headers=api.h(a)).json()["total"] == 1
    assert api.client.get("/v1/reports/mine", headers=api.h(a)).json()["total"] == 1


def test_reopened_report_is_visible_again(api):
    a, b, m = api.user("alice"), api.user("bob"), api.user("mod", moderator=True)
    rid = api.submit(a, draft(visibility="public")).json()["report"]["id"]
    mod(api, m, rid, status="REJECTED", reason="x")
    mod(api, m, rid, status="POTENTIAL", reason="reopened")
    assert api.client.get(f"/v1/reports/{rid}", headers=api.h(b)).status_code == 200


# ---- QA medium: control characters everywhere ----

def test_clean_text_removes_controls_and_invisible_format_chars():
    assert clean_text("a" + NUL + "b\x07c\u202ed\u200be\u2066f") == "abcdef"
    assert clean_text("line1\nline2\ttab") == "line1\nline2\ttab"
    assert clean_text("é ü 日本 👩\u200d💻") == "é ü 日本 👩\u200d💻"       # joiner kept for emoji
    assert clean_text("a\u2028b") == "ab"


def test_nul_in_every_draft_text_field_is_stripped(api):
    key = api.user("alice")
    d = draft(claim="c" + NUL + "laim", summary="s\x07um", wrong_fact="w" + NUL, correct_fact="x\u202ey",
              library="li" + NUL + "b", language="p" + NUL + "y", library_version="1" + NUL + ".0",
              tool_name="t" + NUL, model_name="m\u200b", evidence=[{"url": EV["url"], "note": "n" + NUL + "ote"}])
    p = api.preview(key, d).json()["payload"]
    assert p["claim"] == "claim" and p["summary"] == "sum" and p["library"] == "lib" and p["language"] == "py"
    assert p["library_version"] == "1.0" and p["tool_name"] == "t" and p["model_name"] == "m"
    assert p["wrong_fact"] == "w" and p["correct_fact"] == "xy" and p["evidence"][0]["note"] == "note"
    r = api.submit(key, d)
    assert r.status_code == 201
    with api.session() as s:
        row = s.scalars(select(Report)).one()
        assert NUL not in (row.claim + row.summary + row.library + row.language)


@pytest.mark.parametrize("url", [
    "https://docs.example.org/a" + NUL + "b", "https://docs.example.org/a\x07b", "https://docs.example.org/a b",
    "https://docs.example.org/a\u202eb", "https://docs.example.org/a\nb", "https://docs.example.org/a\u200bb",
])
def test_evidence_url_with_control_or_space_is_rejected(api, url):
    key = api.user("alice")
    r = api.preview(key, draft(evidence=[{"url": url}]))
    assert r.status_code == 422 and "docs.example.org" not in r.text   # value not echoed


def test_moderator_reason_and_evidence_are_cleaned(api):
    a, m = api.user("alice"), api.user("mod", moderator=True)
    rid = api.submit(a, draft(visibility="public")).json()["report"]["id"]
    r = mod(api, m, rid, status="VERIFIED", ai_verdict="VERIFIED_INFORMATION", reason="ok" + NUL + "\x07\u202e!", evidence=[
        {"url": EV["url"], "note": "n" + NUL}])
    assert r.status_code == 200
    with api.session() as s:
        assert s.scalars(select(ReportTransition)).one().reason == "ok!"
        assert s.scalars(select(ReportEvidence)).one().note == "n"


def test_moderator_url_with_nul_and_reason_only_controls_rejected(api):
    a, m = api.user("alice"), api.user("mod", moderator=True)
    rid = api.submit(a, draft(visibility="public")).json()["report"]["id"]
    assert mod(api, m, rid, status="VERIFIED", ai_verdict="VERIFIED_INFORMATION", reason="x", evidence=[{"url": "https://x.org/a" + NUL}]).status_code == 422
    assert mod(api, m, rid, status="POTENTIAL", reason=NUL + "\x07").status_code == 422
    with api.session() as s:
        assert s.scalars(select(ReportTransition)).first() is None


def test_nul_in_query_params_ids_and_tokens(api):
    key = api.user("alice")
    api.submit(key, draft())
    for params in ({"q": NUL}, {"q": "a" + NUL}, {"library": NUL}, {"language": "p" + NUL}, {"version": NUL + "1"}):
        assert api.client.get("/v1/reports", params=params, headers=api.h(key)).status_code == 200, params
    r = api.client.get("/v1/reports", params={"q": "get_js" + NUL + "on"}, headers=api.h(key)).json()
    assert r["total"] == 1                                                 # NUL stripped, match found
    for path in ("/v1/reports/a%00b", "/v1/reports/" + "a" * 65, "/v1/reports/a%20b", "/v1/keys/a%00b"):
        method = api.client.delete if path.startswith("/v1/keys") else api.client.get
        assert method(path, headers=api.h(key)).status_code in (404, 422), path
    r = api.client.post("/v1/reports", headers=api.h(key), json={"consent_token": "a" + NUL, "payload": draft()})
    assert r.status_code == 422


# ---- Security low: evidence host/port checks ----

@pytest.mark.parametrize("url", [
    "https://localhost/x", "https://127.0.0.1/x", "https://169.254.169.254/x", "https://10.0.0.5/x",
    "https://192.168.1.1/x", "https://[::1]/x", "https://0.0.0.0/x", "https://foo.localhost/x",
    "https://docs.example.org:99999999/x", "https://docs.example.org:abc/x",
])
def test_evidence_url_local_hosts_and_bad_ports_rejected(url):
    with pytest.raises(ValueError):
        parse_https_url(url)


def test_normal_urls_still_accepted():
    for url in ("https://docs.python.org/3/library/os.html", "https://example.org:8443/a?b=c#d",
                "https://8.8.8.8/x", "https://docs.example.org/x?k=[REDACTED:env_secret]"):
        assert parse_https_url(url) == url


# ---- DB medium: timestamps always carry a UTC offset ----

def test_timestamps_have_utc_offset(api):
    a, m = api.user("alice"), api.user("mod", moderator=True)
    rid = api.submit(a, draft(visibility="public")).json()["report"]["id"]
    mod(api, m, rid, status="POTENTIAL", reason="x")
    body = api.client.get(f"/v1/reports/{rid}", headers=api.h(a)).json()
    for field in ("created_at", "updated_at"):
        assert datetime.fromisoformat(body[field].replace("Z", "+00:00")).utcoffset() == timezone.utc.utcoffset(None)
    t = api.client.get(f"/v1/reports/{rid}/transitions", headers=api.h(a)).json()[0]
    assert datetime.fromisoformat(t["created_at"].replace("Z", "+00:00")).tzinfo is not None
    k = api.client.get("/v1/keys", headers=api.h(a)).json()[0]
    assert datetime.fromisoformat(k["created_at"].replace("Z", "+00:00")).tzinfo is not None
    w = api.client.delete(f"/v1/reports/{rid}", headers=api.h(a)).json()
    assert datetime.fromisoformat(w["withdrawn_at"].replace("Z", "+00:00")).tzinfo is not None


# ---- DB medium: Meko pointer kept on withdrawal ----

def test_withdraw_keeps_meko_memory_id_for_a_later_remote_delete(api):
    a = api.user("alice")
    rid = api.submit(a, draft(visibility="public")).json()["report"]["id"]
    with api.session() as s:
        s.get(Report, rid).meko_memory_id = "mem_123"
        s.commit()
    api.client.delete(f"/v1/reports/{rid}", headers=api.h(a))
    with api.session() as s:
        r = s.get(Report, rid)
        assert r.meko_memory_id == "mem_123" and r.claim == "[withdrawn]"


# ---- Security low: cheap fixes ----

def test_preview_response_is_not_cacheable(api):
    key = api.user("alice")
    assert api.preview(key, draft()).headers["cache-control"] == "no-store"


def test_old_consent_tokens_are_purged_on_issue(api):
    from datetime import timedelta

    from app.models import utcnow
    key = api.user("alice")
    api.preview(key, draft())
    with api.session() as s:
        s.scalars(select(ConsentToken)).one().expires_at = utcnow() - timedelta(hours=2)
        s.commit()
    api.preview(key, draft(claim="another claim"))
    with api.session() as s:
        assert len(s.scalars(select(ConsentToken)).all()) == 1


def test_withdraw_removes_evidence_even_if_added_just_before(api):
    """Row is overwritten and flushed first, then evidence is deleted: nothing survives."""
    a, m = api.user("alice"), api.user("mod", moderator=True)
    rid = api.submit(a, draft(visibility="public", evidence=[EV])).json()["report"]["id"]
    mod(api, m, rid, status="POTENTIAL", reason="x", evidence=[{"url": "https://docs.example.org/two"}])
    api.client.delete(f"/v1/reports/{rid}", headers=api.h(a))
    with api.session() as s:
        assert s.scalars(select(ReportEvidence)).first() is None


def test_moderation_integrity_error_other_than_dedup_is_generic_conflict(api, monkeypatch):
    """A non-dedup IntegrityError must not be reported as duplicate_active."""
    from sqlalchemy.orm import Session

    a, m = api.user("alice"), api.user("mod", moderator=True)
    rid = api.submit(a, draft(visibility="public")).json()["report"]["id"]
    real = Session.execute

    def fake(self, stmt, *args, **kw):
        if "UPDATE reports" in str(stmt) and "moderation" in str(stmt):
            raise IntegrityError("UPDATE", {}, Exception("CHECK constraint failed: ck_reports_moderation"))
        return real(self, stmt, *args, **kw)

    monkeypatch.setattr(Session, "execute", fake)
    r = mod(api, m, rid, status="POTENTIAL", reason="x")
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict"
