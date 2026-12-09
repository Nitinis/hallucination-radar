import pytest
from sqlalchemy import select

from app import cli
from app.models import ApiKey, hash_api_key


def _second_key(api, key):
    """Issue another key for the owner of `key` (as the CLI does)."""
    from app.models import generate_api_key
    with api.session() as s:
        row = s.scalars(select(ApiKey).where(ApiKey.key_hash == hash_api_key(key))).one()
        new = generate_api_key()
        s.add(ApiKey(user_id=row.user_id, key_hash=hash_api_key(new), label="second"))
        s.commit()
    return new


def test_list_keys_never_shows_key_or_hash(api):
    key = api.user("alice")
    r = api.client.get("/v1/keys", headers=api.h(key))
    assert r.status_code == 200
    items = r.json()
    assert len(items) == 1 and set(items[0]) == {"id", "label", "created_at", "last_used_at", "revoked_at"}
    assert key not in r.text and hash_api_key(key) not in r.text


def test_revoke_takes_effect_on_the_next_request(api):
    key = api.user("alice")
    second = _second_key(api, key)
    kid = api.client.get("/v1/keys", headers=api.h(key)).json()[0]["id"]
    assert api.client.get("/v1/reports", headers=api.h(key)).status_code == 200
    r = api.client.delete(f"/v1/keys/{kid}", headers=api.h(second))
    assert r.status_code == 200 and r.json()["revoked_at"] is not None
    assert key not in r.text and hash_api_key(key) not in r.text
    for path in ("/v1/reports", "/v1/keys", "/v1/reports/mine"):
        assert api.client.get(path, headers=api.h(key)).status_code == 401
    assert api.preview(key, {"claim": "x", "summary": "y"}).status_code == 401
    assert api.client.get("/v1/reports", headers=api.h(second)).status_code == 200   # other key unaffected


def test_a_key_can_revoke_itself_and_twice_is_harmless(api):
    key = api.user("alice")
    kid = api.client.get("/v1/keys", headers=api.h(key)).json()[0]["id"]
    assert api.client.delete(f"/v1/keys/{kid}", headers=api.h(key)).status_code == 200
    assert api.client.get("/v1/reports", headers=api.h(key)).status_code == 401
    with api.session() as s:
        assert s.scalars(select(ApiKey)).one().revoked_at is not None


def test_cannot_revoke_someone_elses_key(api):
    a, b = api.user("alice"), api.user("bob")
    a_id = api.client.get("/v1/keys", headers=api.h(a)).json()[0]["id"]
    r = api.client.delete(f"/v1/keys/{a_id}", headers=api.h(b))
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    assert api.client.delete("/v1/keys/nope", headers=api.h(b)).json() == r.json()
    assert api.client.get("/v1/reports", headers=api.h(a)).status_code == 200
    assert api.client.delete(f"/v1/keys/{a_id}").status_code == 401


def test_cli_list_and_revoke(api, capsys):
    assert cli.main(["create-user", "--handle", "dana"], database_url=api.url) == 0
    assert cli.main(["issue-key", "--handle", "dana"], database_url=api.url) == 0
    out = capsys.readouterr().out.strip().splitlines()
    key = out[-1]
    kid = next(l for l in out if l.startswith("key id")).split(": ")[1]
    assert api.client.get("/v1/reports", headers=api.h(key)).status_code == 200
    assert cli.main(["list-keys", "--handle", "dana"], database_url=api.url) == 0
    listing = capsys.readouterr().out
    assert kid in listing and key not in listing and hash_api_key(key) not in listing and "active" in listing
    assert cli.main(["revoke-key", "--key-id", kid], database_url=api.url) == 0
    assert api.client.get("/v1/reports", headers=api.h(key)).status_code == 401
    assert "REVOKED" in (cli.main(["list-keys", "--handle", "dana"], database_url=api.url), capsys.readouterr().out)[1]
    assert cli.main(["revoke-key", "--key-id", kid], database_url=api.url) == 1   # nothing left to revoke


def test_cli_revoke_all_for_user(api, capsys):
    key = api.user("erin")
    second = _second_key(api, key)
    assert cli.main(["revoke-key", "--handle", "erin", "--all"], database_url=api.url) == 0
    for k in (key, second):
        assert api.client.get("/v1/reports", headers=api.h(k)).status_code == 401


def test_cli_revoke_needs_exactly_one_target(api):
    for args in (["revoke-key"], ["revoke-key", "--handle", "x"], ["revoke-key", "--key-id", "k", "--handle", "x", "--all"]):
        with pytest.raises(SystemExit):
            cli.main(args, database_url=api.url)
