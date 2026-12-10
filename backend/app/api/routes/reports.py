from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Path, Query, Response
from sqlalchemy.orm import Session

from ...api.deps import get_db
from ...api.limits import rate_limited
from ...auth import get_current_user, require_moderator
from ...errors import ApiError
from ...models import User, as_utc
from ...schemas.reports import (
    AiVerdict, ModerationRequest, ModerationStatus, ReportOut, ReportPage, SubmitReport, SubmitResult,
    TransitionOut, clean_text, parse_https_url,
)
from ...services import moderation, redaction, reports

router = APIRouter(prefix="/v1/reports", tags=["reports"])

# Ids are UUIDs. Anything else (NUL, spaces, long text) is refused before it reaches the database.
ReportId = Annotated[str, Path(max_length=64, pattern=r"^[A-Za-z0-9_-]+$")]


def _c(v: Optional[str]) -> Optional[str]:
    """Strip control and format characters from a filter value (PostgreSQL refuses NUL)."""
    return (clean_text(v).strip() or None) if v else None


@router.post("", response_model=SubmitResult, status_code=201)
def submit(body: SubmitReport, response: Response, user: User = Depends(rate_limited("submit")),
           db: Session = Depends(get_db)):
    """Needs a consent_token from /v1/consent/preview and the same redacted payload."""
    prepared = redaction.prepare(body.payload)  # redact again before storing
    report, duplicate = reports.submit(db, user, body.consent_token, prepared)
    if duplicate:
        response.status_code = 200
    return SubmitResult(duplicate=duplicate, report=reports.to_out(db, report, user))


@router.get("", response_model=ReportPage)
def list_reports(
    library: Optional[str] = Query(None, max_length=128),
    language: Optional[str] = Query(None, max_length=32),
    version: Optional[str] = Query(None, max_length=64),
    moderation_status: Optional[ModerationStatus] = None,
    ai_verdict: Optional[AiVerdict] = None,
    q: Optional[str] = Query(None, min_length=1, max_length=200),
    limit: int = Query(reports.DEFAULT_PAGE_SIZE, ge=1, le=reports.MAX_PAGE_SIZE),
    offset: int = Query(0, ge=0, le=100_000),
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    rows, total, limit, offset = reports.search(
        db, user, library=_c(library), language=_c(language), version=_c(version),
        moderation_status=moderation_status, ai_verdict=ai_verdict, q=_c(q), limit=limit, offset=offset)
    return ReportPage(items=[reports.to_out(db, r, user) for r in rows], total=total, limit=limit, offset=offset)


@router.get("/mine", response_model=ReportPage)
def my_reports(limit: int = Query(reports.DEFAULT_PAGE_SIZE, ge=1, le=reports.MAX_PAGE_SIZE),
               offset: int = Query(0, ge=0, le=100_000),
               user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows, total, limit, offset = reports.search(db, user, mine_only=True, limit=limit, offset=offset)
    return ReportPage(items=[reports.to_out(db, r, user) for r in rows], total=total, limit=limit, offset=offset)


@router.get("/{report_id}", response_model=ReportOut)
def get_report(report_id: ReportId, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return reports.to_out(db, reports.get_visible(db, report_id, user), user)


@router.delete("/{report_id}", response_model=ReportOut)
def withdraw_report(report_id: ReportId, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return reports.to_out(db, reports.withdraw(db, report_id, user), user)


@router.post("/{report_id}/moderation", response_model=ReportOut)
def moderate(report_id: ReportId, body: ModerationRequest, moderator: User = Depends(require_moderator),
             db: Session = Depends(get_db)):
    body.reason = redaction.scrub_text(body.reason)
    for ev in body.evidence:
        ev.url = redaction.scrub_text(ev.url)  # a URL query can carry a token
        try:
            parse_https_url(ev.url)
        except ValueError:
            raise ApiError(422, "invalid_evidence_url", "Evidence URL must be https and hold no secrets.") from None
        if ev.note:
            ev.note = redaction.scrub_text(ev.note)
    return reports.to_out(db, moderation.transition(db, report_id, moderator, body), moderator)


@router.get("/{report_id}/transitions", response_model=list[TransitionOut])
def report_transitions(report_id: ReportId, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Audit trail. Owner and moderators only; everyone else gets 404."""
    r = reports.get_visible(db, report_id, user)
    if r.owner_id != user.id and not user.is_moderator:
        raise reports.not_found()
    return [TransitionOut(id=t.id, from_state=t.from_state, to_state=t.to_state, actor_id=t.actor_id,
                          reason=t.reason, created_at=as_utc(t.created_at)) for t in moderation.history(db, report_id)]
