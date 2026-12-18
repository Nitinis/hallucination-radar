# MCP server

stdio MCP server `hallucination-radar` with five tools: `check_claim`, `search_reports`, `preview_report`, `submit_report`, `get_report_details`. It talks only to the backend (never to Meko) and redacts claims locally before any lookup. Tool summary: `docs/architecture.md`.

Install (Windows PowerShell, from the repo root; Python 3.12):

```
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e redactor
python -m pip install -e mcp-server
```

Exact pins of every dependency: `python -m pip install -r mcp-server/requirements.lock.txt` (run it first). The command for a client config is `.venv\Scripts\halradar-mcp.exe`.

Environment: `HALRADAR_API_KEY` (required, use a non-moderator key), `HALRADAR_API_URL` (default `http://127.0.0.1:8000`; `https://` unless localhost), `HALRADAR_TIMEOUT_SECONDS` (10), `HALRADAR_REGISTRY_CHECK` (0), `HALRADAR_REQUIRE_ELICITATION` (0). The key is never logged or returned.

Consent limit: if the client cannot ask the user a question (elicitation), the server cannot verify a yes; it then sends private reports only. Never auto-approve `submit_report`. `HALRADAR_REQUIRE_ELICITATION=1` refuses every send in that case.
Known limitation (Phase 4): in Kiro IDE, the server's confirmation question comes back declined, so `submit_report` always fails with "The user did not confirm" and nothing is sent. `HALRADAR_REQUIRE_ELICITATION=0` does not change this. Details: [skill/install/kiro.md](../skill/install/kiro.md#known-limitation-phase-4-submit_report-is-declined-in-kiro-ide).

Tests (one at a time): `python -m pytest mcp-server/tests --ignore=mcp-server/tests/integration`, then `python -m pytest mcp-server/tests/integration` (starts a local backend on 127.0.0.1 with a temp SQLite file; skipped with a reason if it cannot start).
