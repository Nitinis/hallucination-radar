# Meko integration

Status: not built (Phase 4). Meko is an optional search layer, off by default (`MEKO_ENABLED=false`). The database is the source of truth. Meko gets no multi-user community data until Meko's terms allow it. Plan: Free plan, one service key held only by the backend.

Source notes: [research/meko-yugabytedb.md](research/meko-yugabytedb.md), [research/phase1-plan.md](research/phase1-plan.md).

## Verified facts

| Fact | URL |
|---|---|
| Cloud MCP URL `https://mcp.mekodata.ai/mcp`; datapack picked per call by `datapack_id` | https://docs.mekodata.ai/llms.txt |
| Auth: `Authorization: Bearer mko_tkn_...`; send a `User-Agent` | https://docs.mekodata.ai/reference/datapack-api/ |
| REST base `https://api.mekodata.ai/api/v1`; 60 requests/min per key; REST has no memory search or add | https://docs.mekodata.ai/reference/datapack-api/ |
| No Meko Python SDK; use MCP over HTTP | https://docs.mekodata.ai/llms.txt |
| Free tier is one-time: 10 datapacks, 1,000 conversation turns, 10,000 memory adds, 1,000 memory searches, 1,000 context searches, 100 MB KB, 5 MB file | https://docs.mekodata.ai/reference/mcp-server/ and https://mekodata.ai/pricing |
| Shared datapacks with roles are Pro only | https://mekodata.ai/pricing |
| Memory is private to its writer until `memory_promote` (owner/maintainer, one-way) | https://docs.mekodata.ai/reference/mcp-server/ |
| `memory_add` has no duplicate check; Cloud rejects unknown arguments | https://github.com/yugabyte/meko/blob/main/src/meko/docs/api.md |

## UNVERIFIED

1. Whether the Free plan can invite members or roles at all.
2. Meko Cloud MCP reply shapes (taken from the local server's `api.md`).
3. MCP key scopes and MCP rate limit.
4. The `mcp` Python package with a Bearer header against Meko.
5. Data retention, region, training terms ( https://mekodata.ai/privacy ), and whether one key may serve many end users on Free.
6. Whether local Meko can run on Windows (the earlier check found it does not).

## Planned use

Only the backend calls Meko, with one key. Only confirmed, public, redacted summaries would be written. If Meko is off, down, or over quota, search falls back to the database.
