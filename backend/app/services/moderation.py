"""Moderation workflow: PENDING (default), POTENTIAL, VERIFIED, REJECTED."""
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import Report, ReportTransition, User, utcnow
from ..schemas.reports import ModerationRequest
from .dedup import dedup_key
from .reports import add_evidence, evidence_for, not_found
from .retry import run_write


VERIFIED_VERDICTS = ("CONFIRMED_HALLUCINATION", "VERIFIED_INFORMATION")


def transition(db: Session, report_id: str, moderator: User, req: ModerationRequest) -> Report:
    """Run `_transition` and retry the whole transaction on a 40001/40P01 database error."""
    return run_write(db, lambda: _transition(db, report_id, moderator, req))


def _transition(db: Session, report_id: str, moderator: User, req: ModerationRequest) -> Report:
    """Moderator-only (checked by the route). Writes one report_transitions row.

    The state change is a compare-and-set UPDATE (WHERE moderation = <state we read>), so two
    moderators acting at once cannot both succeed or record a wrong from_state: the loser
    gets 409. REJECTED clears dedup_key; leaving REJECTED sets it again, which fails with 409
    if another active report has taken the same key meanwhile.
    """
    r = db.get(Report, report_id)
    if r is None:
        raise not_found()
    if r.withdrawn_at is not None:
        raise ApiError(409, "report_withdrawn", "The owner withdrew this report.")
    if req.status == r.moderation:
        raise ApiError(409, "no_change", f"The report is already {r.moderation}.")
    if req.status == "VERIFIED":
        if r.owner_id == moderator.id:
            raise ApiError(403, "self_verification", "A moderator cannot verify their own report.")
        if req.ai_verdict not in VERIFIED_VERDICTS:
            raise ApiError(422, "verdict_required",
                           "VERIFIED needs ai_verdict CONFIRMED_HALLUCINATION or VERIFIED_INFORMATION.")
    if req.status == "VERIFIED" and not (req.evidence or evidence_for(db, r.id)):
        raise ApiError(422, "evidence_required", "VERIFIED needs at least one https evidence link.")
    if req.ai_verdict == "CONFIRMED_HALLUCINATION" and req.status != "VERIFIED":
        raise ApiError(422, "invalid_ai_verdict", "CONFIRMED_HALLUCINATION is only allowed with VERIFIED.")

    old = r.moderation
    values = {
        "moderation": req.status,
        "dedup_key": None if req.status == "REJECTED" else dedup_key(r.fingerprint, r.visibility, r.owner_id),
        "updated_at": utcnow(),
    }
    if req.ai_verdict is not None:
        values["ai_verdict"] = req.ai_verdict
    elif req.status != "VERIFIED" and r.ai_verdict == "CONFIRMED_HALLUCINATION":
        values["ai_verdict"] = "POTENTIAL_HALLUCINATION"  # keeps the DB CHECK true when leaving VERIFIED
    try:
        res = db.execute(update(Report).where(Report.id == r.id, Report.moderation == old,
                                              Report.withdrawn_at.is_(None)).values(**values))
    except IntegrityError as exc:
        db.rollback()
        if "dedup_key" in str(exc.orig):
            raise ApiError(409, "duplicate_active", "Another active report already has the same claim.") from None
        raise ApiError(409, "conflict", "The change could not be stored.") from None
    if res.rowcount != 1:
        db.rollback()
        raise ApiError(409, "conflict", "The report changed while you were editing it. Reload and retry.")
    add_evidence(db, r.id, req.evidence, moderator)
    db.add(ReportTransition(report_id=r.id, from_state=old, to_state=req.status,
                            actor_id=moderator.id, reason=req.reason))
    db.commit()
    db.refresh(r)
    return r


def history(db: Session, report_id: str):
    return list(db.scalars(select(ReportTransition).where(ReportTransition.report_id == report_id)
                           .order_by(ReportTransition.created_at, ReportTransition.id)))
