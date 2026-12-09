# Architecture

Full plan: [research/phase1-plan.md](research/phase1-plan.md). Parts marked "planned" are not built yet.

```
AI assistant (Claude Code / Cursor / OpenCode / Kiro)
   | reads SKILL.md                                  [planned, Phase 5]
   v
MCP server (Python, local, redacts, no file access)  [planned, Phase 5]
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
| MCP server | `mcp-server/` | 5 |
| Skill | `skill/` | 5 |
| Adapters, install | `adapters/`, `skill/install/` | 6 |
| Frontend | `frontend/` | 7 |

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
