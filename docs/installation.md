# Installation

Parts that exist: redactor, backend, database migrations, MCP server, skill and client install guides. The frontend is not built yet. Nothing is published to PyPI. Install from a local clone. Windows PowerShell commands, Python 3.12.

## 1. Get the code

Clone the repository, then open a terminal in its folder (the repo root, `hallucination-radar\`).

## 2. One virtual environment for everything

```
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.lock.txt
python -m pip install -r mcp-server/requirements.lock.txt
python -m pip install -e redactor
python -m pip install -e mcp-server
```

`redactor/requirements.lock.txt` holds only test tools, not the package. The backend imports `halradar_redact`, so `pip install -e redactor` is required before you run the backend, `alembic` or `python -m app.cli`.

## 3. Create the database (SQLite)

All backend commands run from `backend/` (the default database `sqlite:///./halradar-dev.db` is relative to the folder you run in, so use the same folder every time). `alembic.ini` is in `backend/`; the migrations are in `database/migrations`.

```
cd backend
alembic upgrade head
```

Nothing reads `.env` for you. To use another database, set the variable in the shell first, for example `$env:DATABASE_URL = "..."`. `.env.example` only lists the names.

## 4. Start the backend

Still in `backend/`, in its own terminal with the venv active:

```
python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000
```

Check: open `http://127.0.0.1:8000/healthz`. It answers `{"status":"ok"}`.

## 5. Issue users and keys (by hand)

In `backend/`, with the same `DATABASE_URL`:

```
python -m app.cli create-user --handle alice
python -m app.cli issue-key --handle alice
```

The key is printed once. The MCP server needs a key of a **non-moderator** user (a moderator key can read private reports in the backend; the MCP server drops them, but do not rely on that). Moderators are made with `create-user --handle NAME --moderator` and are only for moderating, through the API (`docs/api.md`).
List keys: `python -m app.cli list-keys --handle alice`. Revoke: `python -m app.cli revoke-key --key-id ID`.

## 6. Connect an assistant (MCP server)

The MCP server was installed in step 2. Client command: `<repo>\.venv\Scripts\halradar-mcp.exe`, no arguments. Follow your client's guide: [Claude Code](../skill/install/claude-code.md), [OpenCode](../skill/install/opencode.md), [Kiro](../skill/install/kiro.md), [Cursor, UNTESTED](../skill/install/cursor.md). Rules for all clients:

- The key goes in the user-level client config. Never commit a project file that holds it.
- The skill must sit in a folder named `hallucination-radar`.
- Never auto-approve `submit_report` in the client. See "Consent" in [privacy.md](privacy.md).
- Meko is off.

| MCP server variable | Required | Default | Meaning |
|---|---|---|---|
| `HALRADAR_API_KEY` | yes | none | Your key. Sent only to the backend as a Bearer header |
| `HALRADAR_API_URL` | no | `http://127.0.0.1:8000` | Backend URL. `https://` unless the host is `localhost`, `127.0.0.1` or `::1` |
| `HALRADAR_TIMEOUT_SECONDS` | no | `10` | Per request |
| `HALRADAR_REGISTRY_CHECK` | no | `0` | `1` sends package names to pypi.org or registry.npmjs.org |
| `HALRADAR_REQUIRE_ELICITATION` | no | `0` | `1` makes `submit_report` refuse to send unless the client can ask you a question |

## 7. Run the tests

One at a time, from the repo root with the venv active:

```
python -m pytest redactor/tests
python -m pytest backend/tests
cd mcp-server
python -m pytest tests --ignore=tests/integration
python -m pytest tests/integration -rs
```

The integration tests start a real backend on 127.0.0.1 with a temporary SQLite file. They are skipped, with a reason, if it cannot start.

## Use YugabyteDB Aeon instead of SQLite

Set `DATABASE_URL` in the shell before step 3:

```
postgresql+psycopg://USER:PASSWORD@HOST:5433/DBNAME?sslmode=verify-full
```

- Port is 5433. Aeon needs SSL.
- Install the stock `psycopg` driver (it works with YugabyteDB).
- Aeon Sandbox pauses after 10 idle days.
- UNVERIFIED: Alembic on YugabyteDB, and which Aeon free offer is current. See [research/meko-yugabytedb.md](research/meko-yugabytedb.md).
- Never commit `.env`.
