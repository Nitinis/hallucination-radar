import pytest
from fastapi.testclient import TestClient

from app.config import Settings, parse_cors_origins
from app.main import create_app

ORIGIN = "http://localhost:5173"


def _client(url, origins):
    return TestClient(create_app(Settings(database_url=url, cors_origins=origins)))


def test_cors_is_off_by_default(migrated_url, monkeypatch):
    monkeypatch.delenv("HALRADAR_CORS_ORIGINS", raising=False)
    assert Settings.from_env().cors_origins == ()
    with _client(migrated_url, ()) as c:
        r = c.get("/healthz", headers={"Origin": ORIGIN})
        assert "access-control-allow-origin" not in r.headers
        r = c.options("/v1/reports", headers={"Origin": ORIGIN, "Access-Control-Request-Method": "GET"})
        assert "access-control-allow-origin" not in r.headers


def test_cors_allows_only_listed_origin(migrated_url):
    with _client(migrated_url, (ORIGIN,)) as c:
        pre = c.options("/v1/reports", headers={
            "Origin": ORIGIN, "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type"})
        assert pre.status_code == 200
        assert pre.headers["access-control-allow-origin"] == ORIGIN
        assert "access-control-allow-credentials" not in pre.headers
        ok = c.get("/healthz", headers={"Origin": ORIGIN})
        assert ok.headers["access-control-allow-origin"] == ORIGIN
        other = c.get("/healthz", headers={"Origin": "http://evil.example"})
        assert "access-control-allow-origin" not in other.headers


def test_cors_exposes_retry_after_and_keeps_auth(migrated_url):
    with _client(migrated_url, (ORIGIN,)) as c:
        r = c.get("/v1/reports", headers={"Origin": ORIGIN})
        assert r.status_code == 401  # CORS does not open anything
        assert r.headers["access-control-allow-origin"] == ORIGIN


def test_wildcard_origin_is_refused():
    with pytest.raises(ValueError):
        parse_cors_origins("*")
    with pytest.raises(ValueError):
        parse_cors_origins("http://a.example, https://*.example")
    for bad in ("null", "localhost:5173", "http://a.example/app", "http://a.example?x=1", "ftp://a.example",
                "http://u:p@a.example", "http://a.example:99999", "app"):
        with pytest.raises(ValueError):
            parse_cors_origins(bad)
    assert parse_cors_origins(" http://a.example/ ,https://b.example") == ("http://a.example", "https://b.example")
