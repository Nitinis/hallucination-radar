# Frontend (Phase 5)

React 19 + Vite, plain JavaScript. No analytics, no external fonts or CDNs, no paid APIs. Needs Node.js 24 (jsdom 31 asks for 24.15 or newer; an older 24.x only warns).

## Run it (Windows PowerShell)

Start the backend first, in its own terminal, from `backend/` with the venv active and the database migrated (full steps: [docs/installation.md](../docs/installation.md)). CORS must allow the page origin:

```
$env:HALRADAR_CORS_ORIGINS = "http://localhost:5173"
python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000
```

Make a key in `backend/` (same venv and `DATABASE_URL`): `python -m app.cli create-user --handle you`, then `python -m app.cli issue-key --handle you`. The key is printed once.

Then the frontend, in a second terminal:

```
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173` (not `127.0.0.1:5173`: the CORS origin must match the address bar exactly). In Settings type `http://127.0.0.1:8000` and the key, then Save.

bash: `HALRADAR_CORS_ORIGINS=http://localhost:5173 python -m uvicorn ...`.

Other commands: `npm test` (Vitest, fetch is mocked), `npm run build` (writes `dist/`), `npm run preview`.

## Which backend the page may call (CSP)

`index.html` carries a Content-Security-Policy. Its `connect-src` is `'self'`, `http://127.0.0.1:8000`, `http://localhost:8000` and, if set when you build or start Vite, the origin of `VITE_HALRADAR_API_URL` (see `.env.example`, `csp.js`). To use another backend, for example `https://radar.example.org`:

```
$env:VITE_HALRADAR_API_URL = "https://radar.example.org"
npm run build
```

and add the page's origin to the backend's `HALRADAR_CORS_ORIGINS`. A backend that is not in that list is blocked by the browser, whatever you type in Settings. The same variable is also the default URL shown in Settings. Never put a key in a `VITE_` variable: it would be baked into the bundle. A meta tag cannot set `frame-ancestors`; send that as a real header if you host the build.

## The API key

Held in page memory only. Reloading forgets it. The "Remember for this tab" box stores it in `sessionStorage` (gone when the tab closes). It is never in `localStorage`, a URL, source or a log. The key is only sent over https, or over http to `localhost`, `127.0.0.1` or `[::1]`; any other http URL is refused before the request. Any script on the page could read the key: use a key you can revoke (`python -m app.cli revoke-key --key-id ID`).

## Claim lookup

The backend has no check endpoint, so this UI does not decide a verdict. It lists community reports that contain your words, with their moderator status. No match is shown as INSUFFICIENT_EVIDENCE: no report does not mean the claim is false. For a decision rule use the MCP `check_claim` tool.

## Report flow

Draft -> preview (`/v1/consent/preview`) -> read the exact redacted payload -> tick the box -> press Submit (`/v1/reports`). The token is kept in component state only and dropped on use, edit or expiry. Evidence links are not checked. Private is the default.

## Not covered

Moderation actions, key management, and real-browser checks (tests use jsdom).
