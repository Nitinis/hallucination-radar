# Hallucination Radar 

A shared memory of AI coding-assistant mistakes (wrong APIs, wrong versions, made-up libraries). An assistant can search it, check a claim against it, and, with your approval, report a new mistake.

**Status: early. Phase 2 of 8. Most parts are not built yet.**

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
| Android / Kotlin spatial client | Built with PICO Spatial SDK 6.3.4; debug APK verified. See `android-pico/README.md`. | `android-pico/` |

## Client support

| Client | Status |
|---|---|
| Claude Code | Planned |
| OpenCode | Planned |
| Kiro | Planned |
| Cursor | UNTESTED (its docs are not yet verified) |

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
