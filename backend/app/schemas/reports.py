"""Report schemas. Every input model forbids unknown fields and has length caps.

There is deliberately no transcript / conversation field: full chats are never accepted.
"""
from datetime import datetime
from typing import Literal, Optional
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

AiVerdict = Literal[
    "CONFIRMED_HALLUCINATION", "POTENTIAL_HALLUCINATION", "VERIFIED_INFORMATION", "INSUFFICIENT_EVIDENCE",
]
ModerationStatus = Literal["PENDING", "POTENTIAL", "VERIFIED", "REJECTED"]
EvidenceKind = Literal["docs", "changelog", "registry", "repro"]

CLAIM_MAX_BYTES = 1024
SUMMARY_MAX_BYTES = 4096
MAX_EVIDENCE = 5
AI_CONFIDENCE_LABEL = "AI-estimated, not proof"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def clean_text(v: str) -> str:
    """Drop control characters except newline and tab (they can hide instructions)."""
    return "".join(ch for ch in v if ch in "\n\t" or ord(ch) >= 32 and ord(ch) != 127)


def _bytes_cap(v: str, cap: int) -> str:
    if len(v.encode("utf-8")) > cap:
        raise ValueError(f"must be at most {cap} bytes")
    return v


def parse_https_url(v: str) -> str:
    """https only, a host, no credentials in the URL."""
    try:
        u = urlparse(v)
        host, user, pw = u.hostname, u.username, u.password
    except ValueError:
        raise ValueError("not a valid URL") from None
    if u.scheme != "https" or not host:
        raise ValueError("evidence URL must start with https://")
    if user or pw:
        raise ValueError("evidence URL must not contain credentials")
    return v


def url_domain(v: str) -> str:
    return (urlparse(v).hostname or "")[:255]


class EvidenceIn(Strict):
    url: str = Field(min_length=9, max_length=2048)
    kind: EvidenceKind = "docs"
    note: Optional[str] = Field(default=None, max_length=280)

    @field_validator("url")
    @classmethod
    def _https(cls, v: str) -> str:
        return parse_https_url(v)

    @field_validator("note")
    @classmethod
    def _note(cls, v):
        return None if v is None else clean_text(v)


class DraftReport(Strict):
    """What the user wants to share. Preview redacts it; submit must send the redacted result."""
    claim: str = Field(min_length=1, max_length=CLAIM_MAX_BYTES)
    wrong_fact: Optional[str] = Field(default=None, max_length=CLAIM_MAX_BYTES)
    correct_fact: Optional[str] = Field(default=None, max_length=CLAIM_MAX_BYTES)
    summary: str = Field(min_length=1, max_length=SUMMARY_MAX_BYTES)
    library: Optional[str] = Field(default=None, max_length=128)
    language: Optional[str] = Field(default=None, max_length=32)
    library_version: Optional[str] = Field(default=None, max_length=64)
    tool_name: Optional[str] = Field(default=None, max_length=64)
    model_name: Optional[str] = Field(default=None, max_length=64)
    visibility: Literal["private", "public"] = "private"
    ai_verdict: AiVerdict = "INSUFFICIENT_EVIDENCE"
    ai_confidence: Optional[float] = Field(default=None, ge=0, le=1, allow_inf_nan=False,
                                           description=AI_CONFIDENCE_LABEL)
    evidence: list[EvidenceIn] = Field(default_factory=list, max_length=MAX_EVIDENCE)

    @field_validator("claim", "wrong_fact", "correct_fact", "summary", "library", "language",
                     "library_version", "tool_name", "model_name")
    @classmethod
    def _text(cls, v):
        return None if v is None else clean_text(v).strip()

    @field_validator("claim", "wrong_fact", "correct_fact")
    @classmethod
    def _claim_bytes(cls, v):
        return None if v is None else _bytes_cap(v, CLAIM_MAX_BYTES)

    @field_validator("summary")
    @classmethod
    def _summary_bytes(cls, v):
        return _bytes_cap(v, SUMMARY_MAX_BYTES)

    @field_validator("ai_verdict")
    @classmethod
    def _no_self_confirm(cls, v):
        # CONFIRMED_HALLUCINATION is only possible once a moderator has VERIFIED the report.
        if v == "CONFIRMED_HALLUCINATION":
            raise ValueError("CONFIRMED_HALLUCINATION is only allowed after moderation is VERIFIED")
        return v


class SubmitReport(Strict):
    consent_token: Optional[str] = Field(default=None, max_length=128)
    payload: DraftReport


class EvidenceOut(BaseModel):
    url: str
    domain: str
    kind: str
    note: Optional[str]


class ReportOut(BaseModel):
    id: str
    visibility: str
    moderation_status: ModerationStatus   # the only human verification
    human_verified: bool                  # True only when moderation_status == VERIFIED
    ai_verdict: AiVerdict                 # the submitter's AI analysis
    ai_confidence: Optional[float]
    ai_confidence_label: str = AI_CONFIDENCE_LABEL
    claim: str
    wrong_fact: Optional[str]
    correct_fact: Optional[str]
    summary: str
    library: Optional[str]
    language: Optional[str]
    library_version: Optional[str]
    tool_name: Optional[str]
    model_name: Optional[str]
    evidence: list[EvidenceOut]
    duplicate_count: int
    redaction_count: int
    is_mine: bool
    created_at: datetime
    updated_at: datetime
    withdrawn_at: Optional[datetime]


class SubmitResult(BaseModel):
    duplicate: bool
    report: ReportOut


class ReportPage(BaseModel):
    items: list[ReportOut]
    total: int
    limit: int
    offset: int


class TransitionOut(BaseModel):
    id: str
    from_state: ModerationStatus
    to_state: ModerationStatus
    actor_id: str
    reason: Optional[str]
    created_at: datetime


class ModerationRequest(Strict):
    status: ModerationStatus
    reason: str = Field(min_length=1, max_length=1000)
    evidence: list[EvidenceIn] = Field(default_factory=list, max_length=MAX_EVIDENCE)
    ai_verdict: Optional[AiVerdict] = None  # moderator may set it; CONFIRMED only with VERIFIED
