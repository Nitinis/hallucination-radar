from datetime import datetime

from pydantic import BaseModel

from .reports import DraftReport, Strict


class PreviewRequest(Strict):
    draft: DraftReport


class RedactionSummary(BaseModel):
    total: int
    by_type: dict[str, int]  # counts only, never values


class PreviewResponse(BaseModel):
    payload: DraftReport       # the exact redacted payload to send to POST /v1/reports
    payload_hash: str
    redactions: RedactionSummary
    consent_token: str         # single use, bound to this user and payload_hash
    expires_at: datetime
    instruction_to_assistant: str = (
        "Show payload verbatim to the user and ask for a yes or no. "
        "Do not submit without a yes."
    )
