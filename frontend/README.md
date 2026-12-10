# Frontend (Phase 5)

React 19 + Vite. Plain JavaScript. No analytics, no external fonts or CDNs, no paid APIs.

```
cd frontend
npm ci
npm run dev        # http://localhost:5173
npm test           # Vitest + Testing Library, fetch is mocked
npm run build      # dist/
```

## Connect to the backend

1. Start the backend with CORS allowed for the page origin (off by default):
   `HALRADAR_CORS_ORIGINS=http://localhost:5173` (exact origins, comma separated, no `*`).
2. Open Settings, type the backend URL and your API key (`python -m app.cli issue-key --handle you`).

`VITE_HALRADAR_API_URL` only sets the default URL shown in Settings (`.env.example`). Never put a key in a `VITE_` variable: it would be baked into the bundle.

## The API key

Held in page memory only. Reloading forgets it. The "Remember for this tab" box stores it in `sessionStorage` (gone when the tab closes). It is never in `localStorage`, a URL, source or a log. Any script on the page could read it: use a key you can revoke.

## Claim lookup

The backend has no check endpoint, so this UI does not decide a verdict. It lists community reports that contain your words, with their moderator status. No match is shown as INSUFFICIENT_EVIDENCE: no report does not mean the claim is false. For a decision rule use the MCP `check_claim` tool.

## Report flow

Draft -> preview (`/v1/consent/preview`) -> read the exact redacted payload -> tick the box -> press Submit (`/v1/reports`). The token is kept in component state only and dropped on use, edit or expiry. Evidence links are not checked. Private is the default.

## Not covered

Moderation actions, key management and browser rendering checks (tests use jsdom).
