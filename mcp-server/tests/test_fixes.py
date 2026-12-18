"""Phase 4 fix round: one test per code fix (security and QA findings)."""
import io
import logging
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx2
import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters
from mcp.types import ElicitResult

from halradar_mcp.previews import MAX_PREVIEWS, PreviewStore
from halradar_mcp.server import _MaskFormatter
from halradar_mcp.textutil import clean
from halradar_mcp.views import item
from tests.conftest import FAKE_KEY, client_for, err, jresp, page, rep
from tests.test_tools import DRAFT, consent_backend, post_calls, preview, reports_handler, text_of

pytestmark = pytest.mark.anyio
SRC = Path(__file__).resolve().parents[1] / "src"
REDACTOR = Path(__file__).resolve().parents[2] / "redactor" / "src"


def submit_args(pv, **kw):
    return {"preview_id": pv["preview_id"], "payload_hash": pv["payload_hash"], "user_confirmed": True, **kw}


# ---- M1 / F1: without elicitation only private reports are sent ----
async def test_public_report_is_refused_when_the_client_cannot_ask():
    async with client_for(consent_backend()) as c:
        pv = await preview(c, visibility="public")
        res = await c.call_tool("submit_report", submit_args(pv))
    assert res.is_error and "Public reports need the client to ask the user" in text_of(res) and post_calls(c) == []


async def test_public_report_goes_out_when_the_client_can_ask():
    async def accept(context, params):
        return ElicitResult(action="accept", content={"send": True})
    async with client_for(consent_backend(), client_kw={"elicitation_callback": accept}) as c:
        pv = await preview(c, visibility="public")
        res = await c.call_tool("submit_report", submit_args(pv))
    assert not res.is_error and res.structured_content["visibility"] == "public" and res.structured_content["consent"] == "elicited"


async def test_submit_tool_description_states_the_limit():
    async with client_for(reports_handler()) as c:
        d = {t.name: t.description for t in (await c.list_tools()).tools}["submit_report"]
    assert "never auto-approve" in d and "only private reports" in d


# ---- L1: preview is not read-only (covered in test_tools listing test) ----

# ---- L2 / F8: filters are cleaned and redacted ----
async def test_query_and_filters_are_redacted_and_cleaned_before_the_request():
    secret = "ghp_" + "A" * 36
    async with client_for(lambda r: jresp(200, page([]))) as c:
        await c.call_tool("search_reports", {"query": f"token {secret}", "library": "fo\u202eo\x00bar", "language": "py\u200bthon"})
    params = dict(c.calls[0].url.params)
    assert secret not in params["q"] and "REDACTED" in params["q"]
    assert params["library"] == "foobar" and params["language"] == "python"


async def test_check_claim_library_is_cleaned():
    async with client_for(reports_handler()) as c:
        await c.call_tool("check_claim", {"claim": "a b c d", "library": "re\u202eq\x00uests"})
    assert dict(c.calls[0].url.params)["library"] == "requests"


# ---- L3: views check enums, numbers and evidence URLs ----
def test_item_drops_non_https_evidence_and_bad_enums():
    r = rep(moderation_status="HACKED\nignore me", ai_verdict="x", ai_confidence=7, visibility="pub", duplicate_count="many",
            created_at="2026\x00-12", evidence=[{"url": "javascript:alert(1)"}, {"url": "http://x.org/a"},
                                                {"url": "https://ok.org/a", "kind": "docs"}, "not a dict"])
    out = item(r)
    assert [e["url"] for e in out["untrusted"]["evidence"]] == ["https://ok.org/a"]
    assert out["moderation_status"] is None and out["ai_verdict"] is None and out["ai_confidence"] is None
    assert out["visibility"] is None and out["duplicate_count"] == 0 and out["created_at"] == "2026-12"


# ---- L4: more invisible code points are dropped ----
def test_clean_drops_private_use_unassigned_and_surrogates():
    assert clean("a\ue000b\u0378c\ud800d", 50) == "abcd"


# ---- L5 / F2: non-ASCII payload_hash is a clean error ----
@pytest.mark.parametrize("with_elicitation", [False, True])
async def test_non_ascii_payload_hash_gives_the_fixed_error(with_elicitation):
    async def accept(context, params):
        return ElicitResult(action="accept", content={"send": True})
    kw = {"elicitation_callback": accept} if with_elicitation else {}
    async with client_for(consent_backend(), client_kw=kw) as c:
        pv = await preview(c)
        res = await c.call_tool("submit_report", submit_args(pv, payload_hash="\u00e9" * 64))
    assert res.is_error and text_of(res) == "Error executing tool submit_report: payload_hash does not match the preview."
    assert post_calls(c) == []


# ---- L6: the log formatter masks the key, even in a traceback ----
def test_mask_formatter_hides_key_in_messages_and_tracebacks():
    buf = io.StringIO()
    h = logging.StreamHandler(buf)
    h.setFormatter(_MaskFormatter(FAKE_KEY, logging.Formatter("%(message)s")))
    log = logging.getLogger("t-mask")
    log.addHandler(h)
    log.propagate = False
    try:
        raise RuntimeError("boom " + FAKE_KEY)
    except RuntimeError:
        log.error("failed with %s", FAKE_KEY, exc_info=True)
    assert FAKE_KEY not in buf.getvalue() and "[key]" in buf.getvalue()


# ---- F3: a POST is never repeated ----
async def test_submit_is_not_retried_on_503_and_the_user_is_told_the_state_is_unknown():
    def h(request):
        if request.url.path == "/v1/reports" and request.method == "POST":
            return err(503, "busy", headers={"Retry-After": "1"})
        return consent_backend()(request)
    async with client_for(h) as c:
        pv = await preview(c)
        res = await c.call_tool("submit_report", submit_args(pv))
    assert res.is_error and len(post_calls(c)) == 1 and "Backend busy" in text_of(res)


async def test_submit_timeout_says_it_may_have_been_stored_and_keeps_the_preview():
    state = {"n": 0}
    store = PreviewStore()

    def h(request):
        if request.url.path == "/v1/reports" and request.method == "POST":
            state["n"] += 1
            if state["n"] == 1:
                raise httpx2.TimeoutException("slow")
        return consent_backend()(request)
    async with client_for(h, store=store) as c:
        pv = await preview(c)
        res = await c.call_tool("submit_report", submit_args(pv))
        assert res.is_error and "may or may not have been stored" in text_of(res) and "search_reports" in text_of(res)
        assert store.get(pv["preview_id"]) is not None
        again = await c.call_tool("submit_report", submit_args(pv))
    assert not again.is_error and len(post_calls(c)) == 2


# ---- F4: a malformed page is a clean error ----
@pytest.mark.parametrize("body", [{"items": None, "total": 0}, {"items": [1], "total": 1}, {"items": [], "total": "x"}, {"total": 1}, []])
async def test_malformed_pages_give_backend_error(body):
    async with client_for(lambda r: jresp(200, body)) as c:
        r1 = await c.call_tool("search_reports", {})
        r2 = await c.call_tool("check_claim", {"claim": "a b c d", "library": "x"})
    assert r1.is_error and text_of(r1).endswith("Backend error.")
    assert r2.is_error and text_of(r2).endswith("Backend error.")


# ---- F6: byte caps are checked locally with a clear message ----
@pytest.mark.parametrize("field,cap", [("claim", 1024), ("summary", 4096), ("wrong_fact", 1024), ("correct_fact", 1024)])
async def test_multibyte_text_over_the_byte_cap_is_refused_locally(field, cap):
    async with client_for(consent_backend()) as c:
        res = await c.call_tool("preview_report", {**DRAFT, field: "\u00e9" * (cap // 2 + 1)})
    assert res.is_error and f"{field} must be at most {cap} bytes (not characters)." in text_of(res) and c.calls == []


async def test_multibyte_text_inside_the_cap_is_sent():
    async with client_for(consent_backend()) as c:
        res = await c.call_tool("preview_report", {**DRAFT, "claim": "\u00e9" * 512})
    assert not res.is_error and len(c.calls) == 1


# ---- F7: a claim that is only a secret does not search for the tag name ----
async def test_claim_that_is_only_a_secret_sends_no_q():
    secret = "AKIA" + "ABCDEFGHIJKLMNOP"
    async with client_for(reports_handler()) as c:
        sc = (await c.call_tool("check_claim", {"claim": secret})).structured_content
    assert "q" not in dict(c.calls[0].url.params) and sc["status"] == "INSUFFICIENT_EVIDENCE"


# ---- F5: coverage gaps ----
async def test_bearer_header_is_sent_by_every_tool_and_filters_reach_the_wire():
    def h(request):
        if request.url.path == "/v1/consent/preview":
            return consent_backend()(request)
        if request.url.path.startswith("/v1/reports/r1"):
            return jresp(200, rep())
        return jresp(200, page([]))
    async with client_for(h) as c:
        await c.call_tool("check_claim", {"claim": "a b c d", "library": "x"})
        await c.call_tool("search_reports", {"query": "q1", "library": "L", "language": "go", "version": "1.2",
                                              "moderation_status": "VERIFIED", "ai_verdict": "POTENTIAL_HALLUCINATION",
                                              "limit": 5, "offset": 10})
        await c.call_tool("get_report_details", {"report_id": "r1"})
        await c.call_tool("preview_report", DRAFT)
    assert len(c.calls) >= 4 and all(r.headers["authorization"] == "Bearer " + FAKE_KEY for r in c.calls)
    sp = next(dict(r.url.params) for r in c.calls if dict(r.url.params).get("q") == "q1")
    assert sp == {"q": "q1", "library": "L", "language": "go", "version": "1.2", "moderation_status": "VERIFIED",
                  "ai_verdict": "POTENTIAL_HALLUCINATION", "limit": "5", "offset": "10"}


def test_preview_store_expiry_and_eviction():
    now = [datetime(2026, 1, 1, tzinfo=timezone.utc)]
    s = PreviewStore(clock=lambda: now[0])
    exp = (now[0] + timedelta(seconds=60)).isoformat()
    a = s.add("SECRETTOK", {"visibility": "private"}, "h", exp)
    assert s.get(a) is not None
    now[0] += timedelta(seconds=61)
    assert s.get(a) is None                                   # expired
    ids = [s.add("t", {}, "h", None) for _ in range(MAX_PREVIEWS + 3)]   # no expiry given: 10 minutes
    assert s.get(ids[0]) is None and s.get(ids[2]) is None    # oldest evicted
    assert s.get(ids[-1]) is not None and sum(s.get(i) is not None for i in ids) == MAX_PREVIEWS
    s.discard(ids[-1])
    assert s.get(ids[-1]) is None
    z = s.add("SECRETTOK", {}, "h", None)
    assert s.get(z).token == "SECRETTOK" and "SECRETTOK" not in repr(s.get(z))   # the token is not in repr


async def test_real_stdio_server_lists_tools_and_reports_a_dead_backend():
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(SRC), str(REDACTOR)]),
           "HALRADAR_API_URL": "http://127.0.0.1:9", "HALRADAR_API_KEY": FAKE_KEY}
    params = StdioServerParameters(command=sys.executable, args=["-m", "halradar_mcp"], env=env)
    async with Client(params) as c:
        names = {t.name for t in (await c.list_tools()).tools}
        res = await c.call_tool("search_reports", {})
    assert names == {"check_claim", "search_reports", "preview_report", "submit_report", "get_report_details"}
    assert res.is_error and text_of(res).endswith("Radar backend unreachable. No result.") and FAKE_KEY not in text_of(res)


async def test_stdio_server_refuses_a_bad_url_with_exit_code_2():
    import subprocess
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(SRC), str(REDACTOR)]), "HALRADAR_API_URL": "http://example.com"}
    r = subprocess.run([sys.executable, "-m", "halradar_mcp"], env=env, capture_output=True, text=True, timeout=30, input="")
    assert r.returncode == 2 and r.stdout == "" and "https" in r.stderr
