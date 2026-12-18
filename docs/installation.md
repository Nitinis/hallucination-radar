# Installation

Parts that exist: redactor, backend, database migrations, MCP server, skill and client install guides, and a web frontend (local use). Nothing is published to PyPI. Install from a local clone. Windows PowerShell commands, Python 3.12.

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

## 7. Run the web frontend (optional)

Needs Node.js 24 and npm (jsdom 31 asks for 24.15 or newer; an older 24.x only warns). The page runs in your browser and calls the backend directly, so the backend must allow the page's origin. CORS is off by default.

**Terminal A, backend with CORS.** In `backend/`, venv active, set the variable first, then start as in step 4 (PowerShell):

```
$env:HALRADAR_CORS_ORIGINS = "http://localhost:5173"
python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000
```

bash: `HALRADAR_CORS_ORIGINS=http://localhost:5173 python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000`.

The origin must match the address bar exactly: `http://localhost:5173` and `http://127.0.0.1:5173` are different origins. Several origins: comma separated, no path, no `*`.

**Terminal B, frontend.** From the repo root (PowerShell):

```
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`, go to Settings, type `http://127.0.0.1:8000` and the key from step 5, and press Save. The key stays in page memory only. Pages and details: [frontend/README.md](../frontend/README.md).

The page's Content-Security-Policy allows connections to itself, `http://127.0.0.1:8000` and `http://localhost:8000`. For another backend, set `VITE_HALRADAR_API_URL` to its origin and build again (see the frontend README).

## 8. Run the tests

One at a time, from the repo root with the venv active:

```
python -m pytest redactor/tests
python -m pytest backend/tests
cd mcp-server
python -m pytest tests --ignore=tests/integration
python -m pytest tests/integration -rs
```

Frontend tests are separate and need Node: `cd frontend`, `npm ci`, `npm test`, `npm run build`.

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
