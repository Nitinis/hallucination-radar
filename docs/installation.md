# Installation (what exists after Phase 2)

The redactor, backend, database migrations, MCP server and skill exist. The frontend is not built yet. Client install guides (Phase 4) are in [skill/install/](../skill/install/README.md): [Claude Code](../skill/install/claude-code.md), [OpenCode](../skill/install/opencode.md), [Kiro](../skill/install/kiro.md), [Cursor, UNTESTED](../skill/install/cursor.md).

Nothing is published to PyPI. Install from a local clone.

## Connect an assistant (MCP server)

From the repo root, in the same venv:

```
python -m pip install -e redactor
python -m pip install -e mcp-server
```

(Optional exact versions: `python -m pip install -r mcp-server/requirements.lock.txt` first.) Client command: `<repo>\.venv\Scripts\halradar-mcp.exe`, no arguments. Then follow your client's guide. Rules for all clients:

- The API key is issued by hand (`python -m app.cli create-user`, `issue-key` in `backend/`) and must belong to a NON-moderator user. Revoke with `python -m app.cli revoke-key --key-id ID`.
- Put the config in the user-level file. Never commit a project file that holds the key.
- The skill must sit in a folder named `hallucination-radar`.
- Meko is off.

Environment variables of the MCP server:

| Name | Required | Default | Meaning |
|---|---|---|---|
| `HALRADAR_API_KEY` | yes | none | Your key. Sent only to the backend as a Bearer header |
| `HALRADAR_API_URL` | no | `http://127.0.0.1:8000` | Backend URL. `https://` unless the host is `localhost`, `127.0.0.1` or `::1` |
| `HALRADAR_TIMEOUT_SECONDS` | no | `10` | Per request |
| `HALRADAR_REGISTRY_CHECK` | no | `0` | `1` sends package names to pypi.org or registry.npmjs.org |
| `HALRADAR_REQUIRE_ELICITATION` | no | `0` | `1` makes `submit_report` fail if the client cannot ask you |

The steps below are for the backend.

## 1. Get the code

Clone the repository to your machine, then open a terminal in its folder.

## 2. Python 3.12 virtual environment (Windows PowerShell)

```
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

## 3. Install redactor and backend

Use each folder's `requirements.lock.txt`:

```
pip install -r redactor/requirements.lock.txt
pip install -r backend/requirements.lock.txt
```

## 4. Run the tests

Run one at a time:

```
python -m pytest redactor/tests
python -m pytest backend/tests
```

## 5. Create the SQLite database

Copy `.env.example` to `.env`. Keep the SQLite `DATABASE_URL` it gives. Then run Alembic from the folder that holds the Alembic config (see `database/`):

```
alembic upgrade head
```

## Use YugabyteDB Aeon instead of SQLite

Set `DATABASE_URL` in `.env`:

```
postgresql+psycopg://USER:PASSWORD@HOST:5433/DBNAME?sslmode=verify-full
```

- Port is 5433. Aeon needs SSL.
- Install the stock `psycopg` driver (it works with YugabyteDB).
- Aeon Sandbox pauses after 10 idle days.
- UNVERIFIED: Alembic on YugabyteDB, and which Aeon free offer is current. See [research/meko-yugabytedb.md](research/meko-yugabytedb.md).
- Never commit `.env`.
