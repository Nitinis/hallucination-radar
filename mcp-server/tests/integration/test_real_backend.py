"""Integration: the MCP server (in-memory SDK client) against a REAL local backend.

Starts `uvicorn app.main:create_app --factory` on 127.0.0.1 with a temp SQLite file, users and keys made with
`python -m app.cli`. If anything cannot start, every test here is SKIPPED with the reason.
"""
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import httpx2
import pytest
from mcp import Client
from mcp.types import ElicitResult

from halradar_mcp.config import Config
from halradar_mcp.server import create_server

pytestmark = [pytest.mark.anyio, pytest.mark.integration]

ROOT = Path(__file__).resolve().parents[3]          # hallucination-radar/
BACKEND = ROOT / "backend"
AWS = "AKIA" + "IOSFODNN7EXAMPLE"                   # fake, built by concatenation
EV = {"url": "https://docs.python-requests.org/en/latest/", "kind": "docs"}


@pytest.fixture
def anyio_backend():
    return "asyncio"


def _run(args, env, cwd=BACKEND):
    return subprocess.run([sys.executable, *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=60)


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    import os
    tmp = tmp_path_factory.mktemp("radar")
    db = tmp / "it.db"
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{db.as_posix()}",
           "PYTHONPATH": str(ROOT / "redactor" / "src") + os.pathsep + str(BACKEND)}
    env.pop("YUGABYTE_TEST_DATABASE_URL", None)
    proc = None
    try:
        try:
            from alembic import command
            from alembic.config import Config as AlembicConfig
            cfg = AlembicConfig(str(BACKEND / "alembic.ini"))
            cfg.set_main_option("script_location", str(ROOT / "database" / "migrations"))
            cfg.set_main_option("sqlalchemy.url", env["DATABASE_URL"])
            command.upgrade(cfg, "head")
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"integration backend could not start: migrations failed ({type(exc).__name__})")
        keys, key_ids = {}, {}
        for handle, mod in (("alice", False), ("bob", False), ("agent", False), ("mod1", True), ("mod2", True)):
            r = _run(["-m", "app.cli", "create-user", "--handle", handle] + (["--moderator"] if mod else []), env)
            r2 = _run(["-m", "app.cli", "issue-key", "--handle", handle], env) if r.returncode == 0 else r
            m = re.search(r"^(halr_\S+)$", r2.stdout, re.M)
            kid = re.search(r"key id[^:]*:\s*(\S+)", r2.stdout)
            if r.returncode != 0 or r2.returncode != 0 or not m:
                pytest.skip(f"integration backend could not start: CLI failed for {handle} (rc {r.returncode}/{r2.returncode})")
            keys[handle], key_ids[handle] = m.group(1), kid.group(1) if kid else None
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:create_app", "--factory",
                                 "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
                                cwd=BACKEND, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        url = f"http://127.0.0.1:{port}"
        for _ in range(60):
            if proc.poll() is not None:
                pytest.skip(f"integration backend could not start: uvicorn exited with {proc.returncode}")
            try:
                if urllib.request.urlopen(url + "/healthz", timeout=1).status == 200:
                    break
            except OSError:
                time.sleep(0.5)
        else:
            pytest.skip("integration backend could not start: /healthz did not answer in 30 s")
        yield {"url": url, "keys": keys, "key_ids": key_ids, "env": env}
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(10)
            except subprocess.TimeoutExpired:
                proc.kill()


async def accept(context, params):
    return ElicitResult(action="accept", content={"send": True})


def mcp_client(world, who):
    server = create_server(Config(api_key=world["keys"][who], api_url=world["url"]))
    return Client(server, elicitation_callback=accept)


async def report(world, who, claim, **kw):
    async with mcp_client(world, who) as c:
        pv = await c.call_tool("preview_report", {"claim": claim, "summary": "Checked against the docs.", "library": "requests",
                                                   "library_version": "2.31", "language": "python", **kw})
        assert not pv.is_error, pv
        pv = pv.structured_content
        res = await c.call_tool("submit_report", {"preview_id": pv["preview_id"], "payload_hash": pv["payload_hash"], "user_confirmed": True})
        assert not res.is_error, res
        return pv, res.structured_content


def moderate(world, who, rid, **body):
    with httpx2.Client(base_url=world["url"]) as h:
        return h.post(f"/v1/reports/{rid}/moderation", json=body, headers={"Authorization": "Bearer " + world["keys"][who]})


CLAIM = "requests.get accepts a retries argument"
state: dict = {}


async def test_preview_redacts_then_submit_then_duplicate(world):
    pv, res = await report(world, "alice", CLAIM + " " + AWS, visibility="public", ai_verdict="POTENTIAL_HALLUCINATION", evidence=[EV])
    assert AWS not in str(pv["payload"]) and pv["redactions"]["total"] >= 1
    assert res["moderation_status"] == "PENDING" and res["duplicate"] is False and res["consent"] == "elicited"
    _, dup = await report(world, "alice", CLAIM + " " + AWS, visibility="public", ai_verdict="POTENTIAL_HALLUCINATION")
    assert dup["duplicate"] is True and dup["report_id"] == res["report_id"]
    state["pending_id"] = res["report_id"]


async def test_bob_sees_it_in_search_and_check_claim_gives_potential_only(world):
    async with mcp_client(world, "bob") as c:
        sc = (await c.call_tool("search_reports", {"library": "requests"})).structured_content
        assert state["pending_id"] in [i["id"] for i in sc["items"]]
        got = (await c.call_tool("check_claim", {"claim": CLAIM + " " + AWS, "library": "requests", "library_version": "2.31"})).structured_content
    assert got["status"] == "POTENTIAL_HALLUCINATION" and got["reason_code"] == "community_match"
    assert got["matches"][0]["human_verified"] is False


async def test_moderator_rules_and_confirmed_only_after_verification(world):
    _, res = await report(world, "mod1", "pandas.DataFrame.ix still works", visibility="public")
    own = res["report_id"]
    r = moderate(world, "mod1", own, status="VERIFIED", reason="mine", evidence=[EV], ai_verdict="CONFIRMED_HALLUCINATION")
    assert r.status_code == 403 and r.json()["error"]["code"] == "self_verification"
    r = moderate(world, "mod2", own, status="VERIFIED", reason="no verdict", evidence=[EV])
    assert r.status_code == 422 and r.json()["error"]["code"] == "verdict_required"
    r = moderate(world, "mod2", state["pending_id"], status="VERIFIED", reason="checked the docs", evidence=[EV],
                 ai_verdict="CONFIRMED_HALLUCINATION")
    assert r.status_code == 200 and r.json()["human_verified"] is True
    async with mcp_client(world, "bob") as c:
        exact = (await c.call_tool("check_claim", {"claim": CLAIM + " " + AWS, "library": "requests", "library_version": "2.31"})).structured_content
        similar = (await c.call_tool("check_claim", {"claim": CLAIM + " " + AWS + " too", "library": "requests", "library_version": "2.31"})).structured_content
        other_ver = (await c.call_tool("check_claim", {"claim": CLAIM + " " + AWS, "library": "requests", "library_version": "3.0"})).structured_content
        no_lib = (await c.call_tool("check_claim", {"claim": CLAIM + " " + AWS})).structured_content
    assert (exact["status"], exact["reason_code"]) == ("CONFIRMED_HALLUCINATION", "verified_exact_confirmed")
    assert similar["status"] == "POTENTIAL_HALLUCINATION"
    assert (other_ver["status"], other_ver["reason_code"]) == ("POTENTIAL_HALLUCINATION", "community_match_scope_differs")
    assert no_lib["status"] != "CONFIRMED_HALLUCINATION"


async def test_private_report_of_bob_is_hidden_from_a_moderator_key_in_the_mcp_server(world):
    _, res = await report(world, "bob", "secret private claim about foo", visibility="private")
    async with mcp_client(world, "mod2") as c:
        got = await c.call_tool("get_report_details", {"report_id": res["report_id"]})
        found = (await c.call_tool("search_reports", {"query": "secret private claim"})).structured_content
    assert got.is_error and "not found, or not visible" in str(got.content[0].text)
    assert found["items"] == []


async def test_get_report_details_and_status_fields(world):
    async with mcp_client(world, "agent") as c:
        sc = (await c.call_tool("get_report_details", {"report_id": state["pending_id"]})).structured_content
    r = sc["report"]
    assert r["moderation_status"] == "VERIFIED" and r["human_verified"] is True and r["ai_verdict"] == "CONFIRMED_HALLUCINATION"
    assert AWS not in str(r) and r["untrusted"]["evidence"][0]["checked"] is False


async def test_other_secret_kinds_are_redacted_in_every_field_by_the_real_backend(world):
    gh = "ghp_" + "Z" * 36
    pw = "pass" + "word=hunter2hunter2"
    async with mcp_client(world, "alice") as c:
        res = await c.call_tool("preview_report", {
            "claim": f"deploy uses {gh} now", "summary": f"config has {pw} inside", "wrong_fact": gh, "correct_fact": pw,
            "library": "fooredact", "evidence": [{"url": "https://docs.example.org/a?token=" + gh, "note": "see " + pw}]})
    assert not res.is_error, res
    blob = str(res.structured_content["payload"])
    assert gh not in blob and "hunter2hunter2" not in blob and res.structured_content["redactions"]["total"] >= 5


async def test_withdrawn_report_is_gone_for_everyone_through_the_mcp_server(world):
    _, res = await report(world, "alice", "withdraw me claim about zzlib", visibility="public", library="zzlib")
    rid = res["report_id"]
    with httpx2.Client(base_url=world["url"]) as h:
        assert h.delete(f"/v1/reports/{rid}", headers={"Authorization": "Bearer " + world["keys"]["alice"]}).status_code == 200
    for who in ("alice", "bob", "mod2"):
        async with mcp_client(world, who) as c:
            got = await c.call_tool("get_report_details", {"report_id": rid})
            found = (await c.call_tool("search_reports", {"library": "zzlib"})).structured_content
            chk = (await c.call_tool("check_claim", {"claim": "withdraw me claim about zzlib", "library": "zzlib"})).structured_content
        assert got.is_error and "not found, or not visible" in got.content[0].text
        assert found["items"] == [] and chk["matches"] == []


async def test_rejected_report_is_hidden_from_others_and_never_counts(world):
    _, res = await report(world, "alice", "rejected claim about yylib", visibility="public", library="yylib",
                          ai_verdict="POTENTIAL_HALLUCINATION")
    rid = res["report_id"]
    r = moderate(world, "mod2", rid, status="REJECTED", reason="spam")
    assert r.status_code == 200
    async with mcp_client(world, "bob") as c:
        got = await c.call_tool("get_report_details", {"report_id": rid})
        chk = (await c.call_tool("check_claim", {"claim": "rejected claim about yylib", "library": "yylib"})).structured_content
    assert got.is_error and chk["status"] == "INSUFFICIENT_EVIDENCE" and chk["matches"] == []
    async with mcp_client(world, "mod2") as c:  # the backend lets a moderator key read it; the MCP layer must not show it
        got = await c.call_tool("get_report_details", {"report_id": rid})
    assert got.is_error


async def test_revoked_key_is_mapped_to_401_message(world):
    r = _run(["-m", "app.cli", "revoke-key", "--key-id", world["key_ids"]["agent"]], world["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    async with mcp_client(world, "agent") as c:
        res = await c.call_tool("search_reports", {})
    assert res.is_error and "API key rejected" in res.content[0].text and world["keys"]["agent"] not in res.content[0].text
