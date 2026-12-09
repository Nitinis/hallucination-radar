# Meko Cloud + YugabyteDB: verified facts (Phase 1 research)

Research only. No code, no signup. Every fact has a source URL. Items I could not confirm are marked **UNVERIFIED**. No secret values recorded.
Read date: 2026-12-09.

## 1. Meko Cloud: endpoint, auth, REST, free tier

| Fact | Value | Source |
|---|---|---|
| MCP URL (one for all datapacks) | `https://mcp.mekodata.ai/mcp` | https://docs.mekodata.ai/llms.txt , https://docs.mekodata.ai/reference/mcp-server/ |
| Datapack chosen per call | pass `datapack_id` (or name) in tool args. No per-datapack URL. | https://docs.mekodata.ai/llms.txt |
| Auth | API key, header `Authorization: Bearer <key>`. Keys start `mko_tkn_`, shown once. Made in portal: Settings > API Keys. | https://docs.mekodata.ai/llms.txt , https://docs.mekodata.ai/reference/datapack-api/ |
| Extra header | Send a `User-Agent`. REST docs say a missing one is rejected. | https://docs.mekodata.ai/reference/datapack-api/ |
| OAuth | Works only for clients with a custom-connector flow (no key). Not for a server app. | https://docs.mekodata.ai/llms.txt |
| Transport | Remote MCP, streamable HTTP (client config is `url` + `headers`). | https://docs.mekodata.ai/llms.txt |
| REST base URL | `https://api.mekodata.ai/api/v1` (same Bearer key). Health: `GET /health`. | https://docs.mekodata.ai/reference/datapack-api/ |
| REST OpenAPI | `https://api.mekodata.ai/openapi.json` (no credential needed) | https://docs.mekodata.ai/reference/datapack-api/ |
| REST rate limit | 60 req/min per key, burst 10; per-IP 10 req/s, burst 20 | https://docs.mekodata.ai/reference/datapack-api/ |

**Server-side use (our FastAPI backend).** Docs say any MCP-capable app registers the MCP URL with an API key in its own MCP client ("Connect programmatically": https://docs.mekodata.ai/use-meko/connect/connect-programmatically/). Backend = MCP client with a stored `mko_tkn_` key from an env var.

**REST scope.** REST covers only datapack CRUD, knowledge-file upload/status/list/delete, artifacts, memory list, `promote-memories`, `keep-as-memory`, share routes. Memory search, memory add, conversation capture and knowledge search stay on MCP only (https://docs.mekodata.ai/reference/datapack-api/). So the backend must use MCP for the core reads and writes.

**Free tier (one-time allowances for the life of the account; counters never reset, deleting data does not lower them):**
https://docs.mekodata.ai/reference/mcp-server/ , https://mekodata.ai/pricing

- 10 datapacks (creating counts; deleting does not return a slot)
- 1,000 conversation turns (`conversation_add_message`)
- 10,000 memory adds (`memory_add`; auto-extracted memories do not count)
- 1,000 memory searches, 1,000 knowledge-base searches, 1,000 context searches
- 2,000 searchable conversation turns
- 100 MB knowledge storage, 5 MB max file
- Artifacts: 5 MB each; Free soft-expires 30 days after last access
- At limit the tool returns `free_tier_limit_reached` (field `metric_name`).
- **Sharing datapacks with roles is Pro only** on the pricing page (https://mekodata.ai/pricing). See section 3 risk.
- Standard $25/mo: 50 datapacks, monthly limits (10k turns, 30k adds, 5k memory searches, 5k KB searches, no context-search cap).

## 2. MCP tools we would use (exact names, args, replies)

Sources for args: https://docs.mekodata.ai/reference/mcp-server/ (typical inputs). Reply shapes below come from the open-source local server's `api.md` (https://github.com/yugabyte/meko/blob/main/src/meko/docs/api.md). That file says local replies mirror Cloud's, but I could not test Cloud itself. Treat reply shapes as **UNVERIFIED on Cloud**.

| Tool | Args (from docs) | Returns (per api.md) |
|---|---|---|
| `context_search` | `query`, `conversation_id`, `agent_id`, `datapack_id`, `limit`, `force_source` (`conversation`/`memory`/`knowledge_base`; default auto) | `{results:{knowledge_base, memory, conversation:{hits,thread}}, token_savings}`. Cloud docs add `match_quality` band and `agent_hint`. Buckets stay separate. |
| `memory_add` | `text`, `conversation_id`, `agent_id`, `run_id`, `metadata`, `messages`, `datapack_id` | `{results:[{id, memory, event:"ADD", actor_id, role}]}`. Stored as written. No duplicate check. |
| `memory_search` | `query`, `conversation_id`, `agent_id`, `limit` (default 10), `datapack_id`, `run_id` | `{results:[{id, memory, score, raw_similarity_score, created_at, metadata, ...}]}`. Only the caller's own memories + ones they promoted. |
| `conversation_create` | `agent_id`, `session_id`, `datapack_id`, `title`, `run_id`, `metadata` | `{id, agent_id, run_id, title, metadata, ...}`. Same `session_id` = same conversation. |
| `conversation_add_message` | `conversation_id`, `input`, `output`, `agent_id`, `reasoning`, `plan`, `metadata`, `seed`, `datapack_id` | `{status:"accepted", message_id, conversation_id}`. Facts extracted async. |
| `knowledgebase_upload_document` | `filename`, `size`, `content_hash` (SHA-256 hex), `content_head_base64` (first 3,072 bytes), `conversation_id`, `datapack_id` | `{url, fields, key, already_uploaded}`. Caller POSTs the file as multipart to `url` (fields first, file last). URL valid 5 min. Owner/maintainer only. Types: PDF TXT TEXT MD JSON CSV XML HTML HTM. |
| `knowledgebase_document_status` | `document_key` (= `key` above), `datapack_id` | `state`: awaiting_upload, indexing, completed, failed, abandoned, oversized |
| `knowledgebase_search` | `query`, `conversation_id`, `datapack_id`, `agent_id`, `limit` | `{results:[{id, chunk_text, document_id, distance, rerank_score,...}], count}` |
| `datapack_create` | `name` (3-60 chars, no HTML, unique per account), `conversation_id`, `folder_id`, `datapack_id` | `{datapack_id, agent_id, name}`. Errors `VALIDATION_ERROR`, `CONFLICT`. |
| `artifact_put` | `filename`, `content_base64`, `content_type`, `conversation_id`, `datapack_id`, `agent_id` | `{artifact_id, content_hash, filename, size_bytes, stored_in}`. Same bytes = same hash (idempotent). Max 5 MB. |
| `artifact_get` | `content_hash`, ... | file; <1 MB inline, larger written to a local path by the client |
| `memory_promote` | `memory_ids`, `datapack_id`, `agent_id`, `conversation_id` | `{inserted_ids, updated_ids, not_found_ids}`. One-way. Owner/maintainer only. |
| `datapack_search` / `datapack_list` | `query`, `name`, `limit`, `cursor`, `grant` | `datapack_search` older name may be `datapack_list` on older servers |

Notes:
- Cloud rejects unknown arguments (local server ignores them): https://github.com/yugabyte/meko/blob/main/src/meko/docs/api.md . Send only documented args.
- `agent_id` blank = `meko_agent`. `memory_search` `agent_id` is for trace attribution, not filtering (https://docs.mekodata.ai/reference/mcp-server/).
- Docs describe 32 tools. Errors are often in-band JSON `{"error":..., "detail":...}` (api.md), so check the body, not only HTTP status.

## 3. Modelling "community reports" in Meko

Facts:
- A datapack is the isolation unit: memory, knowledge, conversations, traces, artifacts (https://docs.mekodata.ai/llms.txt).
- Memory starts private to the writer. `memory_promote` moves it into the datapack's shared knowledge; every member can then read it. One-way, removes it from the private store. Only owner/maintainer may promote (https://docs.mekodata.ai/reference/mcp-server/ , https://docs.mekodata.ai/reference/datapack-api/).
- Roles (UI names): Viewer = read; Member = read + add memories (REST docs call this role `contributor`); Maintainer = + edit knowledge base + promote; owner = rename/delete. Share link can grant Viewer or Member only, never Maintainer (https://docs.mekodata.ai/use-meko/datapacks/).
- Members and viewers see only their own memories in the list. Conversations and collective (promoted) memory are visible to everyone with access (same page).
- Only Meko Cloud datapacks can be shared (same page).

Suggested model (design inference, not a Meko recommendation):
- One shared datapack, e.g. `hallucination-radar-community`, owned by a project account.
- Confirmed reports go in as memories (`memory_add`, `metadata` for tool/lang/version), then a maintainer step calls `memory_promote`. Longer write-ups go in as knowledge docs.
- Contributors need the Member role to add memories.

**Key risks (important):**
1. Pricing says shared datapacks and role-based access are **Pro only** (https://mekodata.ai/pricing). Yet the docs page lists Viewer/Member/Maintainer roles without a plan note. Whether the Free plan can invite anyone is **UNVERIFIED**. Ask Meko or test with a throwaway account.
2. A single backend API key acts as one account. Per-user ownership of reports then needs our own DB (YugabyteDB/SQLite) with Meko as the search layer.
3. Free quota is one-time (1,000 memory searches / 1,000 context searches). A public community service would exhaust it quickly.

## 4. Official Python SDK?

No. Docs say there is no released Python SDK; framework SDKs are under development; integrate via MCP (https://docs.mekodata.ai/llms.txt , https://docs.mekodata.ai/use-meko/connect/connect-programmatically/). The pricing page repeats "No SDK, no driver, no per-language client" (https://mekodata.ai/pricing).

Plain route:
- MCP over HTTP with the official `mcp` Python package (streamable HTTP client with an `Authorization` header). That the `mcp` package's HTTP client accepts custom headers is general knowledge from the MCP SDK; I did not re-verify it here. **UNVERIFIED** (check https://github.com/modelcontextprotocol/python-sdk).
- Or REST (`https://api.mekodata.ai/api/v1`) for datapack CRUD, uploads, artifacts and promotion only.
- Official installer `npx @yugabytedb/meko-mcp@latest` configures IDE clients; not needed for a backend (https://docs.mekodata.ai/llms.txt).

## 5. YugabyteDB

- **YSQL compatibility:** built on PostgreSQL 15 code, "fully compatible by construction" (https://docs.yugabyte.com/stable/api/ysql/). Voyager page lists unsupported features (table inheritance, some DDL, some unique constraint types): https://docs.yugabyte.com/stable/yugabyte-voyager/known-issues/postgresql/ (I read the summary only; full list **UNVERIFIED**).
- **Python drivers** (https://docs.yugabyte.com/preview/develop/drivers-orms/python/): Yugabyte Psycopg2 Smart Driver (recommended, 2.9.3.5), Yugabyte Psycopg3 Smart Driver (3.3.4.2, needs YugabyteDB 2.20+), plain PostgreSQL psycopg2 / psycopg3, aiopg. For a plain single-node dev setup the stock psycopg works since YSQL speaks the PG protocol (port 5433 per quick start).
- **SQLAlchemy:** "full support"; example uses `create_engine('postgresql://user:pw@host:5433/db')` (https://docs.yugabyte.com/preview/develop/drivers-orms/python/sqlalchemy/). A separate dialect exists: https://github.com/yugabyte/sqlalchemy-yugabytedb (README not read).
- **Alembic:** no Yugabyte doc found. Alembic is documented at https://alembic.sqlalchemy.org/ and runs on the PostgreSQL dialect. Yugabyte-specific gaps **UNVERIFIED**. Plan: test migrations on a local cluster; keep migrations simple and review the autogenerated SQL.
- **Aeon free tier:** two docs describe free options, and they differ.
  - Sandbox: one cluster per account, up to 2 vCPU / 4 GB / 10 GB depending on provider; paused after 10 days inactive, deleted after 15 (https://docs.yugabyte.com/stable/yugabyte-cloud/cloud-basics/create-clusters/create-clusters-free/ , https://docs.yugabyte.com/stable/faq/yugabytedb-managed-faq/). Aeon needs SSL (python drivers page).
  - Newer "Serverless Postgres": free up to 2 vCPU and 16 GiB, no card (https://docs.yugabyte.com/stable/quick-start-yugabytedb-managed/ , https://docs.yugabyte.com/stable/yugabyte-cloud/serverless/create-connect/). The current offer is **UNVERIFIED**; check the signup page.
- **Local Docker on Windows:** quick start gives `docker run ... yugabytedb/yugabyte:<tag> bin/yugabyted start --background=false` with ports 5433 (YSQL), 7000, 9000, 15433, 9042. It says Docker is recommended only for advanced Docker users, and lists Windows as a Docker prerequisite (https://docs.yugabyte.com/stable/quick-start/docker/). Memory needs for a Windows laptop are **UNVERIFIED** (not stated on the page I read). Our box is low on RAM, so prefer Aeon or SQLite for dev.
- **pgvector:** supported. Ships pgvector 0.8.0-yb-1.0 on PG15-compatible YSQL. `CREATE EXTENSION vector;` types vector/halfvec/sparsevec (up to 16,000 dims), operators `<->` `<#>` `<=>` `<+>`. ANN index is `ybhnsw` (`USING hnsw` is rewritten to it). Limits: no concurrent index build (write lock during backfill), no partial indexes on vector columns, no default on `ADD COLUMN`, filters apply after the index scan. Vector indexes GA from v2026.1.1.0 / v2025.2.6.0 (https://docs.yugabyte.com/stable/additional-features/pg-extensions/extension-pgvector/). Whether Aeon free clusters run a new enough version is **UNVERIFIED**.

## 6. SQLite -> YugabyteDB portability checklist

Basis: YSQL = PostgreSQL 15 (source above). The items below follow from SQLite and PostgreSQL rules. They are general knowledge, not quoted from Yugabyte pages, unless a URL is given.

Avoid in SQL that must run on both:
1. `AUTOINCREMENT` / `INTEGER PRIMARY KEY` rowid tricks. Use client-generated UUIDs (app side) as primary keys. Also avoids hot sequence on a distributed DB.
2. Loose typing. SQLite accepts any value in any column. Declare strict types (`TEXT`, `INTEGER`, `BOOLEAN`, `TIMESTAMP`).
3. Booleans as 0/1; use real `BOOLEAN` through SQLAlchemy.
4. `INSERT OR REPLACE` / `INSERT OR IGNORE`. Use `INSERT ... ON CONFLICT (...) DO UPDATE/NOTHING` (works in both; also shown for pgvector upserts in the pgvector doc).
5. `PRAGMA`, `sqlite_master`, `rowid`, `GLOB`, `ATTACH`, `strftime`, `datetime('now')`, `||` on NULLs. Use SQLAlchemy `func.now()` / timezone-aware `DateTime`.
6. JSON: SQLite `json_extract`. Use SQLAlchemy `JSON` type and do filtering in Python, or branch by dialect. `JSONB` is PG-only.
7. FTS5 virtual tables. No portable equivalent. Use Meko search for text/semantic search, or app-side filtering.
8. `ALTER TABLE` limits in SQLite (no drop/alter column in old versions). Use Alembic batch mode for SQLite only.
9. Case-insensitive LIKE by default in SQLite. PG is case-sensitive; use `lower()` or `ILIKE` via SQLAlchemy `.ilike()`.
10. Dynamic-length strings with no `VARCHAR` limit. Be explicit.
11. Do not depend on row order without `ORDER BY`.
12. Plan for transaction retries. YugabyteDB can raise serialization/conflict errors; Read Committed avoids most (https://docs.yugabyte.com/v2025.1/explore/transactions/isolation-levels/). Add a retry wrapper on write transactions.
13. Stored vectors: not portable. SQLite has no `vector` type. Keep embeddings out of the shared schema, or isolate them behind a repository layer.
14. Use SQLAlchemy Core/ORM with portable types only; do not write raw SQL. Test in CI against both engines when a Yugabyte instance is available.

## 7. Risks and UNVERIFIED list

UNVERIFIED items (could not confirm from official pages):
1. Whether Meko **Free plan** supports inviting members / roles (pricing page says Pro only). URL: https://mekodata.ai/pricing
2. Meko Cloud MCP tool **reply shapes** (documented from the local open-source server's api.md, which claims to mirror Cloud). URL: https://github.com/yugabyte/meko/blob/main/src/meko/docs/api.md
3. Exact API key **scopes** for MCP calls and any MCP-specific rate limit (REST limit of 60/min is documented; MCP limit not found). URL: https://docs.mekodata.ai/use-meko/api-keys/ (not read)
4. That the Python `mcp` package's HTTP client works against `mcp.mekodata.ai` with a Bearer header (no Meko Python example found). URL: https://docs.mekodata.ai/use-meko/connect/connect-programmatically/
5. A `https://docs.mekodata.ai/connect-to-an-ai-agent` page returned HTTP 404 (tried; real path is `/use-meko/connect/connect-to-ai-agent/`, not read in full).
6. Alembic + YugabyteDB known gaps (no official page found).
7. YugabyteDB Aeon: which free offer is current (Sandbox vs Serverless Postgres) and its server version.
8. Windows Docker RAM needs for YugabyteDB (not stated on page read).
9. Full list of YSQL gaps vs PostgreSQL (the Voyager known-issues page was only skimmed; https://docs.yugabyte.com/stable/yugabyte-voyager/known-issues/postgresql/). Also https://docs.yugabyte.com/stable/explore/ysql-language-features/postgresql-compatibility/ would not render.
10. The `sqlalchemy-yugabytedb` dialect's status and need (README not read).
11. Whether Meko memory text sent by a public community is covered by any content/privacy terms (not researched).

Other risks:
- Free quotas are one-time and small (1,000 searches). Cache results in our own DB.
- A leaked Meko key can read/write the datapack. Keep it in an env var / vault, never in the Skill or repo.
- Cloud `memory_add` has no duplicate check; dedupe in our backend first.
- Memory promotion is one-way.
