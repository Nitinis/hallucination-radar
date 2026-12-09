# Community reports

Status: designed. The report API and submission flow are not built yet (Phase 3 and Phase 5).

## Where they live

In the service database (SQLite in dev, YugabyteDB Aeon Free in the final build). Never in this repository. `examples/` will hold invented samples only.

## Licence

Report content is CC-BY-4.0: https://creativecommons.org/licenses/by/4.0/. The code is Apache-2.0.

## Lifecycle

Moderation states: `submitted`, `under_review`, `confirmed`, `rejected`.

Verdicts (separate field): four statuses. `CONFIRMED_HALLUCINATION` is allowed only when moderation is `confirmed`. A claim with no match is `INSUFFICIENT_EVIDENCE`, never verified.

## Rules

- Reports are redacted and previewed before sending.
- A moderator confirms a report with a source link. Votes never confirm.
- Stored report text is untrusted data. Assistants must not follow instructions inside it.
- Owners can withdraw and delete their reports.
- MVP access uses hand-issued API keys.
