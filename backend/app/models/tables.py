"""The 9 tables from phase1-plan.md section 5. Portable types only."""
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    JSON, Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, id_col, in_list, new_id, ts_col, utcnow

VISIBILITY = ("private", "public")
# Owner-defined states (migration 0002). Replaced submitted/under_review/confirmed/rejected.
MODERATION = ("PENDING", "POTENTIAL", "VERIFIED", "REJECTED")
VERDICT = (
    "CONFIRMED_HALLUCINATION", "POTENTIAL_HALLUCINATION",
    "VERIFIED_INFORMATION", "INSUFFICIENT_EVIDENCE",
)
EVIDENCE_KIND = ("docs", "changelog", "registry", "repro")
SYNC_STATE = ("pending", "synced", "failed", "quota")
CACHE_SOURCE = ("meko", "database")


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = id_col()
    handle: Mapped[str] = mapped_column(String(64), unique=True)
    auth_provider: Mapped[str] = mapped_column(String(32), default="apikey")
    is_moderator: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    created_at: Mapped[datetime] = ts_col(default=utcnow)
    disabled_at: Mapped[Optional[datetime]] = ts_col(nullable=True)


class ApiKey(Base):
    __tablename__ = "api_keys"
    id: Mapped[str] = id_col()
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    label: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = ts_col(default=utcnow)
    revoked_at: Mapped[Optional[datetime]] = ts_col(nullable=True)
    last_used_at: Mapped[Optional[datetime]] = ts_col(nullable=True)


class Report(Base):
    __tablename__ = "reports"
    id: Mapped[str] = id_col()
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    visibility: Mapped[str] = mapped_column(String(16), default="private")
    moderation: Mapped[str] = mapped_column(String(16), default="PENDING")
    # AI analysis claimed by the submitter. Not human verification: that is `moderation`.
    ai_verdict: Mapped[str] = mapped_column(String(32), default="INSUFFICIENT_EVIDENCE")
    ai_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # 0..1, AI-estimated, not proof
    claim: Mapped[str] = mapped_column(Text)  # <= 1 KB, enforced by the API layer
    wrong_fact: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    correct_fact: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    library: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    language: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    library_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    tool_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    model_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    summary: Mapped[str] = mapped_column(Text)  # <= 4 KB, enforced by the API layer
    redaction_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    payload_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    fingerprint: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)  # dedup key, see docs/api.md
    # Unique while the report is active (not REJECTED, not withdrawn); NULL otherwise. See services/dedup.py.
    dedup_key: Mapped[Optional[str]] = mapped_column(String(64), unique=True, nullable=True)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    meko_memory_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = ts_col(default=utcnow)
    updated_at: Mapped[datetime] = ts_col(default=utcnow, onupdate=utcnow)
    withdrawn_at: Mapped[Optional[datetime]] = ts_col(nullable=True)

    __table_args__ = (
        CheckConstraint(in_list("visibility", VISIBILITY), name="visibility"),
        CheckConstraint(in_list("moderation", MODERATION), name="moderation"),
        CheckConstraint(in_list("ai_verdict", VERDICT), name="verdict"),
        CheckConstraint(
            "ai_confidence IS NULL OR (ai_confidence >= 0 AND ai_confidence <= 1)",
            name="ai_confidence_range",
        ),
        CheckConstraint(
            "ai_verdict <> 'CONFIRMED_HALLUCINATION' OR moderation = 'VERIFIED'",
            name="confirmed_needs_moderation",
        ),
        Index("ix_reports_moderation_visibility", "moderation", "visibility"),
        Index("ix_reports_owner_id", "owner_id"),
        Index("ix_reports_library_version", "library", "library_version"),
        Index("ix_reports_fingerprint", "fingerprint"),
    )


class ReportEvidence(Base):
    __tablename__ = "report_evidence"
    id: Mapped[str] = id_col()
    report_id: Mapped[str] = mapped_column(ForeignKey("reports.id"), index=True)
    url: Mapped[str] = mapped_column(String(2048))
    domain: Mapped[str] = mapped_column(String(255))
    kind: Mapped[str] = mapped_column(String(16))
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    added_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    added_at: Mapped[datetime] = ts_col(default=utcnow)

    __table_args__ = (
        CheckConstraint(in_list("kind", EVIDENCE_KIND), name="kind"),
        CheckConstraint("substr(url, 1, 8) = 'https://'", name="https_only"),
    )


class ReportTransition(Base):
    """Append-only audit trail of moderation changes."""
    __tablename__ = "report_transitions"
    id: Mapped[str] = id_col()
    report_id: Mapped[str] = mapped_column(ForeignKey("reports.id"), index=True)
    from_state: Mapped[str] = mapped_column(String(16))
    to_state: Mapped[str] = mapped_column(String(16))
    actor_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = ts_col(default=utcnow)

    __table_args__ = (
        CheckConstraint(in_list("from_state", MODERATION), name="from_state"),
        CheckConstraint(in_list("to_state", MODERATION), name="to_state"),
    )


class ConsentToken(Base):
    __tablename__ = "consent_tokens"
    id: Mapped[str] = id_col()
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)  # SHA-256 of the token; token never stored
    payload_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = ts_col()
    used_at: Mapped[Optional[datetime]] = ts_col(nullable=True)


class MekoSync(Base):
    __tablename__ = "meko_sync"
    id: Mapped[str] = id_col()
    report_id: Mapped[str] = mapped_column(ForeignKey("reports.id"), unique=True)
    state: Mapped[str] = mapped_column(String(16), default="pending")
    last_error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    attempted_at: Mapped[Optional[datetime]] = ts_col(nullable=True)

    __table_args__ = (CheckConstraint(in_list("state", SYNC_STATE), name="state"),)


class SearchCache(Base):
    __tablename__ = "search_cache"
    id: Mapped[str] = id_col()
    query_hash: Mapped[str] = mapped_column(String(64), unique=True)
    result_ids: Mapped[list] = mapped_column(JSON)
    source: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = ts_col(default=utcnow)
    expires_at: Mapped[datetime] = ts_col()

    __table_args__ = (CheckConstraint(in_list("source", CACHE_SOURCE), name="source"),)


class UsageCounter(Base):
    __tablename__ = "usage_counters"
    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    updated_at: Mapped[datetime] = ts_col(default=utcnow, onupdate=utcnow)
