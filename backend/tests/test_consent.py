from datetime import timedelta

from sqlalchemy import select

from app.models import ConsentToken, Report, hash_api_key, utcnow

from .conftest import draft

AWS = "AK" + "IA" + "ABCDEFGHIJKLMNOP"
GH = "gh" + "p_" + "A" * 36
PW = "supersecret" + "99"


def _post(api, key, token, payload):
    return api.client.post("/v1/reports", headers=api.h(key), json={"consent_token": token, "payload": payload})


def test_preview_redacts_every_free_text_field_and_hides_values(api):
    key = api.user("alice")
    d = draft(claim=f"key {AWS} works", wrong_fact=f"token {GH}", correct_fact="mail bob@example.com",
              summary="DB_PASSWORD=" + "hunter2hunter2", library="lib " + AWS, tool_name="t " + AWS,
              model_name="m " + AWS, language="py " + AWS, library_version="1 " + AWS,
              evidence=[{"url": "https://docs.example.org/x?k=" + AWS, "kind": "docs", "note": "n " + GH}])
    r = api.preview(key, d)
    assert r.status_code == 200
    body = r.json()
    for secret in (AWS, GH, "hunter2hunter2", "bob@example.com"):
        assert secret not in r.text
    assert "[REDACTED:aws_access_key_id]" in body["payload"]["claim"]
    assert body["redactions"]["total"] >= 9
    assert body["redactions"]["by_type"]["aws_access_key_id"] >= 1
    assert len(body["payload_hash"]) == 64 and body["consent_token"].startswith("halc_")
    assert set(body["redactions"]) == {"total", "by_type"}


def test_token_is_stored_hashed(api):
    key = api.user("alice")
    body = api.preview(key, draft()).json()
    with api.session() as s:
        row = s.scalars(select(ConsentToken)).one()
        assert row.token_hash == hash_api_key(body["consent_token"])
        assert row.payload_hash == body["payload_hash"]


def test_submit_stores_redacted_data_only(api):
    key = api.user("alice")
    resp = api.submit(key, draft(summary="password=" + PW))
    assert resp.status_code == 201 and PW not in resp.text
    with api.session() as s:
        stored = s.scalars(select(Report)).one()
        assert PW not in stored.summary and stored.redaction_count == 1


def test_submit_redacts_again_before_storing(api):
    key = api.user("alice")
    d = draft(summary="password=" + PW)
    token = api.preview(key, d).json()
    assert _post(api, key, token["consent_token"], d).status_code == 201   # unredacted payload sent
    with api.session() as s:
        assert PW not in s.scalars(select(Report)).one().summary


def test_missing_token(api):
    key = api.user("alice")
    r = api.client.post("/v1/reports", headers=api.h(key), json={"payload": draft()})
    assert r.status_code == 403 and r.json()["error"]["code"] == "consent_required"


def test_unknown_token(api):
    key = api.user("alice")
    r = _post(api, key, "halc_nope", draft())
    assert r.status_code == 403 and r.json()["error"]["code"] == "consent_invalid"


def test_expired_token(api):
    key = api.user("alice")
    b = api.preview(key, draft()).json()
    with api.session() as s:
        s.scalars(select(ConsentToken)).one().expires_at = utcnow() - timedelta(seconds=1)
        s.commit()
    r = _post(api, key, b["consent_token"], b["payload"])
    assert r.status_code == 403 and r.json()["error"]["code"] == "consent_expired"


def test_reused_token(api):
    key = api.user("alice")
    b = api.preview(key, draft()).json()
    assert _post(api, key, b["consent_token"], b["payload"]).status_code == 201
    r = _post(api, key, b["consent_token"], b["payload"])
    assert r.status_code == 403 and r.json()["error"]["code"] == "consent_used"


def test_payload_mismatch_rejected_and_burns_token(api):
    key = api.user("alice")
    b = api.preview(key, draft()).json()
    r = _post(api, key, b["consent_token"], {**b["payload"], "summary": "something else"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "consent_mismatch"
    r = _post(api, key, b["consent_token"], b["payload"])
    assert r.status_code == 403 and r.json()["error"]["code"] == "consent_used"
    with api.session() as s:
        assert s.scalars(select(Report)).first() is None


def test_token_of_another_user_rejected(api):
    a, other = api.user("alice"), api.user("bob")
    b = api.preview(a, draft()).json()
    r = _post(api, other, b["consent_token"], b["payload"])
    assert r.status_code == 403 and r.json()["error"]["code"] == "consent_invalid"


def test_no_transcript_or_unknown_field_accepted(api):
    key = api.user("alice")
    for field in ("transcript", "conversation", "messages", "full_text"):
        r = api.preview(key, draft(**{field: "user: hi\nassistant: hello"}))
        assert r.status_code == 422 and "hello" not in r.text
    r = api.client.post("/v1/reports", headers=api.h(key), json={"consent_token": "x", "payload": draft(), "extra": 1})
    assert r.status_code == 422


def test_summary_cap_4kb_in_bytes(api):
    key = api.user("alice")
    assert api.preview(key, draft(summary="a" * 4096)).status_code == 200
    assert api.preview(key, draft(summary="a" * 4097)).status_code == 422
    assert api.preview(key, draft(summary="é" * 2049)).status_code == 422  # 4098 bytes


def test_payload_too_long_after_redaction_is_rejected(api):
    key = api.user("alice")
    summary = " ".join(["a@bb.cc"] * 560)[:4096]   # each email becomes a longer tag
    r = api.preview(key, draft(summary=summary))
    assert r.status_code == 422 and r.json()["error"]["code"] == "redacted_payload_invalid"


def test_evidence_must_be_https(api):
    key = api.user("alice")
    for url in ("http://x.org/a", "ftp://x.org/a", "javascript:alert(1)", "https://user:pw@x.org/a", "https:///nohost"):
        assert api.preview(key, draft(evidence=[{"url": url}])).status_code == 422, url


def test_ai_verdict_confirmed_not_allowed_on_submit(api):
    key = api.user("alice")
    assert api.preview(key, draft(ai_verdict="CONFIRMED_HALLUCINATION")).status_code == 422


def test_ai_confidence_range_and_label(api):
    key = api.user("alice")
    assert api.preview(key, draft(ai_confidence=1.2)).status_code == 422
    assert api.preview(key, draft(ai_confidence=-0.1)).status_code == 422
    rep = api.submit(key, draft(ai_confidence=0.7, ai_verdict="POTENTIAL_HALLUCINATION")).json()["report"]
    assert rep["ai_confidence"] == 0.7 and rep["ai_confidence_label"] == "AI-estimated, not proof"
    assert rep["moderation_status"] == "PENDING" and rep["human_verified"] is False
    assert rep["ai_verdict"] == "POTENTIAL_HALLUCINATION"
