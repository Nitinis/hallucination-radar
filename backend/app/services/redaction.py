"""Run halradar_redact on every free-text field of a draft."""
import hashlib
import json
import re
from dataclasses import dataclass

from halradar_redact import InputTooLargeError, redact
from pydantic import ValidationError

from ..errors import ApiError
from ..schemas.reports import DraftReport


_TAG = re.compile(r"\[REDACTED:[a-z_]+\]")


@dataclass(frozen=True)
class Prepared:
    draft: DraftReport       # redacted
    payload_hash: str
    by_type: dict
    total: int


def payload_hash(draft: DraftReport) -> str:
    canonical = json.dumps(draft.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _scrub(value: str, counts: dict) -> str:
    try:
        res = redact(value)
    except InputTooLargeError:
        raise ApiError(422, "redaction_failed", "A field is too large to redact.") from None
    if res.withheld:
        raise ApiError(422, "redaction_failed", "A field could not be redacted safely.")
    for f in res.findings:
        counts[f.type] = counts.get(f.type, 0) + f.count
    return res.text


TEXT_FIELDS = ("claim", "wrong_fact", "correct_fact", "summary", "library", "language",
               "library_version", "tool_name", "model_name")


def _strings(data):
    for k in TEXT_FIELDS:
        if data[k] is not None:
            yield data[k]
    for ev in data["evidence"]:
        yield ev["url"]
        if ev["note"] is not None:
            yield ev["note"]


def prepare(draft: DraftReport) -> Prepared:
    """Redact all free text (including evidence URLs and notes), re-check the caps, hash."""
    counts: dict[str, int] = {}
    data = draft.model_dump(mode="json")
    tags = sum(len(_TAG.findall(s)) for s in _strings(data))
    for k in TEXT_FIELDS:
        if data[k] is not None:
            data[k] = _scrub(data[k], counts)
    for ev in data["evidence"]:
        ev["url"] = _scrub(ev["url"], counts)
        if ev["note"] is not None:
            ev["note"] = _scrub(ev["note"], counts)
    try:
        redacted = DraftReport.model_validate(data)
    except ValidationError:
        raise ApiError(422, "redacted_payload_invalid",
                       "After redaction the payload is no longer valid (too long or bad URL).") from None
    # A submit carries the already-redacted preview: the tag count below adds its existing tags.
    return Prepared(redacted, payload_hash(redacted), counts, sum(counts.values()) + tags)


def scrub_text(value: str) -> str:
    """Redact one string (used for moderator-written reasons and notes)."""
    return _scrub(value, {})
