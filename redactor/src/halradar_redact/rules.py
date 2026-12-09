"""Detection rules. Each rule is (type, compiled regex).

If the regex has a named group ``secret``, only that span is replaced;
otherwise the whole match is replaced. Order matters: specific rules first.

Several token shapes follow the MIT-licensed gitleaks rule set
(https://github.com/gitleaks/gitleaks). See NOTICE.
"""

from __future__ import annotations

import re
from typing import Final

_KEYWORDS = (
    r"(?:PASSWORD|PASSWD|PWD|PASSPHRASE|SECRET|TOKEN|API_?KEY|APIKEY|"
    r"ACCESS_?KEY|PRIVATE_?KEY|CREDENTIAL)"
)

RULES: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    # Multi-line PEM block. A truncated block (no END line) is redacted to end of text.
    (
        "private_key",
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----[\s\S]*?"
            r"(?:-----END [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----|\Z)"
        ),
    ),
    # scheme://user:password@host  -> only the password is replaced
    (
        "url_password",
        re.compile(
            r"(?P<pre>\b[A-Za-z][A-Za-z0-9+.\-]*://[^\s:/@]+:)(?P<secret>[^\s@/]+)(?=@)"
        ),
    ),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]*")),
    ("aws_access_key_id", re.compile(r"\b(?:AKIA|ASIA|ABIA|ACCA)[A-Z2-7]{16}\b")),
    (
        "aws_secret_key",
        re.compile(
            r"(?P<pre>aws_?secret_?(?:access_?)?key[\"']?\s*[=:]\s*[\"']?)"
            r"(?P<secret>[A-Za-z0-9/+=]{40})(?![A-Za-z0-9/+=])",
            re.IGNORECASE,
        ),
    ),
    ("github_token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,255}|github_pat_[A-Za-z0-9_]{22,255})")),
    ("meko_key", re.compile(r"\bmko_tkn_[A-Za-z0-9_\-]{8,}")),
    (
        "slack_token",
        re.compile(
            r"xox[abeoprs]-[0-9A-Za-z\-]{10,}"
            r"|(?i:xapp)-\d-[A-Za-z0-9]+-\d+-[A-Za-z0-9]+"
            r"|(?:https?://)?hooks\.slack\.com/(?:services|workflows|triggers)/[A-Za-z0-9+/]{43,56}"
        ),
    ),
    ("stripe_key", re.compile(r"\b(?:sk|rk)_(?:test|live|prod)_[A-Za-z0-9]{10,99}")),
    (
        "openai_key",
        re.compile(
            r"(?<![A-Za-z0-9])sk-(?:proj|svcacct|admin)-[A-Za-z0-9_\-]{20,}T3BlbkFJ[A-Za-z0-9_\-]{20,}"
            r"|(?<![A-Za-z0-9])sk-[A-Za-z0-9]{20}T3BlbkFJ[A-Za-z0-9]{20}"
            # not in gitleaks: newer project keys without the T3BlbkFJ marker
            r"|(?<![A-Za-z0-9])sk-proj-[A-Za-z0-9_\-]{40,}"
        ),
    ),
    ("gcp_api_key", re.compile(r"(?<![\w\-])AIza[\w\-]{35}")),
    (
        "bearer_token",
        re.compile(
            r"(?P<pre>\bbearer\s+)(?P<secret>[A-Za-z0-9\-._~+/]{16,}=*)",
            re.IGNORECASE,
        ),
    ),
    # KEY=VALUE or "key": "value" where the key name looks secret. Value >= 6 chars.
    (
        "env_secret",
        re.compile(
            r"(?P<pre>\b[A-Za-z0-9_.\-]*" + _KEYWORDS + r"[A-Za-z0-9_.\-]*[\"']?\s*[=:]\s*[\"']?)"
            r"(?P<secret>(?!\[REDACTED)(?!\$\{)(?!<)[^\s\"'#,;]{6,})",
            re.IGNORECASE,
        ),
    ),
    # PII. `git@host.tld` (ssh remotes) is not an email address.
    (
        "email",
        re.compile(r"\b(?!git@)[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}\b"),
    ),
)

RULE_TYPES: Final[tuple[str, ...]] = tuple(t for t, _ in RULES)
