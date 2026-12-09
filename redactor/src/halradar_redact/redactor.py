"""Redaction engine. No third-party dependencies."""

from __future__ import annotations

from dataclasses import dataclass

from .rules import RULES

MAX_INPUT_BYTES = 64 * 1024
WITHHELD_TEXT = "[REDACTED:withheld]"


class InputTooLargeError(ValueError):
    """Raised when the input is larger than MAX_INPUT_BYTES. Holds sizes only."""


@dataclass(frozen=True)
class Finding:
    type: str
    count: int


@dataclass(frozen=True)
class RedactionResult:
    text: str
    findings: tuple[Finding, ...]
    withheld: bool = False


def redact(text: str, max_bytes: int = MAX_INPUT_BYTES) -> RedactionResult:
    """Replace secrets and emails with ``[REDACTED:<type>]``.

    Raises TypeError for non-str input and InputTooLargeError above the size cap.
    Fails closed: on any internal error returns a fully withheld result and
    never the input. Findings hold types and counts only, never values.
    """
    if not isinstance(text, str):
        raise TypeError("text must be str")
    try:
        size = len(text.encode("utf-8", errors="replace"))
    except Exception:  # pragma: no cover - defensive
        return RedactionResult(WITHHELD_TEXT, (), True)
    if size > max_bytes:
        raise InputTooLargeError(f"input is {size} bytes; the limit is {max_bytes} bytes")

    try:
        counts: dict[str, int] = {}
        out = text
        for rule_type, pattern in RULES:
            tag = f"[REDACTED:{rule_type}]"

            def _sub(m, _t=tag, _r=rule_type):
                counts[_r] = counts.get(_r, 0) + 1
                if "secret" in pattern.groupindex:
                    return m.group("pre") + _t if "pre" in pattern.groupindex else _t
                return _t

            out = pattern.sub(_sub, out)
        findings = tuple(Finding(t, n) for t, n in sorted(counts.items()))
        return RedactionResult(out, findings, False)
    except Exception:
        return RedactionResult(WITHHELD_TEXT, (), True)
