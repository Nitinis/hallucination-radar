"""Deduplication fingerprint.

Rule (documented in docs/api.md): SHA-256 of  library | library_version | claim,  where
library and version are stripped and lowercased, and the claim is NFKC-normalised,
casefolded, stripped of punctuation and has whitespace collapsed to single spaces.
"""
import hashlib
import re
import unicodedata

_PUNCT = re.compile(r"[^\w\s]", re.UNICODE)
_SPACE = re.compile(r"\s+")


def normalise_claim(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "").casefold()
    return _SPACE.sub(" ", _PUNCT.sub(" ", t)).strip()


def fingerprint(library: str | None, library_version: str | None, claim: str) -> str:
    parts = ((library or "").strip().lower(), (library_version or "").strip().lower(), normalise_claim(claim))
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()


def dedup_key(fp: str | None, visibility: str, owner_id: str) -> str | None:
    """Value for the UNIQUE column reports.dedup_key (NULLs never collide).

    Public reports share one scope, so a second public copy is impossible. A private report is
    scoped to its owner, so other users never match (or collide with) it.
    """
    if not fp:
        return None
    scope = "public" if visibility == "public" else f"private:{owner_id}"
    return hashlib.sha256(f"{scope}\x1f{fp}".encode("utf-8")).hexdigest()
