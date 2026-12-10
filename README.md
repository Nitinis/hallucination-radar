# Hallucination Radar

A shared memory of AI coding-assistant mistakes (wrong APIs, wrong versions, made-up libraries). An assistant can search it, check a claim against it, and, with your approval, report a new mistake.

**Status: early. Phase 4 of 8 (MCP server, skill and client install guides, on branch `phase4-mcp`). Some parts are not built yet.**

## What is built

| Part | Status | Where |
|---|---|---|
| Redactor (removes secrets from text) | Built (Phase 2) | `redactor/` |
| Backend (FastAPI) | Core API built (Phase 3, on branch `phase3-backend`); see [docs/api.md](docs/api.md) | `backend/` |
| Database schema and migrations | Built (Phase 2) | `database/` |
| Docs | Built (Phase 2) | `docs/` |
| MCP server | Planned (Phase 5). Not built yet. | `mcp-server/` |
| Skill (SKILL.md) | Planned (Phase 5). Not built yet. | `skill/` |
| Client adapters and install script | Planned (Phase 6). Not built yet. | `adapters/`, `skill/install/` |
| Web frontend (React + Vite) | Planned (Phase 7). Not built yet. | `frontend/` |

## Client support

| Client | Status |
|---|---|
| Claude Code | Configured per official docs, not yet tested end to end in that client. [Guide](skill/install/claude-code.md) |
| OpenCode | Configured per official docs, not yet tested end to end in that client. [Guide](skill/install/opencode.md) |
| Kiro | Configured per official docs, not yet tested end to end in that client. [Guide](skill/install/kiro.md) |
| Cursor | UNTESTED (its docs are not yet verified). [Guide](skill/install/cursor.md) |

Nothing is published to PyPI. The package name is undecided.

## How it will work

Assistant -> MCP server (local, redacts) -> backend -> database. Meko is an optional search layer, off by default (`MEKO_ENABLED=false`). Only the backend holds the Meko key. See [docs/architecture.md](docs/architecture.md).

## Start here

- [Installation](docs/installation.md) (what exists after Phase 2)
- [Architecture](docs/architecture.md)
- [Privacy](docs/privacy.md)
- [Community reports](docs/community-reports.md)
- [Meko integration](docs/meko-integration.md)
- [API](docs/api.md)
- [Contributing](CONTRIBUTING.md)

## Licences

- Code: [Apache-2.0](LICENSE).
- Community report content: CC-BY-4.0. Reports live in the service database, never in this repo.
