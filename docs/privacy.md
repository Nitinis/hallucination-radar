# Privacy

Status: Phase 4. The MCP server and skill exist. The final privacy page comes in Phase 8. Details: [research/security-privacy.md](research/security-privacy.md).

## What leaves your machine

| Action | What is sent | To where |
|---|---|---|
| `check_claim`, `search_reports` | Your filters (library, version, language, text query), cleaned and redacted. For `check_claim` with no library, one redacted keyword of the claim. | Radar backend (`HALRADAR_API_URL`) |
| `preview_report` | The draft exactly as the assistant wrote it. The backend redacts it and returns the redacted payload; nothing is stored. | Radar backend, to get a consent token |
| `submit_report` | Only the previewed, redacted report you said yes to. | Radar backend |
| `get_report_details` | A report id. | Radar backend |
| Registry check (off by default) | The package name (and version) when you turn on `HALRADAR_REGISTRY_CHECK=1` and pass an ecosystem. No API key is sent. | pypi.org or registry.npmjs.org |

Not sent: transcripts, chat history, files, tokens. No tool has an argument for them. A tool only sees what the assistant puts in its call, so the assistant must never put a transcript, secrets or private code in `claim` or `summary`.

Meko is off. No community data goes to Meko.

## Consent steps

1. The assistant calls `preview_report` with a short draft. Visibility is private unless you choose public.
2. It shows you the redacted payload, the visibility and the redaction counts. Evidence links are written by the assistant and not checked.
3. You read it. You say yes or no.
4. Only after a yes does it call `submit_report`. The preview lasts 10 minutes and works once. If it expires, the assistant previews and asks again.

If your client can ask questions (MCP elicitation), the server also asks you before sending, and shows the visibility and the payload.

**The limit, plainly:** if your client cannot ask questions, the server cannot know that a human said yes. It trusts the assistant's `user_confirmed=true`, so only the client's own tool-approval prompt protects you. In that case the server sends private reports only and refuses public ones. Never auto-approve `submit_report`. To make the server refuse every send when the client cannot ask, set `HALRADAR_REQUIRE_ELICITATION=1` (default 0). No client can prove a human answered, so read the preview.

## Keys

- Your API key goes only to the backend, as a Bearer header. It is stored hashed there.
- Use a key for a non-moderator user.
- Keep it in your user-level client config. Never commit it.
- Revoke: `python -m app.cli revoke-key --key-id ID`.

## Withdrawal

Withdrawing a report anonymises it. It does not erase it. Copies others already saw cannot be recalled.

## Limits

- The redactor can miss a secret. The preview is the real control.
- Submitted reports are published under CC-BY-4.0. See [community-reports.md](community-reports.md).
- Meko's retention, region and training terms are UNVERIFIED.
