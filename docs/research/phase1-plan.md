# Hallucination Radar: Phase 1 final architecture and repo plan

Author: Architect. Date: 2026-12-09. No code, no repo, no git. Built only on the three notes:
- **[M]** `research/meko-yugabytedb.md`
- **[S]** `research/skill-mcp-clients.md`
- **[X]** `research/security-privacy.md`

I fetched no new pages. Nothing below was newly settled; every UNVERIFIED item stays open.

## 1. Verified facts and UNVERIFIED list

| # | Fact | Source URL | Note |
|---|---|---|---|
| 1 | Meko Cloud MCP URL `https://mcp.mekodata.ai/mcp`; datapack chosen per call by `datapack_id` | https://docs.mekodata.ai/llms.txt | M |
| 2 | Auth is `Authorization: Bearer mko_tkn_...` key, made in portal; send a `User-Agent` | https://docs.mekodata.ai/reference/datapack-api/ | M |
| 3 | REST base `https://api.mekodata.ai/api/v1`; 60 req/min per key. REST has no memory search or add (MCP only) | https://docs.mekodata.ai/reference/datapack-api/ | M |
| 4 | No Meko Python SDK; use MCP over HTTP | https://docs.mekodata.ai/llms.txt | M |
| 5 | Free tier is one-time: 10 datapacks, 1,000 conv turns, 10,000 memory adds, 1,000 memory searches, 1,000 context searches, 100 MB KB, 5 MB file | https://docs.mekodata.ai/reference/mcp-server/ , https://mekodata.ai/pricing | M, X |
| 6 | Shared datapacks with roles are Pro only (pricing page) | https://mekodata.ai/pricing | M, X |
| 7 | Memory is private to the writer until `memory_promote` (owner/maintainer, one-way) | https://docs.mekodata.ai/reference/mcp-server/ | M |
| 8 | `memory_add` has no duplicate check; Cloud rejects unknown args | https://github.com/yugabyte/meko/blob/main/src/meko/docs/api.md | M |
| 9 | YSQL is PostgreSQL 15 based; port 5433 | https://docs.yugabyte.com/stable/api/ysql/ | M |
| 10 | SQLAlchemy fully supported on YugabyteDB; URL `postgresql://...:5433/db` | https://docs.yugabyte.com/preview/develop/drivers-orms/python/sqlalchemy/ | M |
| 11 | Drivers: Yugabyte psycopg2 smart 2.9.3.5, psycopg3 smart 3.3.4.2; stock psycopg works | https://docs.yugabyte.com/preview/develop/drivers-orms/python/ | M |
| 12 | Aeon needs SSL; Sandbox pauses after 10 idle days | https://docs.yugabyte.com/stable/yugabyte-cloud/cloud-basics/create-clusters/create-clusters-free/ | M |
| 13 | pgvector supported (`ybhnsw`), GA from v2026.1.1.0 / v2025.2.6.0 | https://docs.yugabyte.com/stable/additional-features/pg-extensions/extension-pgvector/ | M |
| 14 | Official Python package `mcp` 2.3.0, Python >=3.10, MIT. `FastMCP` is renamed `MCPServer` (`from mcp.server import MCPServer`) | https://pypi.org/pypi/mcp/json , https://py.sdk.modelcontextprotocol.io/whats-new/ | S |
| 15 | In-memory test client: `mcp.Client(server)`, `call_tool` | https://py.sdk.modelcontextprotocol.io/whats-new/ | S |
| 16 | SKILL.md spec: `name` (match folder, a-z0-9-), `description` <=1024, optional license/compatibility/metadata | https://agentskills.io/specification | S |
| 17 | Claude Code skills `~/.claude/skills/<n>/SKILL.md`, project `.claude/skills/`; MCP project file `.mcp.json`, key `mcpServers`, needs `type` for url entries; `claude mcp add --scope user <n> -- <cmd>` | https://code.claude.com/docs/en/skills , https://code.claude.com/docs/en/mcp | S |
| 18 | OpenCode reads `.opencode/skills`, `.claude/skills`, `.agents/skills`; `opencode mcp add <n> --global -- <cmd>`; config `opencode.json` | https://opencode.ai/docs/skills/ , https://opencode.ai/docs/mcp-servers | S |
| 19 | Kiro skills `.kiro/skills/`, `~/.kiro/skills/`; MCP `.kiro/settings/mcp.json`, `~/.kiro/settings/mcp.json`, key `mcpServers` | https://kiro.dev/docs/skills/ , https://kiro.dev/docs/mcp/configuration/ | S |
| 20 | An MCP tool gets only its call arguments; sampling exists but v2 SDK removes server-initiated requests | https://modelcontextprotocol.io/specification/2025-06-18/client/sampling , https://py.sdk.modelcontextprotocol.io/whats-new/ | S |
| 21 | Claude Code hooks get `transcript_path` (not portable) | https://code.claude.com/docs/en/hooks | S |
| 22 | Licences: detect-secrets Apache-2.0, gitleaks MIT, presidio MIT, trufflehog AGPL-3.0 (reject) | https://github.com/Yelp/detect-secrets/blob/master/LICENSE , https://github.com/gitleaks/gitleaks/blob/master/LICENSE , https://github.com/trufflesecurity/trufflehog/blob/main/LICENSE | X |

**UNVERIFIED, carried over (all three notes):**
1. Meko Free plan: can it invite members/roles at all? (M, X). Pricing says Pro only.
2. Meko Cloud MCP reply shapes (taken from local server `api.md`) (M).
3. Meko MCP key scopes and MCP rate limit (M, X).
4. `mcp` package HTTP client with Bearer header against Meko (M).
5. Meko data retention, region, training terms, `https://mekodata.ai/privacy` (M, X). Also whether a service-style public use is allowed on Free.
6. Alembic gaps on YugabyteDB; full YSQL gap list; `sqlalchemy-yugabytedb` dialect need (M).
7. Aeon: which free offer is current, server version, pgvector availability (M).
8. Windows Docker RAM needs for YugabyteDB (M).
9. **All Cursor facts**: skill paths, `mcp.json` path and shape, rules (S). Docs redirected off-host.
10. Cursor/OpenCode/Kiro hooks and rules (S).
11. `mcp` `run()` call for stdio/HTTP; Inspector needs Node (S).
12. Claude Code `cmd /c` need on Windows; OpenCode Windows global config path; OpenCode config version spread; Kiro IDE Windows launch rules (S).
13. uv install steps on Windows (S).
14. detect-secrets / presidio package size, Windows wheels, last release (X).
15. How each client shows tool results and approval prompts (consent preview) (X, S).
16. OWASP, FastAPI security, pip-audit and MCP spec pages were cited, not fetched (X).
17. gitleaks current rule names/contents (X).
18. agentskills.io ownership (S).
19. Exact versions for FastAPI, SQLAlchemy, Alembic, psycopg, pytest, uvicorn, pydantic: the notes give none. Pin from PyPI in Phase 2.

## 2. Final architecture

```
Dev's AI assistant (Claude Code / Cursor / OpenCode / Kiro)
   |  reads SKILL.md (when/how to call tools, ask consent)
   v  stdio, local process, HALRADAR_API_KEY (user key)
MCP server (Python, `mcp` 2.x MCPServer)  -- redacts locally, no file/shell access
   |  HTTPS + Bearer user key
   v
Backend (FastAPI)  -- re-redacts, authN/Z, consent tokens, moderation, rate limits
   |-- SQLAlchemy --> YugabyteDB (SQLite in dev)   [source of truth, all reports]
   '-- MCP client --> Meko Cloud (one service key)  [search layer, confirmed public summaries only]
Frontend (web) --> Backend (browse, login, moderation, delete)
```

**Who holds which key**

| Key | Held by | Never in |
|---|---|---|
| `mko_tkn_` Meko key | Backend env/secret store only | Skill, MCP config, frontend, repo, logs |
| `DATABASE_URL` | Backend env only | everywhere else |
| `HALRADAR_API_KEY` (per user, hash stored) | User machine env or OS keychain; MCP server sends it | Skill file, repo |
| Moderator flag | DB row set by owner | client claims |

**Does the MCP server call Meko directly? No. Only via the backend.** Reasons: (a) one Meko key must stay off user machines (X); (b) Free tier has no roles, so Meko cannot tell users apart; the backend must enforce who sees what; (c) quotas are one-time and tiny, so only the backend can cache and count; (d) private reports must never reach a shared datapack (X risk e); (e) the backend can redact a second time and reject.

**Resolving "shared datapacks and roles are Pro only"**
- Design: users never get Meko access. The backend holds one service key and uses one datapack `hallucination-radar-community`, owned by that service account. We need no sharing and no roles. One account writes and reads its own memories, so `memory_search` returns them without `memory_promote` (M: memory is private to the writer, and the writer is the only reader). Skip promote; this avoids the one-way, owner-only step.
- Only moderation-`confirmed`, public, redacted summaries are written to Meko (`memory_add` with `metadata` for tool, language, library, version, report id). Submitted/private reports stay in the DB only.
- Meko is a search layer, not the store. DB is truth. If Meko is down, over quota, or unavailable, search falls back to a DB text match and the reply says `source: database`. No pretending Meko answered.
- Costs and limits, stated plainly:
  1. Free quotas are one-time: 1,000 memory searches in total for all users. Mitigation: DB cache by query hash, search DB first, call Meko only on a miss, count calls, return `free_tier_limit_reached` honestly.
  2. 10,000 memory adds caps confirmed reports at roughly that number.
  3. No per-user Meko identity: attribution lives in our DB.
  4. All users share the 60/min REST and the unknown MCP limit via one key.
  5. UNVERIFIED: whether Meko terms allow one key to serve many end users on Free. Ask Meko before launch. If no, fall back to DB-only search (works fully, just no semantic Meko layer). The product must not depend on Meko to run.
- This is the honest minimum. If the owner wants community members to hold Meko roles themselves, that needs Pro (owner decision D1).

**Tool flow (consent, from [X])**

| Tool | Runs in | Network | Job |
|---|---|---|---|
| `analyse_conversation` | MCP server | none | Redact the excerpt the assistant passes, cap size, extract candidate claims (library, API, version). Local only. Output labelled "claimed by submitter". |
| `search_hallucination_memory` | MCP -> backend | read | Search confirmed reports (Meko then DB). Results as structured fields in an "untrusted data" envelope. |
| `verify_technical_claim` | MCP -> backend | read | Match the claim to confirmed reports and evidence links; returns one of 4 statuses. No match gives INSUFFICIENT_EVIDENCE, never VERIFIED_INFORMATION. It does not call an LLM. Optional registry check (PyPI/npm) is a later add; those APIs were not researched (UNVERIFIED). |
| `submit_hallucination_report` | MCP -> backend | write | Without `consent_token`: returns `PREVIEW_REQUIRED` and the exact payload. With token: stores as `submitted`. |
| `get_hallucination_details` | MCP -> backend | read | One report by id; private ones only to owner/moderator. |

**PROPOSED CHANGE (consent token lives in the backend):** [X] has the MCP server issue the token. I propose the backend issues and checks it (table `consent_tokens`, payload hash, 10 min, single use), so a modified MCP client cannot skip it. The MCP server still shows the preview. Limit: it proves the server asked, not that the user read it (X). Test per client.

**Statuses.** Verdict (4 values from the owner) and moderation (`submitted, under_review, confirmed, rejected`) stay in separate columns. Verdict CONFIRMED_HALLUCINATION only when moderation is `confirmed`.

**Chat history.** Tools cannot read chats (S). The Skill tells the assistant to pass only a short relevant excerpt (cap 4 KB). Claude Code hook with `transcript_path` is an optional, non-portable extra in `adapters/claude-code/`, off by default.

## 3. Final repo tree

```
hallucination-radar/
  README.md                 what it is, quick start, honest status of each client
  CONTRIBUTING.md           dev setup, tests, PR rules
  SECURITY.md               how to report a vulnerability
  LICENSE                   owner decision D2
  .env.example              names of all env vars, no values
  .gitignore                .env, *.db, build output
  skill/
    SKILL.md                the portable skill; spec fields only; when to call each tool; consent rules
    install/                install.py (detect client, copy skill, print MCP config); tested per client
  mcp-server/
    pyproject.toml          package, `mcp>=2.3,<3`
    src/halradar_mcp/       MCPServer, 5 tools, backend client, preview and consent display
  redactor/                 PROPOSED CHANGE: shared pure-Python package used by both mcp-server and backend (reason: one tested redactor, no duplicated patterns)
    pyproject.toml
    src/halradar_redact/    regex rules (gitleaks-style, MIT credit), `[REDACTED:type]`, fail closed
    tests/                  fixtures of FAKE secrets
  backend/
    app/                    FastAPI: routers, auth, schemas, services, meko_client, models
    tests/                  API tests, authZ tests, moderation tests
    pyproject.toml          backend deps
  frontend/                 web UI: list/search confirmed, my reports, delete, moderator queue (stack: D3)
  database/
    migrations/             Alembic versions
    schema/                 schema.md and a generated DDL snapshot for review
  adapters/
    claude-code/            .mcp.json snippet, optional hook note
    cursor/                 snippet, marked UNVERIFIED until tested
    opencode/               opencode.json snippet
    kiro/                   .kiro/settings/mcp.json snippet
  docs/
    architecture.md  installation.md  privacy.md  meko-integration.md  api.md
    research/               PROPOSED CHANGE: copy of the three research notes (reason: keep sources next to docs)
  examples/                 fake sample conversation, sample report JSON (invented, labelled sample)
  tests/                    end-to-end: MCP in-memory client -> backend -> SQLite
  .github/                  CI (pytest, pip-audit, secret scan), issue/PR templates, Dependabot
```
No community report data is ever committed. `examples/` holds only invented samples.

## 4. Dependencies

| Package | Version | Why |
|---|---|---|
| Python | >=3.10 (mcp requirement); target 3.12 | `mcp` needs >=3.10 (S) |
| `mcp` | `>=2.3,<3` (2.3.0 verified) | Official SDK; use `MCPServer`, not `FastMCP` |
| FastAPI | pin in Phase 2 (not in notes) | Owner's choice |
| uvicorn | pin in Phase 2 | Runs FastAPI |
| pydantic | pin in Phase 2 | Validation, `extra=forbid` (X) |
| SQLAlchemy | 2.x, pin in Phase 2 | One ORM for SQLite and YSQL (M) |
| Alembic | pin in Phase 2 | Migrations; test on YugabyteDB (gaps UNVERIFIED) |
| psycopg | stock psycopg 3 (`postgresql+psycopg://`) | Works with YSQL on 5433 (M). Yugabyte smart driver 3.3.4.2 is optional; needs YugabyteDB 2.20+ |
| httpx | pin in Phase 2 | MCP server -> backend calls |
| Redactor | in-repo regex module (no dependency) | Light, Windows-safe (X). detect-secrets (Apache-2.0) optional extra; presidio opt-in only |
| pytest (+ pytest-asyncio) | pin in Phase 2 | Tests |
| slowapi or proxy limits | decide in Phase 4 | Rate limits (in-memory resets per process, X) |
| pip-audit, gitleaks (CI only) | CI tools | Dependency and secret scan |
Rejected: trufflehog (AGPL, calls live APIs), pgvector in shared schema (not portable to SQLite; M item 13).

## 5. DB schema draft (SQLAlchemy portable types)

Rules: UUID text primary keys generated in the app (`String(36)`); `DateTime(timezone=True)` with app-set UTC; `JSON` type (not JSONB); real `Boolean`; enums stored as `String` with a CHECK or app validation; no raw SQL, no FTS5, no vectors; write-retry wrapper for YugabyteDB conflicts (M).

| Table | Key columns | Notes |
|---|---|---|
| `users` | id, handle, auth_provider, is_moderator (bool, default false), created_at, disabled_at | Moderator set in DB only |
| `api_keys` | id, user_id FK, key_hash (SHA-256, unique), label, created_at, revoked_at, last_used_at | Hash only; shown once |
| `reports` | id, owner_id FK, visibility (`private`/`public`), moderation (`submitted`/`under_review`/`confirmed`/`rejected`), verdict (4 statuses), claim (text, <=1 KB), wrong_fact, correct_fact, library, language, library_version, tool_name, model_name, summary (<=4 KB cap), redaction_count, payload_hash, meko_memory_id (nullable), created_at, updated_at, withdrawn_at | CHECK: verdict `CONFIRMED_HALLUCINATION` requires moderation `confirmed` |
| `report_evidence` | id, report_id FK, url (https only), domain, kind (docs/changelog/registry/repro), note, added_by, added_at | |
| `report_transitions` | id, report_id FK, from_state, to_state, actor_id FK, reason, created_at | Append-only audit |
| `consent_tokens` | id, user_id FK, payload_hash, expires_at, used_at | Single use, ~10 min |
| `meko_sync` | id, report_id FK unique, state (`pending`/`synced`/`failed`/`quota`), last_error_code, attempted_at | Meko never blocks a report |
| `search_cache` | id, query_hash unique, result_ids (JSON), source (`meko`/`database`), created_at, expires_at | Saves the 1,000-search quota |
| `usage_counters` | name (PK), count, updated_at | Count Meko calls vs free limits |

Indexes: reports(moderation, visibility), reports(owner_id), reports(library, library_version), api_keys(key_hash). Text search on DB fallback uses `lower()`/`ilike`, no FTS.

## 6. Phases 2-8 by role

Roles: **C** Conductor, **M** Meko/DB, **P** MCP/Skill, **B** Backend, **F** Frontend, **Q** Security/QA. Every file has one owner. Anyone needing a change in another owner's file asks that owner.

| Phase | Goal | Tasks (role: files owned) | Needs |
|---|---|---|---|
| 2 Foundations | repo skeleton, DB, redactor, config | C: README, CONTRIBUTING, LICENSE, .gitignore, docs/architecture.md, `docs/research/`. M: `database/**`, backend `app/models/**`, `app/db.py`, `.env.example` DB lines. Q: `redactor/**` (code + fake-secret tests), SECURITY.md, `.github/**`. | Owner decisions D2, D3 |
| 3 Backend core | API, auth, reports, moderation | B: `backend/app/**` except models/db/meko_client, `backend/tests/**`, `docs/api.md`. Q: authZ and abuse test cases in `tests/security/**`. | Phase 2 schema + redactor |
| 4 Meko layer | search layer, quota, fallback | M: `backend/app/meko_client.py`, `backend/app/services/search.py`, `docs/meko-integration.md`. First step: test the `mcp` client against Meko with the real key (resolves UNVERIFIED 4, 2, 3). | Phase 3 API; owner supplies key via env |
| 5 MCP server + Skill | 5 tools, consent flow, skill text | P: `mcp-server/**`, `skill/SKILL.md`. B: consent token routes (stays in B's files). | Phase 3; redactor |
| 6 Adapters + install | per-client config, install script | P: `adapters/**`, `skill/install/**`, `docs/installation.md`. Test Claude Code, OpenCode, Kiro; Cursor only after its docs are read in a browser. | Phase 5 |
| 7 Frontend | browse, my reports, delete, moderator queue | F: `frontend/**`. B exposes any missing endpoint. C: `examples/**`. | Phase 3 API |
| 8 Hardening + release | tests, scans, docs, demo | Q: `tests/**` (end-to-end), CI scans, `docs/privacy.md`, security review report. C: final README status table, release notes, demo script. M: YugabyteDB run (Aeon or Docker) and migration test. | Phases 4-7 |

Order: 2 -> 3 -> (4 and 5 in parallel; they write different files) -> 6 -> 7 (can start after 3) -> 8. Host memory is low: run one build or test at a time.

## 7. Risks

| Risk | Impact | Fix |
|---|---|---|
| Cursor facts unverified | Cursor install may be wrong | Mark Cursor "untested" in README; read docs in a browser; test before claiming support |
| Meko Free: roles/sharing Pro only; terms for one-key service use unknown | Meko layer may be disallowed or capped | Backend-only single key; DB is source of truth; DB-only fallback; ask Meko; owner decision D1 |
| Meko Free quotas one-time (1,000 searches) | Search stops after heavy use | Cache, DB first, usage counter, clear `free_tier_limit_reached` message |
| Meko Cloud reply shapes and Bearer from `mcp` client unverified | Meko client may not work as planned | Phase 4 first step is a live test; adapt code to what Meko really returns |
| Data leaves the machine (backend, Meko) | Privacy harm, legal | Local redaction, summary-only (4 KB), mandatory preview with destination named, consent token, backend re-scan, delete path, read-only mode, read Meko privacy terms before launch |
| MCP cannot read chat history | Assistant may pass too little, too much, or altered text | Skill tells it what to pass; treat input as untrusted; verdict rests on external evidence, never the excerpt |
| Redactor misses a secret | Secret leak | Preview is the real control; backend re-scan; report-leak and delete path; fail closed |
| Prompt injection via stored reports | Assistant follows hostile text | Structured fields, length caps, "untrusted data" envelope, no shell advice, escaped UI |
| Fake or poisoned reports | Wrong "confirmed" facts | Key per user, rate limits, moderators confirm with a source link; upvotes never confirm |
| Consent preview skipped by client | Upload without user seeing | Backend-issued single-use token tied to payload hash; client approval prompts; per-client test |
| `mcp` v2 renamed API; most examples wrong | Wasted time | Pin `<3`, use `MCPServer`, read SDK docs before coding |
| Alembic/YSQL gaps; Aeon free offer unclear | Final DB build fails | Keep migrations simple; test on YugabyteDB in Phase 8 at the latest (earlier if Aeon works); SQLite stays as demo fallback |
| Low RAM host; Docker Yugabyte heavy | Cannot run local cluster | Use Aeon or SQLite; one process at a time |
| Leaked Meko key or DB URL | Data loss | Env only, secret scan in pre-commit and CI, rotate on leak |
| Skill names/paths differ by client | Broken install | Folder name equals `name`; per-client adapter tested |

## 8. Owner decisions needed

1. **D1 Meko plan.** Stay on Free with the backend-only single-key design (recommended; works, but limited and terms unconfirmed), or pay for Pro (roles, sharing). No spend without approval.
2. **D2 Licence** for the code (suggest MIT or Apache-2.0), and a content licence for submitted reports (suggest CC0 or CC-BY, from X risk k).
3. **D3 Frontend stack.** Suggest React + Vite (matches your earlier projects); or a plain server-rendered page to save time.
4. **D4 Web login.** GitHub OAuth (needs an OAuth app you create) or email magic link; or API keys issued by hand for the hackathon.
5. **D5 Final database host.** Aeon free (SSL, pauses after idle) or local Docker (heavy on this PC).
6. **D6 Redactor extras.** Default regex only, or also detect-secrets / presidio (bigger installs).
7. **D7 PyPI publish name** for the MCP package (nothing published without your yes). Until then install is from a local path.
