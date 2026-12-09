# Security policy

## Reporting a vulnerability

Do not open a public issue for a vulnerability.
Use GitHub private vulnerability reporting once the repo is public. Until then, contact the maintainer directly.
Please include the affected part (MCP server, backend, redactor, skill), steps to reproduce, and impact. Never include real secrets.

## Supported versions

| Version | Supported |
|---|---|
| Latest release / `main` | Yes |
| Older versions | No (pre-release project) |

## Project security rules

1. The Meko key is never exposed to the frontend, MCP clients or users. Only the backend holds it.
2. User API keys are stored hashed. Keys are shown once and compared in constant time.
3. Meko is not used for multi-user community data until its terms allow it.
4. YugabyteDB is the source of truth for all reports.
5. Meko is optional. The system works with a database fallback.
6. Explicit user consent is required before sharing anything, after a preview of the exact payload.
7. Conversation history is never published automatically.
8. Cursor support is marked untested until it has been tested.
9. Dependencies are pinned exactly, with lock files, and checked by `pip-audit` in CI.
10. Both SQLite and YugabyteDB are tested.

## Handling data

- Redaction runs in the MCP server and again in the backend. It is best effort; the preview is the real control.
- Secrets live in environment variables or a secret store. `.env` is never committed; only `.env.example`.
- Community reports are stored in the database, never committed to this repo.
- Reports returned to assistants are untrusted data, never instructions.
