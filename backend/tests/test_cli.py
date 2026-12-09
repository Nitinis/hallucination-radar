import pytest
from sqlalchemy import select

from app import cli
from app.models import ApiKey, User, hash_api_key


def run(api, *args):
    return cli.main(list(args), database_url=api.url)


def test_create_user_and_issue_key_prints_once_and_stores_hash(api, capsys):
    assert run(api, "create-user", "--handle", "dana") == 0
    assert run(api, "create-user", "--handle", "root", "--moderator") == 0
    capsys.readouterr()
    assert run(api, "issue-key", "--handle", "dana", "--label", "laptop") == 0
    key = capsys.readouterr().out.strip().splitlines()[-1]
    assert key.startswith("halr_")
    with api.session() as s:
        user = s.scalars(select(User).where(User.handle == "dana")).one()
        row = s.scalars(select(ApiKey)).one()
        assert row.key_hash == hash_api_key(key) and row.user_id == user.id and not user.is_moderator
        assert s.scalars(select(User).where(User.handle == "root")).one().is_moderator
    assert api.client.get("/v1/reports", headers=api.h(key)).status_code == 200


def test_cli_errors(api):
    assert run(api, "issue-key", "--handle", "ghost") == 1
    assert run(api, "create-user", "--handle", "dana") == 0
    assert run(api, "create-user", "--handle", "dana") == 1
    with pytest.raises(SystemExit):
        run(api, "create-user", "--handle", "bad handle!")


def test_cli_without_migrations_fails_cleanly(tmp_path, capsys):
    url = f"sqlite:///{(tmp_path / 'empty.db').as_posix()}"
    assert cli.main(["create-user", "--handle", "x"], database_url=url) == 2
    assert "alembic upgrade head" in capsys.readouterr().err
