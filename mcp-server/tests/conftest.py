"""Shared helpers. Fake keys are built by concatenation so no scannable secret sits in the repo."""
import json
from contextlib import asynccontextmanager

import httpx2
import pytest
from mcp import Client

from halradar_mcp.config import Config
from halradar_mcp.server import create_server

FAKE_KEY = "halr_" + "fake" + "key" + "0123456789abcdef"


@pytest.fixture
def anyio_backend():
    return "asyncio"


def rep(**kw) -> dict:
    base = {
        "id": "r1", "visibility": "public", "moderation_status": "PENDING", "human_verified": False,
        "ai_verdict": "INSUFFICIENT_EVIDENCE", "ai_confidence": 0.5, "ai_confidence_label": "AI-estimated, not proof",
        "claim": "requests.get has a retries argument", "wrong_fact": None, "correct_fact": None, "summary": "s",
        "library": "requests", "language": "python", "library_version": "2.31", "tool_name": None, "model_name": None,
        "evidence": [], "duplicate_count": 0, "redaction_count": 0, "is_mine": False,
        "created_at": "2026-12-10T10:00:00+00:00", "updated_at": "2026-12-10T10:00:00+00:00", "withdrawn_at": None,
    }
    base.update(kw)
    return base


EV = [{"url": "https://requests.readthedocs.io/en/latest/", "domain": "requests.readthedocs.io", "kind": "docs", "note": None}]


def verified(verdict="CONFIRMED_HALLUCINATION", **kw) -> dict:
    return rep(**{"moderation_status": "VERIFIED", "human_verified": True, "ai_verdict": verdict, "evidence": EV, **kw})


def page(items, total=None):
    return {"items": items, "total": len(items) if total is None else total, "limit": 50, "offset": 0}


def jresp(status, body, headers=None):
    return httpx2.Response(status, json=body, headers=headers)


def err(status, code, headers=None, details=None):
    body = {"error": {"code": code, "message": "m"}}
    if details:
        body["error"]["details"] = details
    return jresp(status, body, headers)


class Calls(list):
    """Recorded requests."""


def make_backend(handler):
    calls = Calls()

    def wrapped(request: httpx2.Request) -> httpx2.Response:
        calls.append(request)
        return handler(request)

    return httpx2.MockTransport(wrapped), calls


@asynccontextmanager
async def client_for(handler, *, registry_handler=None, client_kw=None, store=None, **cfg_kw):
    cfg_kw.setdefault("api_key", FAKE_KEY)
    cfg = Config(**cfg_kw)
    transport, calls = make_backend(handler)
    reg_calls = Calls()
    reg_transport = None
    if registry_handler:
        def rw(request):
            reg_calls.append(request)
            return registry_handler(request)
        reg_transport = httpx2.MockTransport(rw)
    server = create_server(cfg, backend_transport=transport, registry_transport=reg_transport, retry_sleep=0,
                           store=store)
    async with Client(server, **(client_kw or {})) as c:
        c.calls, c.reg_calls = calls, reg_calls
        yield c


def body_of(request: httpx2.Request):
    return json.loads(request.content) if request.content else None

