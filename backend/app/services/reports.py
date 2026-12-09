"""Report create / read / list / withdraw. All visibility rules live here."""
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import Report, ReportEvidence, User, utcnow
from ..schemas.reports import (
    DraftReport, EvidenceOut, ReportOut, url_domain,
)
from .dedup import fingerprint

MAX_PAGE_SIZE = 50
DEFAULT_PAGE_SIZE = 20


def not_found() -> ApiError:
    return ApiError(404, "not_found", "Not found.")


def evidence_for(db: Session, report_id: str) -> list[ReportEvidence]:
    return list(db.scalars(
        select(ReportEvidence).where(ReportEvidence.report_id == report_id).order_by(ReportEvidence.added_at, ReportEvidence.id)
    ))


def to_out(db: Session, r: Report, viewer: User) -> ReportOut:
    return ReportOut(
        id=r.id, visibility=r.visibility, moderation_status=r.moderation,
        human_verified=r.moderation == "VERIFIED", ai_verdict=r.ai_verdict,
        ai_confidence=r.ai_confidence, claim=r.claim, wrong_fact=r.wrong_fact,
        correct_fact=r.correct_fact, summary=r.summary, library=r.library, language=r.language,
        library_version=r.library_version, tool_name=r.tool_name, model_name=r.model_name,
        evidence=[EvidenceOut(url=e.url, domain=e.domain, kind=e.kind, note=e.note) for e in evidence_for(db, r.id)],
        duplicate_count=r.duplicate_count, redaction_count=r.redaction_count,
        is_mine=r.owner_id == viewer.id, created_at=r.created_at, updated_at=r.updated_at,
        withdrawn_at=r.withdrawn_at,
    )


def _can_see(r: Report, viewer: User) -> bool:
    if r.owner_id == viewer.id or viewer.is_moderator:
        return True
    return r.visibility == "public" and r.withdrawn_at is None


def get_visible(db: Session, report_id: str, viewer: User) -> Report:
    """Private (or withdrawn) reports of others look exactly like missing ones: 404."""
    r = db.get(Report, report_id)
    if r is None or not _can_see(r, viewer):
        raise not_found()
    return r


def add_evidence(db: Session, report_id: str, items, actor: User) -> None:
    for ev in items:
        db.add(ReportEvidence(report_id=report_id, url=ev.url, domain=url_domain(ev.url), kind=ev.kind,
                              note=ev.note, added_by=actor.id))


def create_or_dedupe(db: Session, user: User, draft: DraftReport, payload_hash: str,
                     redaction_count: int) -> tuple[Report, bool]:
    """Return (report, duplicate). Not committed.

    A duplicate is a non-rejected, non-withdrawn report with the same fingerprint that the
    caller may see (public, or their own). Private reports of others never match, so a
    submit cannot be used to probe for them.

    shortcut: no unique index on the fingerprint (rejected reports may repeat), so two
    simultaneous identical submits can both insert. Acceptable for MVP volume.
    """
    fp = fingerprint(draft.library, draft.library_version, draft.claim)
    existing = db.scalar(
        select(Report)
        .where(Report.fingerprint == fp, Report.moderation != "REJECTED", Report.withdrawn_at.is_(None),
               or_(Report.visibility == "public", Report.owner_id == user.id))
        .order_by(Report.created_at, Report.id)
        .limit(1)
    )
    if existing is not None:
        db.execute(update(Report).where(Report.id == existing.id)
                   .values(duplicate_count=Report.duplicate_count + 1))
        db.refresh(existing)
        return existing, True
    r = Report(
        owner_id=user.id, visibility=draft.visibility, moderation="PENDING", ai_verdict=draft.ai_verdict,
        ai_confidence=draft.ai_confidence, claim=draft.claim, wrong_fact=draft.wrong_fact,
        correct_fact=draft.correct_fact, library=draft.library, language=draft.language,
        library_version=draft.library_version, tool_name=draft.tool_name, model_name=draft.model_name,
        summary=draft.summary, redaction_count=redaction_count, payload_hash=payload_hash,
        fingerprint=fp, duplicate_count=0,
    )
    db.add(r)
    db.flush()
    add_evidence(db, r.id, draft.evidence, user)
    return r, False


def _like(col, q: str):
    return func.lower(col).contains(q.lower(), autoescape=True)


def search(db: Session, viewer: User, *, mine_only: bool = False, library=None, language=None, version=None,
           moderation_status=None, ai_verdict=None, q=None, limit=DEFAULT_PAGE_SIZE, offset=0):
    """Public reports plus the caller's own. Never private reports of others. ORM only."""
    limit = max(1, min(limit, MAX_PAGE_SIZE))
    offset = max(0, offset)
    cond = [Report.withdrawn_at.is_(None)]
    if mine_only:
        cond.append(Report.owner_id == viewer.id)
    else:
        cond.append(or_(Report.visibility == "public", Report.owner_id == viewer.id))
    if library:
        cond.append(func.lower(Report.library) == library.lower())
    if language:
        cond.append(func.lower(Report.language) == language.lower())
    if version:
        cond.append(Report.library_version == version)
    if moderation_status:
        cond.append(Report.moderation == moderation_status)
    if ai_verdict:
        cond.append(Report.ai_verdict == ai_verdict)
    if q:
        cond.append(or_(*(_like(c, q) for c in (Report.claim, Report.wrong_fact, Report.correct_fact,
                                                Report.summary, Report.library))))
    total = db.scalar(select(func.count()).select_from(Report).where(*cond)) or 0
    rows = db.scalars(select(Report).where(*cond).order_by(Report.created_at.desc(), Report.id)
                      .limit(limit).offset(offset)).all()
    return rows, total, limit, offset


def withdraw(db: Session, report_id: str, user: User) -> Report:
    """Owner only. Others (even moderators) get 404. Soft delete: see docs/api.md."""
    r = db.get(Report, report_id)
    if r is None or r.owner_id != user.id:
        raise not_found()
    if r.withdrawn_at is None:
        r.withdrawn_at = utcnow()
        db.commit()
    return r
