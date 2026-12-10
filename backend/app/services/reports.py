"""Report create / read / list / withdraw. All visibility rules live here."""
from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import ConsentToken, Report, ReportEvidence, ReportTransition, User, as_utc, utcnow
from ..schemas.reports import (
    DraftReport, EvidenceOut, ReportOut, url_domain,
)
from . import consent
from .dedup import dedup_key, fingerprint
from .retry import run_write

WITHDRAWN_TEXT = "[withdrawn]"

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
        is_mine=r.owner_id == viewer.id, created_at=as_utc(r.created_at), updated_at=as_utc(r.updated_at),
        withdrawn_at=as_utc(r.withdrawn_at) if r.withdrawn_at else None,
    )


def _can_see(r: Report, viewer: User) -> bool:
    if r.withdrawn_at is not None:  # withdrawn reports are gone for everyone, owner included
        return False
    if r.owner_id == viewer.id or viewer.is_moderator:
        return True
    return r.visibility == "public" and r.moderation != "REJECTED"  # rejected: owner and moderators only


def get_visible(db: Session, report_id: str, viewer: User) -> Report:
    """Private reports of others, and withdrawn reports, look exactly like missing ones: 404."""
    r = db.get(Report, report_id)
    if r is None or not _can_see(r, viewer):
        raise not_found()
    return r


def add_evidence(db: Session, report_id: str, items, actor: User) -> None:
    for ev in items:
        db.add(ReportEvidence(report_id=report_id, url=ev.url, domain=url_domain(ev.url), kind=ev.kind,
                              note=ev.note, added_by=actor.id))


def find_existing(db: Session, user: User, fp: str) -> Report | None:
    """The active report this user's submit would duplicate: a public one, or their own private one.

    Private reports of others never match, so a submit cannot probe for them.
    """
    keys = [dedup_key(fp, "public", user.id), dedup_key(fp, "private", user.id)]
    return db.scalar(select(Report).where(Report.dedup_key.in_(keys)).order_by(Report.created_at, Report.id).limit(1))


def submit(db: Session, user: User, raw_token: str | None, prepared) -> tuple[Report, bool]:
    """Consume the consent token and store the report, or bump the existing duplicate. Commits.

    Concurrency: reports.dedup_key is UNIQUE. If two identical submits race past find_existing,
    the loser's INSERT fails; its transaction (token use included) is rolled back and run once
    more, and now finds the winner's row, so it is reported as a duplicate. A database
    serialization failure (SQLSTATE 40001/40P01) retries the same way, up to 3 times, then 503.
    """
    def attempt():
        consent.consume(db, user, raw_token, prepared.payload_hash)
        report, duplicate = create_or_dedupe(db, user, prepared.draft, prepared.payload_hash, prepared.total)
        db.commit()
        return report, duplicate

    try:
        return run_write(db, attempt, retry_integrity=True)
    except IntegrityError:
        raise ApiError(409, "conflict", "The report could not be stored. Try again.") from None


def create_or_dedupe(db: Session, user: User, draft: DraftReport, payload_hash: str,
                     redaction_count: int) -> tuple[Report, bool]:
    """Return (report, duplicate). Not committed. May raise IntegrityError (see submit)."""
    fp = fingerprint(draft.library, draft.library_version, draft.claim)
    existing = find_existing(db, user, fp)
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
        fingerprint=fp, dedup_key=dedup_key(fp, draft.visibility, user.id), duplicate_count=0,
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
        cond.append(or_(and_(Report.visibility == "public", Report.moderation != "REJECTED"),
                        Report.owner_id == viewer.id))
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
    """Owner only. Others (even moderators) get 404.

    Withdrawal overwrites the content in place (anonymise, not row delete): all text fields,
    hashes and the dedup key are cleared, evidence rows are deleted, moderator reasons and the
    owner's matching consent tokens are cleared. The row stays with id, owner, timestamps,
    states and verdict so the audit trail keeps its shape. This is not proof of erasure:
    database backups, replicas, WAL/storage pages not yet reclaimed, and any copy a reader
    already took are outside this code. See docs/api.md. meko_memory_id is kept so a future Meko
    sync can still find and delete the remote copy.

    The row is overwritten and flushed first (it takes the row lock), then evidence is deleted,
    so evidence a moderator adds at the same moment cannot survive on a withdrawn report.
    """
    def attempt():
        r = db.get(Report, report_id)
        if r is None or r.owner_id != user.id:
            raise not_found()
        if r.withdrawn_at is None:
            r.claim = r.summary = WITHDRAWN_TEXT
            r.wrong_fact = r.correct_fact = r.library = r.language = r.library_version = None
            r.tool_name = r.model_name = r.fingerprint = r.dedup_key = None
            old_hash, r.payload_hash = r.payload_hash, None
            r.withdrawn_at = utcnow()
            db.flush()
            db.execute(delete(ReportEvidence).where(ReportEvidence.report_id == r.id))
            db.execute(update(ReportTransition).where(ReportTransition.report_id == r.id).values(reason=None))
            if old_hash:
                db.execute(delete(ConsentToken).where(ConsentToken.user_id == user.id,
                                                      ConsentToken.payload_hash == old_hash))
            db.commit()
        return r

    return run_write(db, attempt)
