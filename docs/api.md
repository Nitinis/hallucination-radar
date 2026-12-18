# API (Phase 3)

Real endpoints only. Run: `uvicorn app.main:create_app --factory` (from `backend/`, after `alembic upgrade head`).
`/docs` and `/openapi.json` are off unless `HALRADAR_ENABLE_DOCS=true`.

## Auth

`Authorization: Bearer <key>` on every `/v1` route. Keys are hand-issued:

```
python -m app.cli create-user --handle alice [--moderator]
python -m app.cli issue-key --handle alice [--label laptop]   # prints the key once
```

Only the SHA-256 of a key is stored. Revoked keys and disabled users get the same 401 as a wrong key. The moderator flag is read from the `users` table only.

## Errors

One shape, no stack traces, SQL or submitted values:

```json
{"error": {"code": "not_found", "message": "Not found.", "details": []}}
```

Codes: `busy` 503 (the database asked for a retry, SQLSTATE 40001/40P01; the server already retried 3 times; send the request again), `unauthorized` 401, `forbidden` 403 (also `self_verification`), `not_found` 404, `conflict`/`no_change`/`report_withdrawn`/`duplicate_active` 409, `payload_too_large` 413 (body cap 32 KB, `HALRADAR_MAX_BODY_BYTES`), `validation_error` 422 (`details` has loc/type/msg only; also `verdict_required`, `evidence_required`, `invalid_ai_verdict`, `invalid_evidence_url`, `redaction_failed`, `redacted_payload_invalid`), `rate_limited` 429 (with `Retry-After`), `internal_error` 500. Consent failures are 403: `consent_required`, `consent_invalid`, `consent_expired`, `consent_used`, `consent_mismatch`.

## Endpoints

| Method and path | Who | What |
|---|---|---|
| `GET /healthz` | anyone | `{"status":"ok"}` |
| `POST /v1/consent/preview` | user | Redacts a draft, returns the exact payload, `payload_hash`, redaction counts and a `consent_token` |
| `POST /v1/reports` | user | Stores a report. Needs `consent_token` and the same payload. 201 new, 200 duplicate |
| `GET /v1/reports` | user | Search. Public reports plus your own |
| `GET /v1/reports/mine` | user | Your own reports (not withdrawn) |
| `GET /v1/reports/{id}` | user | One report. Private ones of others: 404 |
| `DELETE /v1/reports/{id}` | owner | Withdraw: overwrite content in place (see Withdrawal) |
| `GET /v1/keys` | user | Your keys: id, label, dates. Never the key or its hash |
| `DELETE /v1/keys/{id}` | user | Revoke one of your own keys. Fails the next request that uses it |
| `POST /v1/reports/{id}/moderation` | moderator | Change moderation state |
| `GET /v1/reports/{id}/transitions` | owner, moderator | Audit trail |

## Consent flow

1. `POST /v1/consent/preview` with `{"draft": {...}}`.
2. Show `payload` to the user. Ask yes or no.
3. `POST /v1/reports` with `{"consent_token": "...", "payload": <payload from step 1>}`.

Text cleaning: in every text field, query filter and moderator reason, control characters (including NUL), line/paragraph separators and invisible format characters (bidi overrides, zero-width marks; the joiner U+200D is kept) are removed. Evidence URLs containing any of those, or spaces, are rejected. Evidence URLs must also have a valid port and must not point to localhost or to loopback, private, link-local, reserved or multicast addresses. Ids in paths must match `[A-Za-z0-9_-]` (max 64), else 422.

Draft fields (unknown fields are rejected, so no transcript field exists): `claim` (1 KB), `summary` (4 KB, counted in bytes), `wrong_fact`, `correct_fact` (1 KB each), `library`, `language`, `library_version`, `tool_name`, `model_name`, `visibility` (`private` default, or `public`), `ai_verdict`, `ai_confidence` (0 to 1), `evidence` (up to 5 of `{url, kind, note}`; https only, no credentials in the URL).

Every free-text field, including evidence URLs and notes, goes through `halradar_redact`. Caps are checked again after redaction. The response lists redaction counts by type, never values. The token is single use, valid 10 minutes (`HALRADAR_CONSENT_TTL_SECONDS`), bound to the user and `payload_hash`, and stored only as a hash. A payload that differs from the preview is rejected and burns the token. Redaction runs again on submit before anything is stored.

## Two separate judgements

| Field | Meaning | Set by |
|---|---|---|
| `moderation_status` | `PENDING` (default), `POTENTIAL`, `VERIFIED`, `REJECTED`. The only human verification. `human_verified` is true only for `VERIFIED` | Moderators |
| `ai_verdict` + `ai_confidence` | The submitter's AI analysis: `CONFIRMED_HALLUCINATION`, `POTENTIAL_HALLUCINATION`, `VERIFIED_INFORMATION`, `INSUFFICIENT_EVIDENCE`. `ai_confidence_label` is "AI-estimated, not proof" | Submitter |

`CONFIRMED_HALLUCINATION` is refused on submit and allowed only while moderation is `VERIFIED` (also enforced by a database CHECK). A moderator may set it in the same call that moves a report to `VERIFIED`. Leaving `VERIFIED` turns it into `POTENTIAL_HALLUCINATION`.

## Moderation

`POST /v1/reports/{id}/moderation` with `{"status", "reason" (1 to 1000 chars), "evidence": [...], "ai_verdict": optional}`. Any state can move to any other different state. `VERIFIED` needs at least one https evidence link (already on the report or sent in this call). `VERIFIED` also needs the moderator to send `ai_verdict` `CONFIRMED_HALLUCINATION` or `VERIFIED_INFORMATION` (else 422 `verdict_required`), and a moderator cannot verify a report they own (403 `self_verification`; other moves on their own report are allowed). Each change writes a `report_transitions` row with actor and reason (reason is redacted). Non-moderators get 403. Withdrawn reports return 409.

## Deduplication

Fingerprint = SHA-256 of `library | library_version | claim`. Library and version are stripped and lowercased. The claim is NFKC-normalised, casefolded, stripped of punctuation, with whitespace collapsed. A submit whose fingerprint matches a report that is not `REJECTED`, not withdrawn, and visible to the caller (public, or the caller's own) returns that report with `duplicate: true` (HTTP 200) and adds 1 to its `duplicate_count`. No new row is made. Private reports of other users never match, so a submit cannot probe for them.

The rule is enforced by the database: `reports.dedup_key` is UNIQUE. It holds a hash of the fingerprint plus a scope (one shared scope for public reports, one per owner for private ones) and is NULL for REJECTED or withdrawn reports, so repeats of those are allowed (NULLs never collide, on SQLite and PostgreSQL/YugabyteDB alike). If two identical submits race, the loser's insert fails, its transaction is rolled back and run again, and it comes back as `duplicate: true`. Moving a REJECTED report back to an active state returns 409 `duplicate_active` if another active copy exists. Moderation changes are compare-and-set: a stale write gets 409 `conflict`.

## Search

`GET /v1/reports` query: `library`, `language` (case-insensitive exact), `version` (exact), `moderation_status`, `ai_verdict`, `q` (case-insensitive substring over claim, wrong/correct fact, summary, library; `%` and `_` are literal), `limit` (1 to 50, default 20), `offset`. Returns `{items, total, limit, offset}`, newest first. Withdrawn reports are never listed.

## Visibility

Private reports are visible to the owner and moderators. Everyone else gets 404, the same as for a missing id. **REJECTED reports are treated the same way**: only the owner and moderators can get them; they never appear in other users' lists or search. Public reports are visible to all signed-in users, labelled by `moderation_status` (a `PENDING` public report is an unverified community claim). Withdrawn reports return 404 to everyone (owner and moderators too), and never appear in lists or search.

## Withdrawal

`DELETE /v1/reports/{id}` is **anonymisation in place**, not row deletion. It overwrites claim and summary with `[withdrawn]`, clears every other text field, the payload hash, fingerprint and dedup key, deletes the evidence rows, clears moderator reasons on the audit rows, and deletes the owner's consent tokens for that payload. The row stays with its id, owner, timestamps, moderation state, AI verdict and counters.

`meko_memory_id` is kept on purpose, so a later Meko sync can find and delete the remote copy (no Meko code exists yet). This is **not a claim of complete erasure**. Old values can remain in database backups and replicas, in storage pages the database has not yet reclaimed (SQLite free pages, WAL; YugabyteDB compaction), and in any copy a reader already took while the report was visible. Nothing here deletes those. A hard delete of the row would not change that. If Meko is ever enabled, its copy must be deleted separately (not built).

## API keys

`GET /v1/keys` lists your keys (id, label, created, last used, revoked). `DELETE /v1/keys/{id}` revokes one; auth reads the database on every request, so the next request with that key gets 401. Another user's key id gives 404. Admin side: `python -m app.cli list-keys --handle X`, `revoke-key --key-id ID`, `revoke-key --handle X --all`. `issue-key` prints a key id (to revoke by) and the key once.

## Database retries

Write routes (submit, moderation, withdraw, key revoke, consent preview) run as one retryable transaction. SQLSTATE 40001 (serialization failure) and 40P01 (deadlock) roll back and retry up to 3 times with a short random pause, then answer 503 `busy`. A unique-key race on submit is retried once and ends as `duplicate: true`. Which code a given race produces on YugabyteDB depends on its isolation level: UNVERIFIED, no server was available. The `last_used_at` update on a key is best effort and never fails a request. Expired consent tokens (over 1 hour old) are deleted when a new preview is issued. Timestamps always carry a UTC offset.

## Rate limits

`POST /v1/consent/preview`: 20 per minute per user. `POST /v1/reports`: 10 per minute per user. Counters live in process memory, so they are per process: several workers each count alone, and a restart resets them. Env: `HALRADAR_PREVIEW_RATE_PER_MIN`, `HALRADAR_SUBMIT_RATE_PER_MIN`.

## Not built yet

Meko search, anonymous reads.

## CORS (for the browser frontend)

Off by default. Set `HALRADAR_CORS_ORIGINS` to a comma list of exact origins (for example `http://localhost:5173`) to let that page call the API from a browser. `*` is refused at startup. Methods GET, POST, DELETE; headers Authorization and Content-Type; no cookies; `Retry-After` is exposed. CORS does not change who may read what: every `/v1` route still needs a key.
