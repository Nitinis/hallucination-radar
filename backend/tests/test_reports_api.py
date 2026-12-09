import json

from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import Settings
from app.main import create_app
from app.models import Report
from app.services.dedup import fingerprint

from .conftest import Api, alembic_config, draft


def test_submit_get_mine_withdraw(api):
    key = api.user("alice")
    resp = api.submit(key, draft(visibility="private"))
    assert resp.status_code == 201
    body = resp.json()
    assert body["duplicate"] is False
    rep = body["report"]
    assert rep["moderation_status"] == "PENDING" and rep["is_mine"] is True

    assert api.client.get(f"/v1/reports/{rep['id']}", headers=api.h(key)).json()["id"] == rep["id"]
    mine = api.client.get("/v1/reports/mine", headers=api.h(key)).json()
    assert mine["total"] == 1 and mine["items"][0]["id"] == rep["id"]

    w = api.client.delete(f"/v1/reports/{rep['id']}", headers=api.h(key))
    assert w.status_code == 200 and w.json()["withdrawn_at"] is not None
    assert api.client.get("/v1/reports/mine", headers=api.h(key)).json()["total"] == 0
    assert api.client.get("/v1/reports", headers=api.h(key)).json()["total"] == 0


def test_private_report_is_404_for_others_and_visible_to_moderator(api):
    a, b, m = api.user("alice"), api.user("bob"), api.user("mod", moderator=True)
    rid = api.submit(a, draft(visibility="private")).json()["report"]["id"]
    for path in (f"/v1/reports/{rid}", f"/v1/reports/{rid}/transitions"):
        r = api.client.get(path, headers=api.h(b))
        assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    missing = api.client.get("/v1/reports/does-not-exist", headers=api.h(b))
    assert missing.json() == api.client.get(f"/v1/reports/{rid}", headers=api.h(b)).json()
    assert api.client.get(f"/v1/reports/{rid}", headers=api.h(m)).status_code == 200
    assert api.client.get(f"/v1/reports/{rid}", headers=api.h(a)).status_code == 200
    assert api.client.get("/v1/reports", headers=api.h(b)).json()["total"] == 0


def test_public_report_visible_to_others(api):
    a, b = api.user("alice"), api.user("bob")
    rid = api.submit(a, draft(visibility="public")).json()["report"]["id"]
    got = api.client.get(f"/v1/reports/{rid}", headers=api.h(b)).json()
    assert got["is_mine"] is False and got["human_verified"] is False
    assert "owner_id" not in got and "owner" not in got


def test_only_owner_can_withdraw(api):
    a, b, m = api.user("alice"), api.user("bob"), api.user("mod", moderator=True)
    rid = api.submit(a, draft(visibility="public")).json()["report"]["id"]
    for k in (b, m):
        assert api.client.delete(f"/v1/reports/{rid}", headers=api.h(k)).status_code == 404
    assert api.client.get(f"/v1/reports/{rid}", headers=api.h(b)).status_code == 200
    assert api.client.delete(f"/v1/reports/{rid}", headers=api.h(a)).status_code == 200
    assert api.client.get(f"/v1/reports/{rid}", headers=api.h(b)).status_code == 404


# ---- dedup ----

def test_duplicate_returns_existing_and_counts(api):
    a, b = api.user("alice"), api.user("bob")
    first = api.submit(a, draft(visibility="public")).json()
    again = api.submit(b, draft(claim="  REQUESTS.get_json()  returns parsed json!  ", library="Requests",
                                library_version="2.32.0 ", visibility="public"))
    assert again.status_code == 200
    j = again.json()
    assert j["duplicate"] is True and j["report"]["id"] == first["report"]["id"]
    assert j["report"]["duplicate_count"] == 1
    third = api.submit(a, draft(visibility="public")).json()
    assert third["duplicate"] and third["report"]["duplicate_count"] == 2
    with api.session() as s:
        assert len(s.scalars(select(Report)).all()) == 1


def test_different_version_or_claim_is_not_duplicate(api):
    a = api.user("alice")
    api.submit(a, draft())
    assert api.submit(a, draft(library_version="3.0")).json()["duplicate"] is False
    assert api.submit(a, draft(claim="something else entirely")).json()["duplicate"] is False


def test_private_report_of_other_user_does_not_dedupe(api):
    a, b = api.user("alice"), api.user("bob")
    api.submit(a, draft(visibility="private"))
    r = api.submit(b, draft(visibility="private"))
    assert r.status_code == 201 and r.json()["duplicate"] is False


def test_rejected_and_withdrawn_do_not_dedupe(api):
    a, m = api.user("alice"), api.user("mod", moderator=True)
    rid = api.submit(a, draft(visibility="public")).json()["report"]["id"]
    api.client.post(f"/v1/reports/{rid}/moderation", json={"status": "REJECTED", "reason": "wrong"}, headers=api.h(m))
    second = api.submit(a, draft(visibility="public")).json()
    assert second["duplicate"] is False and second["report"]["id"] != rid
    api.client.delete(f"/v1/reports/{second['report']['id']}", headers=api.h(a))
    assert api.submit(a, draft(visibility="public")).json()["duplicate"] is False


def test_fingerprint_normalisation():
    base = fingerprint("Requests", "2.32", "Foo.bar() exists!")
    assert base == fingerprint(" requests ", "2.32", "foo bar   EXISTS")
    assert base != fingerprint("requests", "2.33", "foo bar exists")


# ---- search ----

def _seed(api):
    a = api.user("alice")
    items = [
        draft(claim="requests.get_json() exists", library="requests", language="python",
              library_version="2.32.0", visibility="public", ai_verdict="POTENTIAL_HALLUCINATION"),
        draft(claim="express.fly() exists", library="express", language="javascript",
              library_version="4.18.0", visibility="public"),
        draft(claim="numpy.magic() exists", library="numpy", language="python",
              library_version="2.0.0", visibility="private"),
        draft(claim="100% sure_thing", library="requests", language="python",
              library_version="2.31.0", visibility="public"),
    ]
    for it in items:
        assert api.submit(a, it).status_code == 201
    return a


def test_search_filters(api):
    a = _seed(api)
    b = api.user("bob")

    def ids(params, key=b):
        r = api.client.get("/v1/reports", params=params, headers=api.h(key))
        assert r.status_code == 200, r.text
        return {i["claim"] for i in r.json()["items"]}

    assert len(ids({})) == 3                                  # bob: public only
    assert len(ids({}, a)) == 4                               # alice: public + own private
    assert ids({"library": "REQUESTS"}) == {"requests.get_json() exists", "100% sure_thing"}
    assert ids({"language": "javascript"}) == {"express.fly() exists"}
    assert ids({"version": "2.31.0"}) == {"100% sure_thing"}
    assert ids({"ai_verdict": "POTENTIAL_HALLUCINATION"}) == {"requests.get_json() exists"}
    assert len(ids({"moderation_status": "PENDING"})) == 3
    assert ids({"moderation_status": "VERIFIED"}) == set()
    assert ids({"q": "GET_JSON"}) == {"requests.get_json() exists"}
    assert ids({"q": "fly"}) == {"express.fly() exists"}
    assert ids({"q": "100%"}) == {"100% sure_thing"}          # % is literal, not a wildcard
    assert ids({"q": "%"}) == {"100% sure_thing"}
    assert ids({"q": "e_t"}) == {"100% sure_thing"}
    assert ids({"q": "s_r"}) == set()                         # _ is literal too
    assert ids({"q": "magic"}) == set() and ids({"q": "magic"}, a) == {"numpy.magic() exists"}


def test_search_never_leaks_private_of_others_even_via_filters(api):
    _seed(api)
    b = api.user("bob")
    r = api.client.get("/v1/reports", params={"library": "numpy", "q": "magic"}, headers=api.h(b))
    assert r.json()["total"] == 0


def test_pagination_and_max_page_size(api):
    a = api.user("alice")
    for i in range(5):
        api.submit(a, draft(claim=f"claim number {i}"))
    r = api.client.get("/v1/reports", params={"limit": 2, "offset": 1}, headers=api.h(a)).json()
    assert r["total"] == 5 and len(r["items"]) == 2 and (r["limit"], r["offset"]) == (2, 1)
    for bad in ({"limit": 51}, {"limit": 0}, {"offset": -1}, {"moderation_status": "bogus"}):
        assert api.client.get("/v1/reports", params=bad, headers=api.h(a)).status_code == 422


# ---- errors, limits ----

def test_error_shape_has_no_internals(api):
    key = api.user("alice")
    cases = [
        api.client.get("/nope"),
        api.client.get("/v1/reports/x", headers=api.h("halr_bad")),
        api.preview(key, {"claim": "x"}),
        api.client.post("/v1/consent/preview", content="{not json",
                        headers={**api.h(key), "content-type": "application/json"}),
        api.client.put("/v1/reports"),
    ]
    for r in cases:
        assert r.status_code in (401, 404, 405, 422)
        body = r.json()
        assert list(body) == ["error"] and {"code", "message"} <= set(body["error"])
        low = r.text.lower()
        assert "traceback" not in low and "sqlalchemy" not in low and 'file "' not in low


def test_validation_error_does_not_echo_value(api):
    key = api.user("alice")
    r = api.preview(key, draft(summary="x", transcript="TOPSECRET" + "VALUE"))
    assert r.status_code == 422 and "TOPSECRETVALUE" not in r.text


def test_unhandled_error_is_generic(api, monkeypatch):
    import app.api.routes.reports as routes

    key = api.user("alice")

    def boom(*a, **k):
        raise RuntimeError("SELECT * FROM users secret-detail")
    monkeypatch.setattr(routes.reports, "search", boom)
    with TestClient(api.app, raise_server_exceptions=False) as c:
        r = c.get("/v1/reports", headers=api.h(key))
    assert r.status_code == 500 and r.json()["error"]["code"] == "internal_error"
    assert "SELECT" not in r.text and "secret-detail" not in r.text


def test_body_size_limit(api):
    key = api.user("alice")
    hdr = {**api.h(key), "content-type": "application/json"}
    big = json.dumps({"draft": draft(summary="a" * 4000), "pad": "p" * 40_000})
    r = api.client.post("/v1/consent/preview", content=big, headers=hdr)
    assert r.status_code == 413 and r.json()["error"]["code"] == "payload_too_large"

    def chunks():  # no Content-Length: chunked body
        for _ in range(10):
            yield b"x" * 5000
    assert api.client.post("/v1/consent/preview", content=chunks(), headers=hdr).status_code == 413


def test_rate_limit_preview_and_submit(tmp_path):
    url = f"sqlite:///{(tmp_path / 'rl.db').as_posix()}"
    command.upgrade(alembic_config(url), "head")
    app = create_app(Settings(database_url=url, preview_rate_per_min=2, submit_rate_per_min=1))
    with TestClient(app) as c:
        rl = Api(c, url, app)
        key = rl.user("alice")
        assert rl.preview(key, draft()).status_code == 200
        assert rl.preview(key, draft()).status_code == 200
        r = rl.preview(key, draft())
        assert r.status_code == 429 and r.json()["error"]["code"] == "rate_limited" and "retry-after" in r.headers
        assert rl.preview(rl.user("bob"), draft()).status_code == 200      # limits are per user
        body = {"consent_token": "halc_x", "payload": draft()}
        assert c.post("/v1/reports", json=body, headers=rl.h(key)).status_code == 403
        assert c.post("/v1/reports", json=body, headers=rl.h(key)).status_code == 429


def test_docs_disabled_by_default(api):
    assert api.client.get("/docs").status_code == 404
    assert api.client.get("/openapi.json").status_code == 404
    assert api.client.get("/healthz").json() == {"status": "ok"}
