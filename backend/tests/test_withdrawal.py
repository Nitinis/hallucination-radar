"""Withdrawal overwrites content in place and hides the report everywhere."""
from sqlalchemy import select

from app.models import ConsentToken, Report, ReportEvidence, ReportTransition

from .conftest import draft

EV = {"url": "https://docs.example.org/changelog", "kind": "changelog"}
UNIQUE = "zebracorn-quux-claim"


def _make(api):
    a, b, m = api.user("alice"), api.user("bob"), api.user("mod", moderator=True)
    d = draft(claim=f"{UNIQUE} exists", summary=f"summary about {UNIQUE}", wrong_fact=f"wrong {UNIQUE}",
              correct_fact=f"right {UNIQUE}", library="zebralib", language="python", library_version="9.9",
              tool_name="tool", model_name="model", visibility="public", evidence=[EV])
    rid = api.submit(a, d).json()["report"]["id"]
    api.client.post(f"/v1/reports/{rid}/moderation", json={"status": "POTENTIAL", "reason": f"saw {UNIQUE}"},
                    headers=api.h(m))
    return a, b, m, rid


def test_withdrawn_content_is_overwritten_in_the_database(api):
    a, b, m, rid = _make(api)
    assert api.client.delete(f"/v1/reports/{rid}", headers=api.h(a)).status_code == 200
    with api.session() as s:
        r = s.get(Report, rid)
        assert r.withdrawn_at is not None
        assert r.claim == r.summary == "[withdrawn]"
        for f in ("wrong_fact", "correct_fact", "library", "language", "library_version", "tool_name",
                  "model_name", "payload_hash", "fingerprint", "dedup_key", "meko_memory_id"):
            assert getattr(r, f) is None, f
        assert s.scalars(select(ReportEvidence).where(ReportEvidence.report_id == rid)).first() is None
        assert all(t.reason is None for t in s.scalars(select(ReportTransition)))
        assert s.scalars(select(ConsentToken)).first() is None      # preview token of this payload
        assert UNIQUE not in repr([r.__dict__])


def test_withdrawn_is_gone_from_every_read_for_everyone(api):
    a, b, m, rid = _make(api)
    api.client.delete(f"/v1/reports/{rid}", headers=api.h(a))
    for who in (a, b, m):
        assert api.client.get(f"/v1/reports/{rid}", headers=api.h(who)).status_code == 404
        assert api.client.get(f"/v1/reports/{rid}/transitions", headers=api.h(who)).status_code == 404
        listing = api.client.get("/v1/reports", headers=api.h(who)).json()
        assert listing["total"] == 0
        for params in ({"q": UNIQUE}, {"library": "zebralib"}, {"moderation_status": "POTENTIAL"}):
            assert api.client.get("/v1/reports", params=params, headers=api.h(who)).json()["total"] == 0
    assert api.client.get("/v1/reports/mine", headers=api.h(a)).json()["total"] == 0


def test_withdraw_access_control_and_idempotence(api):
    a, b, m, rid = _make(api)
    for who in (b, m):
        assert api.client.delete(f"/v1/reports/{rid}", headers=api.h(who)).status_code == 404
    assert api.client.get(f"/v1/reports/{rid}", headers=api.h(b)).status_code == 200   # still there
    assert api.client.delete(f"/v1/reports/{rid}", headers=api.h("halr_bad")).status_code == 401
    first = api.client.delete(f"/v1/reports/{rid}", headers=api.h(a))
    again = api.client.delete(f"/v1/reports/{rid}", headers=api.h(a))
    assert first.status_code == again.status_code == 200
    assert again.json()["claim"] == "[withdrawn]" and again.json()["evidence"] == []
    assert UNIQUE not in first.text + again.text


def test_resubmitting_after_withdrawal_is_a_new_report(api):
    a, b, m, rid = _make(api)
    api.client.delete(f"/v1/reports/{rid}", headers=api.h(a))
    d = draft(claim=f"{UNIQUE} exists", library="zebralib", library_version="9.9", visibility="public")
    r = api.submit(b, d)
    assert r.status_code == 201 and r.json()["report"]["id"] != rid


def test_moderator_cannot_act_on_withdrawn(api):
    a, b, m, rid = _make(api)
    api.client.delete(f"/v1/reports/{rid}", headers=api.h(a))
    r = api.client.post(f"/v1/reports/{rid}/moderation", json={"status": "VERIFIED", "reason": "x", "evidence": [EV]},
                        headers=api.h(m))
    assert r.status_code == 409
