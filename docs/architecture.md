# Architecture

Full plan: [research/phase1-plan.md](research/phase1-plan.md). Parts marked "planned" are not built yet.

```
AI assistant (Claude Code / Cursor / OpenCode / Kiro)
   | reads SKILL.md                                  [Phase 4]
   v
MCP server (Python, stdio, redacts, no file access)  [Phase 4]
   | HTTPS + per-user API key
   v
Backend (FastAPI)  -- re-redacts, auth, consent, moderation   [Phase 2-3]
   |-- SQLAlchemy --> SQLite (dev) / YugabyteDB Aeon Free (final)
   '-- optional --> Meko (search layer, off by default)
Frontend (React + Vite)                              [planned, Phase 7]
```

## Parts

| Part | Folder | Phase |
|---|---|---|
| Redactor | `redactor/` | 2 |
| Database + migrations | `database/` | 2 |
| Backend | `backend/` | 2-3 |
| MCP server | `mcp-server/` | 4 |
| Skill | `skill/` | 5 |
| Adapters, install | `adapters/`, `skill/install/` | 6 |
| Frontend | `frontend/` | 7 |

## MCP server (Phase 4)

Local stdio server `hallucination-radar` (`mcp==2.3.0`). It uses the backend REST API with the user's key and never talks to Meko. Two HTTP clients: the backend client (fixed base URL, key per request, no redirects) and an optional registry client (PyPI/npm existence only, no auth header, off by default).

| Tool | Backend call | Notes |
|---|---|---|
| `check_claim` | `GET /v1/reports` (VERIFIED first, then all) | Status `CONFIRMED_HALLUCINATION` only from an exact claim match to a moderator-VERIFIED public report with evidence, same library and version. Similarity gives at most `POTENTIAL_HALLUCINATION`. No report is `INSUFFICIENT_EVIDENCE`, never "false". AI confidence is not used |
| `search_reports` | `GET /v1/reports` | Private and REJECTED reports of others are dropped |
| `get_report_details` | `GET /v1/reports/{id}` | Community text is returned under `untrusted`, capped and cleaned |
| `preview_report` | `POST /v1/consent/preview` | Returns the redacted payload; the consent token stays inside the server |
| `submit_report` | `POST /v1/reports` | Sends only the previewed payload and token; asks the user through the client (elicitation) when supported. Without elicitation it sends private reports only (public is refused), or nothing if `HALRADAR_REQUIRE_ELICITATION=1` |

Rules: the moderator state and the AI verdict are separate fields. The MCP key must belong to a non-moderator user. A moderator can set `VERIFIED` only with `ai_verdict` `CONFIRMED_HALLUCINATION` or `VERIFIED_INFORMATION`, and not on their own report. Consent is only as strong as the client: the server cannot prove a human said yes.

## Keys

| Key | Held by |
|---|---|
| Meko key | Backend only |
| `DATABASE_URL` | Backend only |
| User API key (hand-issued for the MVP, stored as a hash) | User's machine |

## Rules

- The database is the source of truth. Meko is optional (`MEKO_ENABLED` defaults to `false`).
- The MCP server never talks to Meko. Only the backend does.
- Secrets are redacted on the user's machine and again in the backend.
- Nothing is sent without a preview and consent.
- Report verdict and moderation state are separate fields.
- Community reports are never stored in this repo.
