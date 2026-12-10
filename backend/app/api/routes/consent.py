from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from ...api.deps import get_db
from ...api.limits import rate_limited
from ...models import User
from ...schemas.consent import PreviewRequest, PreviewResponse, RedactionSummary
from ...services import consent, redaction

router = APIRouter(prefix="/v1/consent", tags=["consent"])


@router.post("/preview", response_model=PreviewResponse)
def preview(body: PreviewRequest, request: Request, response: Response, user: User = Depends(rate_limited("preview")),
            db: Session = Depends(get_db)):
    """Redact the draft and return the exact payload to send, plus a single-use consent token."""
    response.headers["Cache-Control"] = "no-store"  # the response carries a consent token
    prepared = redaction.prepare(body.draft)
    token, expires = consent.issue(db, user, prepared.payload_hash, request.app.state.settings.consent_ttl_seconds)
    return PreviewResponse(
        payload=prepared.draft, payload_hash=prepared.payload_hash,
        redactions=RedactionSummary(total=prepared.total, by_type=prepared.by_type),
        consent_token=token, expires_at=expires,
    )
