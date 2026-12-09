# Database schema

Source of truth: `backend/app/models/tables.py`. Migrations: `0001_initial_schema.py`, `0002_moderation_ai_verdict_dedup_consent.py`, `0003_dedup_unique_withdrawal_scrub.py` (same folder).
Portable types only: `String(36)` app-made UUIDs, `DateTime(timezone=True)` (UTC), `JSON`, `Boolean`, enums as `String` + CHECK.

| Table | Columns (key ones) | Constraints |
|---|---|---|
| `users` | id, handle (unique), auth_provider, is_moderator, created_at, disabled_at | |
| `api_keys` | id, user_id FK, key_hash (SHA-256 hex, unique), label, created_at, revoked_at, last_used_at | No plain key column |
| `reports` | id, owner_id FK, visibility, moderation (PENDING/POTENTIAL/VERIFIED/REJECTED), ai_verdict, ai_confidence (0-1), claim, wrong_fact, correct_fact, library, language, library_version, tool_name, model_name, summary, redaction_count, payload_hash, fingerprint, dedup_key (UNIQUE, NULL when rejected/withdrawn), duplicate_count, meko_memory_id, created_at, updated_at, withdrawn_at | CHECK visibility, moderation, ai_verdict, ai_confidence range; CHECK `ai_verdict <> 'CONFIRMED_HALLUCINATION' OR moderation = 'VERIFIED'`; indexes (moderation, visibility), (owner_id), (library, library_version), (fingerprint) |
| `report_evidence` | id, report_id FK, url, domain, kind, note, added_by FK, added_at | CHECK kind in docs/changelog/registry/repro; CHECK url starts with `https://` |
| `report_transitions` | id, report_id FK, from_state, to_state, actor_id FK, reason, created_at | CHECK states; append-only by convention (app must not update/delete) |
| `consent_tokens` | id, user_id FK, token_hash (SHA-256, unique), payload_hash, expires_at, used_at | Token itself never stored |
| `meko_sync` | id, report_id FK (unique), state, last_error_code, attempted_at | CHECK state in pending/synced/failed/quota |
| `search_cache` | id, query_hash (unique), result_ids (JSON), source, created_at, expires_at | CHECK source in meko/database |
| `usage_counters` | name (PK), count, updated_at | |

Notes
- Length caps (claim 1 KB, summary 4 KB) are enforced by the API layer, not the DB.
- Foreign keys are not `ON DELETE CASCADE`; the app deletes children first.
- Alembic runs with `render_as_batch=True` (needed for SQLite, harmless on PostgreSQL).
- Migration on YugabyteDB is UNVERIFIED until tests run with `YUGABYTE_TEST_DATABASE_URL`.
