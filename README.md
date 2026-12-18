# Hallucination Radar 

A shared memory of AI coding-assistant mistakes (wrong APIs, wrong versions, made-up libraries). An assistant can search it, check a claim against it, and, with your approval, report a new mistake.

**Status: early. Phase 4 of 8 (MCP server, skill and client install guides, on branch `phase4-mcp`). Some parts are not built yet.**

## What is built

| Part | Status | Where |
|---|---|---|
| Redactor (removes secrets from text) | Built (Phase 2) | `redactor/` |
| Backend (FastAPI) | Core API built (Phase 3); moderation rules added in Phase 4; see [docs/api.md](docs/api.md) | `backend/` |
| Database schema and migrations | Built (Phase 2) | `database/` |
| Docs | Built (Phase 2) | `docs/` |
| MCP server (stdio, 5 tools) | Built (Phase 4, branch `phase4-mcp`). Tested against a mocked and a real local backend, not in a real client | `mcp-server/` |
| Skill (SKILL.md) | Written (Phase 4). Not tested in a real client | `skill/` |
| Client install guides and sample configs | Written (Phase 4), see Client support below | `adapters/`, `skill/install/` |
| Install script | Planned. Not built yet. | `skill/install/` |
| Web frontend (React + Vite) | Built (Phase 5), local only. Look up, search, detail and consented report flow. See `frontend/README.md`. | `frontend/` |
| Android / Kotlin spatial client | Built with PICO Spatial SDK 6.3.4; debug APK verified. See `android-pico/README.md`. | `android-pico/` |

## Client support

| Client | Status |
|---|---|
| Claude Code | Configured per official docs, not yet tested end to end in that client. [Guide](skill/install/claude-code.md) |
| OpenCode | Configured per official docs, not yet tested end to end in that client. [Guide](skill/install/opencode.md) |
| Kiro | Configured per official docs, not yet tested end to end in that client. [Guide](skill/install/kiro.md) |
| Cursor | UNTESTED (its docs are not yet verified). [Guide](skill/install/cursor.md) |

Nothing is published to PyPI. The package name is undecided.

## How it works

Assistant -> MCP server (local; redacts the claim it searches with) -> backend (redacts every report text before it is stored) -> database. The MCP server sends a report draft to the backend as written; the backend redacts it and you see the redacted result before anything is stored. Meko is an optional search layer, off by default (`MEKO_ENABLED=false`). Only the backend holds the Meko key. See [docs/architecture.md](docs/architecture.md).

## Start here

- [Installation](docs/installation.md) (backend, MCP server, client guides)
- [Architecture](docs/architecture.md)
- [Privacy](docs/privacy.md)
- [Community reports](docs/community-reports.md)
- [Meko integration](docs/meko-integration.md)
- [API](docs/api.md)
- [Contributing](CONTRIBUTING.md)

## Licences

- Code: [Apache-2.0](LICENSE).
- Community report content: CC-BY-4.0. Reports live in the service database, never in this repo.
