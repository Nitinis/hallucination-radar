import pytest

from halradar_mcp.config import Config, ConfigError
from halradar_mcp.matching import decide, find_matches
from halradar_mcp.textutil import clean, normalise
from tests.conftest import EV, rep, verified


# ---- config ----
def test_config_defaults_and_key_hidden():
    c = Config.from_env({"HALRADAR_API_KEY": " k1 "})
    assert c.api_url == "http://127.0.0.1:8000" and c.api_key == "k1"
    assert c.registry_check is False and c.require_elicitation is False
    assert "k1" not in repr(c)


@pytest.mark.parametrize("url", ["http://example.com", "http://localhost.evil.test", "ftp://x", "https://u:p@x.org",
                                 "http://127.0.0.1.evil.test", "nonsense"])
def test_config_rejects_bad_urls(url):
    with pytest.raises(ConfigError):
        Config.from_env({"HALRADAR_API_URL": url})


@pytest.mark.parametrize("url", ["http://localhost:9", "http://127.0.0.1:8000/", "http://[::1]:8000", "https://api.example.org"])
def test_config_accepts_good_urls(url):
    assert Config.from_env({"HALRADAR_API_URL": url}).api_url == url.rstrip("/")


def test_config_flags():
    c = Config.from_env({"HALRADAR_REGISTRY_CHECK": "1", "HALRADAR_REQUIRE_ELICITATION": "true"})
    assert c.registry_check and c.require_elicitation


# ---- normaliser parity with backend services/dedup.py ----
def test_normaliser_matches_backend():
    pytest.importorskip("app.services.dedup")  # only when the backend is importable
    from app.services.dedup import normalise_claim
    for s in ["Hello, World!!", "  A\tb  C ", "\u00c9cole \u2460 x", "requests.get(retries=3)", "", None]:
        assert normalise(s) == normalise_claim(s or "")


def test_clean_strips_control_and_caps():
    assert clean("a\u202eb\x00c\nd", 50) == "abc d"
    assert clean("x" * 100, 10) == "x" * 9 + "\u2026"
    assert clean(None, 5) is None


# ---- decision table ----
CLAIM = "requests.get has a retries argument"


def run(reports, library="requests", version="2.31", claim=CLAIM, registry_missing=False, language=None):
    return decide(find_matches(reports, claim, library, version, language), registry_missing)


def test_row1_confirmed():
    assert run([verified()])[:2] == ("CONFIRMED_HALLUCINATION", "verified_exact_confirmed")


def test_row2_verified_information():
    assert run([verified("VERIFIED_INFORMATION")])[:2] == ("VERIFIED_INFORMATION", "verified_exact_ok")


def test_row3_conflict():
    r = run([verified(id="a"), verified("VERIFIED_INFORMATION", id="b")])
    assert r[:2] == ("INSUFFICIENT_EVIDENCE", "conflicting_verified_reports")


def test_similarity_alone_never_confirms():
    sim = verified(claim="requests.get has a retries argument now")  # similar, not equal
    assert run([sim])[:2] == ("POTENTIAL_HALLUCINATION", "community_match")


def test_similar_with_info_verdict_gives_no_status():
    sim = verified("VERIFIED_INFORMATION", claim="requests.get has a retries argument now")
    assert run([sim])[:2] == ("INSUFFICIENT_EVIDENCE", "no_match")


def test_pending_exact_is_potential_not_confirmed():
    r = rep(ai_verdict="POTENTIAL_HALLUCINATION")
    assert run([r])[:2] == ("POTENTIAL_HALLUCINATION", "community_match")


def test_confirmed_verdict_without_verified_status_is_not_confirmed():
    r = rep(ai_verdict="CONFIRMED_HALLUCINATION")  # cannot happen in the backend, but never trust it
    assert run([r])[0] == "POTENTIAL_HALLUCINATION"


def test_verified_without_evidence_is_not_row1():
    r = verified()
    r["evidence"] = []
    assert run([r])[0] == "POTENTIAL_HALLUCINATION"


def test_ai_confidence_is_ignored():
    a = run([rep(ai_verdict="POTENTIAL_HALLUCINATION", ai_confidence=0.99)])
    b = run([rep(ai_verdict="POTENTIAL_HALLUCINATION", ai_confidence=0.01)])
    assert a == b


# H4 cases a-d
def test_scope_a_report_library_null():
    assert run([verified(library=None)])[:2] == ("POTENTIAL_HALLUCINATION", "community_match_scope_differs")


def test_scope_b_caller_library_missing():
    assert run([verified()], library=None)[:2] == ("POTENTIAL_HALLUCINATION", "community_match_scope_differs")


def test_scope_c_report_version_null_caller_version_given():
    assert run([verified(library_version=None)])[:2] == ("POTENTIAL_HALLUCINATION", "community_match_scope_differs")


def test_scope_d_caller_version_missing_report_has_one():
    assert run([verified()], version=None)[:2] == ("POTENTIAL_HALLUCINATION", "community_match_scope_differs")


def test_both_versions_null_is_in_scope():
    assert run([verified(library_version=None)], version=None)[0] == "CONFIRMED_HALLUCINATION"


def test_scope_differs_on_verified_information_is_insufficient():
    assert run([verified("VERIFIED_INFORMATION", library_version="1.0")])[:2] == (
        "INSUFFICIENT_EVIDENCE", "community_match_scope_differs")


def test_library_compare_is_case_insensitive():
    assert run([verified(library="Requests")], library=" requests ")[0] == "CONFIRMED_HALLUCINATION"


def test_rejected_private_withdrawn_never_count():
    for kw in ({"moderation_status": "REJECTED"}, {"visibility": "private"}, {"withdrawn_at": "2026-12-10T00:00:00+00:00"}):
        assert run([verified(**kw)])[:2] == ("INSUFFICIENT_EVIDENCE", "no_match")


def test_wrong_fact_equality_is_potential_signal_only():
    r = rep(claim="something else entirely different", wrong_fact=CLAIM)
    assert run([r])[:2] == ("POTENTIAL_HALLUCINATION", "community_match")
    v = verified(claim="something else entirely different", wrong_fact=CLAIM)
    assert run([v])[0] == "POTENTIAL_HALLUCINATION"  # never CONFIRMED


def test_registry_missing_only_raises_insufficient():
    assert run([], registry_missing=True)[:2] == ("POTENTIAL_HALLUCINATION", "registry_missing")
    assert run([verified("VERIFIED_INFORMATION")], registry_missing=True)[0] == "VERIFIED_INFORMATION"


def test_no_match():
    assert run([])[:2] == ("INSUFFICIENT_EVIDENCE", "no_match")
    assert EV  # keep import used
