from datetime import timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import (
    ApiKey, ConsentToken, MekoSync, Report, ReportEvidence, ReportTransition,
    SearchCache, UsageCounter, User, generate_api_key, hash_api_key, utcnow, verify_api_key,
)


def make_user(session, handle="alice", moderator=False):
    u = User(handle=handle, is_moderator=moderator)
    session.add(u)
    session.commit()
    return u


def make_report(session, owner, **kw):
    r = Report(owner_id=owner.id, claim="foo() exists", summary="s", **kw)
    session.add(r)
    session.commit()
    return r


def test_insert_and_read_every_table(session):
    u = make_user(session)
    key = generate_api_key()
    session.add(ApiKey(user_id=u.id, key_hash=hash_api_key(key), label="laptop"))
    r = make_report(session, u, library="requests", library_version="2.32")
    session.add_all([
        ReportEvidence(report_id=r.id, url="https://docs.example.org/x", domain="docs.example.org",
                       kind="docs", added_by=u.id),
        ReportTransition(report_id=r.id, from_state="PENDING", to_state="POTENTIAL", actor_id=u.id),
        ConsentToken(user_id=u.id, token_hash="t" * 64, payload_hash="a" * 64, expires_at=utcnow() + timedelta(minutes=10)),
        MekoSync(report_id=r.id, state="pending"),
        SearchCache(query_hash="b" * 64, result_ids=[r.id, "x"], source="database",
                    expires_at=utcnow() + timedelta(hours=1)),
        UsageCounter(name="meko_memory_search", count=1),
    ])
    session.commit()
    session.expire_all()

    assert session.get(User, u.id).is_moderator is False
    assert session.query(ApiKey).one().key_hash == hash_api_key(key)
    got = session.get(Report, r.id)
    assert (got.visibility, got.moderation, got.ai_verdict) == ("private", "PENDING", "INSUFFICIENT_EVIDENCE")
    assert got.created_at is not None
    assert session.query(ReportEvidence).one().kind == "docs"
    assert session.query(ReportTransition).one().to_state == "POTENTIAL"
    assert session.query(ConsentToken).one().used_at is None
    assert session.query(MekoSync).one().state == "pending"
    assert session.query(SearchCache).one().result_ids == [r.id, "x"]
    assert session.get(UsageCounter, "meko_memory_search").count == 1


def test_confirmed_verdict_needs_verified_moderation(session):
    u = make_user(session)
    with pytest.raises(IntegrityError):
        make_report(session, u, ai_verdict="CONFIRMED_HALLUCINATION", moderation="PENDING")
    session.rollback()
    ok = make_report(session, u, ai_verdict="CONFIRMED_HALLUCINATION", moderation="VERIFIED")
    assert ok.id


def test_bad_enum_values_rejected(session):
    u = make_user(session)
    with pytest.raises(IntegrityError):
        make_report(session, u, moderation="bogus")
    session.rollback()
    with pytest.raises(IntegrityError):
        make_report(session, u, moderation="submitted")  # Phase 2 value, gone in 0002
    session.rollback()
    with pytest.raises(IntegrityError):
        make_report(session, u, ai_confidence=1.5)


def test_evidence_must_be_https(session):
    u = make_user(session)
    r = make_report(session, u)
    session.add(ReportEvidence(report_id=r.id, url="http://x.org", domain="x.org", kind="docs", added_by=u.id))
    with pytest.raises(IntegrityError):
        session.commit()


def test_api_key_unique_hash(session):
    u = make_user(session)
    session.add(ApiKey(user_id=u.id, key_hash="h" * 64))
    session.commit()
    session.add(ApiKey(user_id=u.id, key_hash="h" * 64))
    with pytest.raises(IntegrityError):
        session.commit()


def test_api_key_hash_round_trip():
    key = generate_api_key()
    h = hash_api_key(key)
    assert len(h) == 64 and key not in h
    assert verify_api_key(key, h)
    assert not verify_api_key(key + "x", h)


def test_no_plain_key_column():
    from app.models import Base
    cols = {c.name for c in Base.metadata.tables["api_keys"].columns}
    assert "key" not in cols and "key_hash" in cols
