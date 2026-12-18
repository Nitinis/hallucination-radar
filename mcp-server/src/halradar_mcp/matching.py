"""Match community reports to a claim and decide a status. Rule table: reports/phase4-contract.md.

Status never comes from similarity alone and never from AI confidence. CONFIRMED_HALLUCINATION and
VERIFIED_INFORMATION need an exact claim match to a moderator-VERIFIED public report that holds
evidence and is in scope (same library, same version or both unset).
"""
from dataclasses import dataclass

from .textutil import jaccard, normalise

SIMILAR_MIN = 0.6
SIMILAR_MIN_TOKENS = 3

DISCLAIMER = ("No report found does not mean the claim is false. Community reports are evidence, "
              "not truth. AI confidence is not verification.")


@dataclass
class Match:
    report: dict
    kind: str            # "exact" or "similar"
    in_scope: bool
    wrong_fact_equal: bool = False


def eligible(rep: dict) -> bool:
    """Only public, not rejected, not withdrawn reports may decide a status."""
    return (rep.get("visibility") == "public" and rep.get("moderation_status") != "REJECTED"
            and not rep.get("withdrawn_at"))


def _same(a, b) -> bool:
    return (a or "").strip().lower() == (b or "").strip().lower()


def in_scope(rep: dict, library, version, language) -> bool:
    if not library or not rep.get("library") or not _same(library, rep["library"]):
        return False
    if not _same(version, rep.get("library_version")):  # both unset counts as equal
        return False
    if language and rep.get("language") and not _same(language, rep["language"]):
        return False
    return True


def find_matches(reports: list[dict], claim: str, library, version, language) -> list[Match]:
    nc = normalise(claim)
    out: list[Match] = []
    seen: set[str] = set()
    for rep in reports:
        if rep.get("id") in seen or not eligible(rep):
            continue
        seen.add(rep.get("id"))
        scope = in_scope(rep, library, version, language)
        wf_equal = bool(nc) and normalise(rep.get("wrong_fact")) == nc
        if normalise(rep.get("claim")) == nc and nc:
            out.append(Match(rep, "exact", scope, wf_equal))
        elif (jaccard(claim, rep.get("claim") or "") >= SIMILAR_MIN and len(nc.split()) >= SIMILAR_MIN_TOKENS) or wf_equal:
            out.append(Match(rep, "similar", scope, wf_equal))
    return out


def _verified_exact(m: Match) -> bool:
    r = m.report
    return (m.kind == "exact" and r.get("moderation_status") == "VERIFIED" and r.get("human_verified") is True
            and bool(r.get("evidence")))


def decide(matches: list[Match], registry_missing: bool = False) -> tuple[str, str, str]:
    """Return (status, reason_code, reason). First rule that applies wins."""
    ve = [m for m in matches if _verified_exact(m)]
    confirmed = [m for m in ve if m.in_scope and m.report.get("ai_verdict") == "CONFIRMED_HALLUCINATION"]
    ok = [m for m in ve if m.in_scope and m.report.get("ai_verdict") == "VERIFIED_INFORMATION"]
    if confirmed and ok:
        return ("INSUFFICIENT_EVIDENCE", "conflicting_verified_reports",
                "Moderator-verified reports disagree about this claim.")
    if confirmed:
        return ("CONFIRMED_HALLUCINATION", "verified_exact_confirmed",
                "A moderator verified an identical claim as a hallucination, in the same library and version.")
    if ok:
        return ("VERIFIED_INFORMATION", "verified_exact_ok",
                "A moderator verified an identical claim as correct, in the same library and version.")
    if any(m for m in ve if not m.in_scope and m.report.get("ai_verdict") == "CONFIRMED_HALLUCINATION"):
        return ("POTENTIAL_HALLUCINATION", "community_match_scope_differs",
                "A verified report matches the claim, but its library or version differs from yours.")
    if any(m for m in ve if not m.in_scope and m.report.get("ai_verdict") == "VERIFIED_INFORMATION"):
        return ("INSUFFICIENT_EVIDENCE", "community_match_scope_differs",
                "A verified report matches the claim, but its library or version differs from yours.")
    for m in matches:
        r = m.report
        if (r.get("ai_verdict") in ("POTENTIAL_HALLUCINATION", "CONFIRMED_HALLUCINATION")
                or (r.get("moderation_status") == "POTENTIAL" and r.get("ai_verdict") != "VERIFIED_INFORMATION")
                or m.wrong_fact_equal):
            return ("POTENTIAL_HALLUCINATION", "community_match",
                    "Community reports suggest a problem with this claim. They are not verified.")
    if registry_missing:
        return ("POTENTIAL_HALLUCINATION", "registry_missing",
                "The package or version was not found in the public registry. This is a hint, not proof.")
    return ("INSUFFICIENT_EVIDENCE", "no_match", "No usable report matches this claim.")
