from sqlalchemy import select

from app.models import Report, ReportEvidence, ReportTransition

from .conftest import draft

EV = {"url": "https://docs.example.org/changelog", "kind": "changelog"}
PW = "supersecret" + "99"


def _setup(api, **kw):
    a, m = api.user("alice"), api.user("mod", moderator=True)
    rid = api.submit(a, draft(visibility="public", **kw)).json()["report"]["id"]
    return a, m, rid


def mod(api, key, rid, **body):
    return api.client.post(f"/v1/reports/{rid}/moderation", json=body, headers=api.h(key))


def test_default_is_pending_and_non_moderator_cannot_change(api):
    a, m, rid = _setup(api)
    assert api.client.get(f"/v1/reports/{rid}", headers=api.h(a)).json()["moderation_status"] == "PENDING"
    other = api.user("bob")
    for k in (a, other):
        r = mod(api, k, rid, status="POTENTIAL", reason="x")
        assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden"
    assert mod(api, "halr_bad", rid, status="POTENTIAL", reason="x").status_code == 401
    with api.session() as s:
        assert s.scalars(select(Report)).one().moderation == "PENDING"
        assert s.scalars(select(ReportTransition)).first() is None


def test_transitions_write_audit_rows(api):
    a, m, rid = _setup(api)
    assert mod(api, m, rid, status="POTENTIAL", reason="looks plausible").json()["moderation_status"] == "POTENTIAL"
    r = mod(api, m, rid, status="VERIFIED", ai_verdict="VERIFIED_INFORMATION", reason="matches changelog", evidence=[EV])
    assert r.status_code == 200
    body = r.json()
    assert body["moderation_status"] == "VERIFIED" and body["human_verified"] is True
    assert body["evidence"][0]["domain"] == "docs.example.org"
    assert mod(api, m, rid, status="REJECTED", reason="retracted").json()["moderation_status"] == "REJECTED"
    with api.session() as s:
        rows = s.scalars(select(ReportTransition).order_by(ReportTransition.created_at)).all()
        assert [(t.from_state, t.to_state) for t in rows] == [
            ("PENDING", "POTENTIAL"), ("POTENTIAL", "VERIFIED"), ("VERIFIED", "REJECTED")]
        owner_id = s.scalars(select(Report)).one().owner_id
        assert all(t.actor_id != owner_id and t.reason for t in rows)
    trail = api.client.get(f"/v1/reports/{rid}/transitions", headers=api.h(a)).json()   # owner may read
    assert [t["to_state"] for t in trail] == ["POTENTIAL", "VERIFIED", "REJECTED"]


def test_verified_requires_https_evidence(api):
    a, m, rid = _setup(api)
    r = mod(api, m, rid, status="VERIFIED", ai_verdict="VERIFIED_INFORMATION", reason="trust me")
    assert r.status_code == 422 and r.json()["error"]["code"] == "evidence_required"
    r = mod(api, m, rid, status="VERIFIED", ai_verdict="VERIFIED_INFORMATION", reason="x", evidence=[{"url": "http://insecure.org/x"}])
    assert r.status_code == 422
    with api.session() as s:
        assert s.scalars(select(Report)).one().moderation == "PENDING"
        assert s.scalars(select(ReportTransition)).first() is None
    # evidence already on the report (from the submitter) also counts
    c = api.user("carol")
    rid2 = api.submit(c, draft(claim="other claim", visibility="public", evidence=[EV])).json()["report"]["id"]
    assert mod(api, m, rid2, status="VERIFIED", ai_verdict="VERIFIED_INFORMATION", reason="ok").status_code == 200


def test_reason_required_and_no_op_rejected(api):
    a, m, rid = _setup(api)
    assert mod(api, m, rid, status="POTENTIAL").status_code == 422
    assert mod(api, m, rid, status="POTENTIAL", reason="").status_code == 422
    assert mod(api, m, rid, status="BOGUS", reason="x").status_code == 422
    assert mod(api, m, rid, status="PENDING", reason="x").status_code == 409


def test_confirmed_hallucination_only_with_verified(api):
    a, m, rid = _setup(api)
    assert mod(api, m, rid, status="POTENTIAL", reason="x", ai_verdict="CONFIRMED_HALLUCINATION").status_code == 422
    r = mod(api, m, rid, status="VERIFIED", reason="x", evidence=[EV], ai_verdict="CONFIRMED_HALLUCINATION")
    assert r.json()["ai_verdict"] == "CONFIRMED_HALLUCINATION" and r.json()["moderation_status"] == "VERIFIED"
    # leaving VERIFIED downgrades the AI verdict so the DB rule stays true
    r = mod(api, m, rid, status="REJECTED", reason="retracted")
    assert r.json()["ai_verdict"] == "POTENTIAL_HALLUCINATION"


def test_withdrawn_report_cannot_be_moderated(api):
    a, m, rid = _setup(api)
    api.client.delete(f"/v1/reports/{rid}", headers=api.h(a))
    assert mod(api, m, rid, status="POTENTIAL", reason="x").status_code == 409


def test_moderation_of_missing_report_is_404(api):
    m = api.user("mod", moderator=True)
    assert mod(api, m, "nope", status="POTENTIAL", reason="x").status_code == 404


def test_moderator_reason_is_redacted(api):
    a, m, rid = _setup(api)
    mod(api, m, rid, status="POTENTIAL", reason="see password=" + PW)
    with api.session() as s:
        assert PW not in s.scalars(select(ReportTransition)).one().reason


def test_ai_fields_are_separate_in_response(api):
    a, m, rid = _setup(api, ai_verdict="POTENTIAL_HALLUCINATION", ai_confidence=0.9)
    r = api.client.get(f"/v1/reports/{rid}", headers=api.h(a)).json()
    assert r["moderation_status"] == "PENDING" and r["human_verified"] is False
    assert r["ai_verdict"] == "POTENTIAL_HALLUCINATION" and r["ai_confidence"] == 0.9
    assert "verdict" not in r and "moderation" not in r
    with api.session() as s:
        assert s.scalars(select(ReportEvidence)).first() is None


def test_moderator_evidence_url_is_redacted_before_storing(api):
    a, m, rid = _setup(api)
    aws = "AK" + "IA" + "ABCDEFGHIJKLMNOP"
    r = mod(api, m, rid, status="VERIFIED", ai_verdict="VERIFIED_INFORMATION", reason="ok", evidence=[{"url": "https://docs.example.org/x?k=" + aws}])
    assert r.status_code == 200 and aws not in r.text
    with api.session() as s:
        assert aws not in s.scalars(select(ReportEvidence)).one().url

# ---- Phase 4: VERIFIED needs a verdict; a moderator cannot verify their own report ----

def test_verified_needs_a_verdict_of_confirmed_or_verified_information(api):
    a, m, rid = _setup(api)
    for body in ({}, {"ai_verdict": "POTENTIAL_HALLUCINATION"}, {"ai_verdict": "INSUFFICIENT_EVIDENCE"}):
        r = mod(api, m, rid, status="VERIFIED", reason="x", evidence=[EV], **body)
        assert r.status_code == 422 and r.json()["error"]["code"] == "verdict_required"
    with api.session() as s:
        assert s.scalars(select(Report)).one().moderation == "PENDING"
        assert s.scalars(select(ReportTransition)).first() is None
    for i, v in enumerate(("CONFIRMED_HALLUCINATION", "VERIFIED_INFORMATION")):
        rid2 = rid if i == 0 else api.submit(a, draft(visibility="public", claim="another claim")).json()["report"]["id"]
        r = mod(api, m, rid2, status="VERIFIED", reason="ok", evidence=[EV], ai_verdict=v)
        assert r.status_code == 200 and r.json()["ai_verdict"] == v


def test_moderator_cannot_verify_own_report(api):
    m, m2 = api.user("mod", moderator=True), api.user("mod2", moderator=True)
    rid = api.submit(m, draft(visibility="public")).json()["report"]["id"]
    r = mod(api, m, rid, status="VERIFIED", reason="mine", evidence=[EV], ai_verdict="CONFIRMED_HALLUCINATION")
    assert r.status_code == 403 and r.json()["error"]["code"] == "self_verification"
    with api.session() as s:
        assert s.scalars(select(Report)).one().moderation == "PENDING"
        assert s.scalars(select(ReportTransition)).first() is None
    # other moves on an own report are still allowed
    assert mod(api, m, rid, status="REJECTED", reason="withdrawn by me").status_code == 200
    assert mod(api, m, rid, status="PENDING", reason="reopen").status_code == 200
    # another moderator can verify it
    r = mod(api, m2, rid, status="VERIFIED", reason="checked", evidence=[EV], ai_verdict="CONFIRMED_HALLUCINATION")
    assert r.status_code == 200 and r.json()["human_verified"] is True
