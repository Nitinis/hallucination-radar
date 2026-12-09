# Installation (what exists after Phase 2)

Only the redactor, backend and database migrations exist. The MCP server, skill, adapters and frontend are not built yet. There is nothing to install for them.

Nothing is published to PyPI. Install from a local clone.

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
