"""halradar_redact: rule-based secret and PII redaction (pure Python)."""

from .redactor import (
    MAX_INPUT_BYTES,
    WITHHELD_TEXT,
    Finding,
    InputTooLargeError,
    RedactionResult,
    redact,
)
from .rules import RULE_TYPES

__all__ = [
    "MAX_INPUT_BYTES",
    "WITHHELD_TEXT",
    "RULE_TYPES",
    "Finding",
    "InputTooLargeError",
    "RedactionResult",
    "redact",
]
__version__ = "0.1.0"
