"""Text helpers: the same normaliser as the backend (services/dedup.py), cleaning and capping."""
import re
import unicodedata

_PUNCT = re.compile(r"[^\w\s]", re.UNICODE)
_SPACE = re.compile(r"\s+")


def normalise(text: str | None) -> str:
    t = unicodedata.normalize("NFKC", text or "").casefold()
    return _SPACE.sub(" ", _PUNCT.sub(" ", t)).strip()


def jaccard(a: str, b: str) -> float:
    x, y = set(normalise(a).split()), set(normalise(b).split())
    return len(x & y) / len(x | y) if x and y else 0.0


def clean(value, cap: int):
    """Untrusted text out: drop control/invisible characters, flatten newlines, cap the length."""
    if value is None:
        return None
    out = []
    for ch in str(value):
        if ch in "\n\r\t":
            out.append(" ")
        elif unicodedata.category(ch) not in ("Cc", "Cf", "Zl", "Zp", "Co", "Cn", "Cs"):
            out.append(ch)
    s = "".join(out).strip()
    return s if len(s) <= cap else s[: cap - 1] + "\u2026"
