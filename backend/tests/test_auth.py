from datetime import datetime, timezone

from sqlalchemy import select

from app.models import ApiKey, User, hash_api_key

from .conftest import draft


def test_no_key_bad_key_wrong_scheme(api):
    for headers in ({}, {"Authorization": "Bearer nope"}, {"Authorization": "Basic abc"}, {"Authorization": "Bearer "}):
        r = api.client.post("/v1/reports", json={"payload": draft()}, headers=headers)
        assert r.status_code == 401
        assert r.json()["error"]["code"] == "unauthorized"
    assert api.client.get("/v1/reports").status_code == 401
    assert api.client.post("/v1/consent/preview", json={"draft": draft()}).status_code == 401


def test_no_auth_even_with_token_shape(api):
    """Auth is checked before the body, so an unauthenticated call never reaches submit."""
    r = api.client.post("/v1/reports", json={"consent_token": "halc_x", "payload": draft()})
    assert r.status_code == 401


def test_valid_key_works_and_keys_are_stored_hashed(api):
    key = api.user("alice")
    assert api.client.get("/v1/reports", headers=api.h(key)).status_code == 200
    with api.session() as s:
        row = s.scalars(select(ApiKey)).one()
        assert row.key_hash == hash_api_key(key) and key not in row.key_hash
        assert row.last_used_at is not None


def test_revoked_key_rejected(api):
    key = api.user("alice")
    with api.session() as s:
        s.scalars(select(ApiKey)).one().revoked_at = datetime.now(timezone.utc)
        s.commit()
    assert api.client.get("/v1/reports", headers=api.h(key)).status_code == 401


def test_disabled_user_rejected(api):
    key = api.user("alice", disabled=True)
    assert api.client.get("/v1/reports", headers=api.h(key)).status_code == 401


def test_same_error_for_every_auth_failure(api):
    good = api.user("alice", disabled=True)
    a = api.client.get("/v1/reports", headers=api.h(good)).json()
    b = api.client.get("/v1/reports", headers=api.h("halr_unknown")).json()
    assert a == b


def test_moderator_flag_comes_from_db_only(api):
    key = api.user("alice")
    r = api.submit(key, draft()).json()["report"]
    body = {"status": "POTENTIAL", "reason": "x"}
    resp = api.client.post(f"/v1/reports/{r['id']}/moderation", json={**body, "is_moderator": True}, headers=api.h(key))
    assert resp.status_code == 403
    resp = api.client.post(f"/v1/reports/{r['id']}/moderation", json=body,
                           headers={**api.h(key), "X-Moderator": "1"})
    assert resp.status_code == 403
    with api.session() as s:
        assert s.scalars(select(User)).one().is_moderator is False
