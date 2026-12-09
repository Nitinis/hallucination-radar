"""Tests use FAKE secrets built by concatenation so no scannable secret is stored."""

import pytest

from halradar_redact import (
    MAX_INPUT_BYTES,
    WITHHELD_TEXT,
    InputTooLargeError,
    redact,
)
import halradar_redact.redactor as engine

A36 = "abcdefghij0123456789ABCDEFGHIJ012345"  # 36 chars, fake
assert len(A36) == 36


def types(result):
    return {f.type: f.count for f in result.findings}


def assert_clean(secret, result):
    assert secret not in result.text
    for f in result.findings:
        assert secret not in repr(f)
    assert secret not in repr(result.findings)


def test_aws_access_key_id():
    s = "AK" + "IA" + "ABCDEFGHIJKLMNOP"
    r = redact(f"key {s} end")
    assert "[REDACTED:aws_access_key_id]" in r.text
    assert_clean(s, r)


def test_aws_secret_key_keeps_name():
    s = "wJalrXUtnFEMI" + "/K7MDENG/bPxRfiCY" + "EXAMPLEKEY"
    assert len(s) == 40
    r = redact("aws_secret_access_key = " + s)
    assert types(r) == {"aws_secret_key": 1}
    assert r.text.startswith("aws_secret_access_key = [REDACTED")
    assert_clean(s, r)


@pytest.mark.parametrize("prefix", ["gh" + "p_", "gh" + "o_", "gh" + "s_", "gh" + "u_", "gh" + "r_"])
def test_github_tokens(prefix):
    s = prefix + A36
    r = redact(f"token is {s}.")
    assert types(r) == {"github_token": 1}
    assert_clean(s, r)


def test_github_fine_grained_pat():
    s = "github" + "_pat_" + "11ABCDEFG0abcdefghij_" + "ABCDEFGHIJKLMNOPQRSTUV"
    r = redact(s)
    assert types(r) == {"github_token": 1}
    assert_clean(s, r)


def test_meko_key():
    s = "mko" + "_tkn_" + "AbCdEf1234567890xyz"
    r = redact("MEKO " + s)
    assert "[REDACTED:meko_key]" in r.text
    assert_clean(s, r)


def test_bearer_token():
    s = "Zm9vYmFyYmF6" + "cXV4MTIzNDU2"
    r = redact("Authorization: Bearer " + s)
    assert r.text == "Authorization: Bearer [REDACTED:bearer_token]"
    assert_clean(s, r)


def test_bearer_word_in_prose_untouched():
    text = "Bearer token handling is described in the docs."
    assert redact(text).text == text


def test_jwt():
    s = "ey" + "JhbGciOiJIUzI1NiJ9" + "." + "ey" + "JzdWIiOiIxMjM0NTY3ODkwIn0" + "." + "abc123_-XYZ"
    r = redact("Bearer " + s)
    assert types(r) == {"jwt": 1}
    assert_clean(s, r)


def test_pem_multiline():
    body = "\n".join(["MIIEvQIBADANBgkqhkiG9w0BAQEFAASC" + str(i) for i in range(5)])
    pem = "-----BEGIN " + "PRIVATE KEY-----\n" + body + "\n-----END " + "PRIVATE KEY-----"
    r = redact("before\n" + pem + "\nafter")
    assert r.text == "before\n[REDACTED:private_key]\nafter"
    assert types(r) == {"private_key": 1}


def test_pem_rsa_and_truncated():
    head = "-----BEGIN RSA " + "PRIVATE KEY-----\n"
    r = redact("x\n" + head + "MIIabcdef0123456789\nMIIghijkl0123456789")
    assert r.text == "x\n[REDACTED:private_key]"


def test_url_password_keeps_user_and_host():
    pw = "hunter" + "2pass"
    r = redact("postgresql://alice:" + pw + "@db.example.com:5432/app")
    assert r.text == "postgresql://alice:[REDACTED:url_password]@db.example.com:5432/app"
    assert_clean(pw, r)


def test_url_without_password_untouched():
    text = "https://example.com:8080/path and https://user@example.com/x"
    r = redact(text)
    assert "url_password" not in types(r)


@pytest.mark.parametrize(
    "line,secret",
    [
        ("DB_PASSWORD=" + "s3cr3t" + "Value!", "s3cr3tValue!"),
        ("export API_KEY=" + "abcd" + "1234efgh", "abcd1234efgh"),
        ('"client_secret": "' + "qwerty" + 'uiop99"', "qwertyuiop99"),
        ("SECRET_TOKEN: " + "longvalue" + "123", "longvalue123"),
    ],
)
def test_env_style(line, secret):
    r = redact(line)
    assert types(r) == {"env_secret": 1}
    assert_clean(secret, r)


def test_env_keeps_key_name():
    assert redact("MY_TOKEN=" + "abcdef" + "ghijk").text == "MY_TOKEN=[REDACTED:env_secret]"


def test_slack_stripe_openai_gcp():
    slack = "xo" + "xb-" + "1234567890-1234567890123-AbCdEfGhIjKlMnOp"
    stripe = "sk" + "_live_" + "AbCdEf0123456789xyz"
    openai = "sk-" + "A" * 20 + "T3Blbk" + "FJ" + "B" * 20
    gcp = "AI" + "za" + "A" * 35
    for secret, kind in [(slack, "slack_token"), (stripe, "stripe_key"), (openai, "openai_key"), (gcp, "gcp_api_key")]:
        r = redact("value " + secret)
        assert kind in types(r), kind
        assert_clean(secret, r)


def test_email():
    r = redact("contact jane.doe@example.org now")
    assert r.text == "contact [REDACTED:email] now"


def test_findings_counts():
    e1, e2 = "a" + "@example.com", "b" + "@example.com"
    r = redact(f"{e1} {e2}")
    assert types(r) == {"email": 2}


# --- false positives -------------------------------------------------------

@pytest.mark.parametrize(
    "text",
    [
        "def add(a, b):\n    return a + b\n",
        "id = 123e4567-e89b-12d3-a456-426614174000",
        "commit 9fceb02d0ae598e95dc970b74767f19372d61af8",
        "git remote add origin git@github.com:org/repo.git",
        "max_tokens=1000",
        "token: str",
        "password: ${DB_PASSWORD}",
        "pip install requests==2.32.3",
        "https://example.com/docs?page=2",
    ],
)
def test_no_false_positive(text):
    r = redact(text)
    assert r.text == text
    assert r.findings == ()


def test_idempotent():
    s = "gh" + "p_" + A36
    once = redact(s).text
    assert redact(once).text == once


# --- safety ------------------------------------------------------------------

def test_size_cap_error_is_clear_and_has_no_content():
    big = "x" * (MAX_INPUT_BYTES + 1)
    with pytest.raises(InputTooLargeError) as e:
        redact(big)
    assert "limit" in str(e.value)
    assert "xxxx" not in str(e.value)


def test_size_cap_counts_bytes_and_boundary_ok():
    assert redact("a" * MAX_INPUT_BYTES).text == "a" * MAX_INPUT_BYTES
    with pytest.raises(InputTooLargeError):
        redact("é" * (MAX_INPUT_BYTES // 2 + 1))


def test_non_str_rejected():
    with pytest.raises(TypeError):
        redact(b"bytes")  # type: ignore[arg-type]


def test_fail_closed_on_internal_error(monkeypatch):
    class Boom:
        groupindex = {}

        def sub(self, *a, **k):
            raise RuntimeError("boom " + "gh" + "p_" + A36)

    monkeypatch.setattr(engine, "RULES", (("x", Boom()),))
    secret = "my" + "secret"
    r = redact(secret)
    assert r.withheld is True
    assert r.text == WITHHELD_TEXT
    assert secret not in r.text
    assert r.findings == ()
