# Privacy

Status: design intent. The consent flow is not built yet (MCP server, Phase 5). The final privacy page comes in Phase 8. Details: [research/security-privacy.md](research/security-privacy.md).

## Rules

- Nothing leaves your machine without a preview and your consent.
- Secrets are removed on your machine (rule-based redactor), then checked again by the backend.
- Only a short summary is sent, not a full chat. Cap: 4 KB.
- The preview names where the data goes.
- Only the backend holds the Meko key and the database URL.
- API keys are stored as hashes.
- You can delete your reports.

## Limits

- The redactor can miss a secret. The preview is the real control. Read it.
- Meko's retention, region and training terms are UNVERIFIED. Meko is off by default and gets no community data until its terms allow it.

## Licence of reports

Submitted reports are published under CC-BY-4.0. See [community-reports.md](community-reports.md).
