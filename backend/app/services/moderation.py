"""Moderation workflow: PENDING (default), POTENTIAL, VERIFIED, REJECTED."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import Report, ReportTransition, User
from ..schemas.reports import ModerationRequest
from .reports import add_evidence, evidence_for, not_found


def transition(db: Session, report_id: str, moderator: User, req: ModerationRequest) -> Report:
    """Moderator-only (checked by the route). Writes one report_transitions row."""
    r = db.get(Report, report_id)
    if r is None:
        raise not_found()
    if r.withdrawn_at is not None:
        raise ApiError(409, "report_withdrawn", "The owner withdrew this report.")
    if req.status == r.moderation:
        raise ApiError(409, "no_change", f"The report is already {r.moderation}.")
    if req.status == "VERIFIED" and not (req.evidence or evidence_for(db, r.id)):
        raise ApiError(422, "evidence_required", "VERIFIED needs at least one https evidence link.")
    if req.ai_verdict == "CONFIRMED_HALLUCINATION" and req.status != "VERIFIED":
        raise ApiError(422, "invalid_ai_verdict", "CONFIRMED_HALLUCINATION is only allowed with VERIFIED.")

    add_evidence(db, r.id, req.evidence, moderator)
    db.add(ReportTransition(report_id=r.id, from_state=r.moderation, to_state=req.status,
                            actor_id=moderator.id, reason=req.reason))
    if req.ai_verdict is not None:
        r.ai_verdict = req.ai_verdict
    elif req.status != "VERIFIED" and r.ai_verdict == "CONFIRMED_HALLUCINATION":
        r.ai_verdict = "POTENTIAL_HALLUCINATION"  # keeps the DB CHECK true when leaving VERIFIED
    r.moderation = req.status
    db.commit()
    return r


def history(db: Session, report_id: str):
    return list(db.scalars(select(ReportTransition).where(ReportTransition.report_id == report_id)
                           .order_by(ReportTransition.created_at, ReportTransition.id)))
