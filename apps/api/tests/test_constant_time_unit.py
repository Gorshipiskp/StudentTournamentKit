"""Unit: constant-time secret compare + webhook header length."""

from __future__ import annotations

from app.infrastructure.adapters.cs2.hmac_util import sign_body, verify_signature
from app.infrastructure.realtime.agent_auth import verify_agent_token
from app.infrastructure.security.constant_time import secrets_equal
from app.infrastructure.security.mediamtx_credentials import parse_mediamtx_bearer
from app.infrastructure.security.organizer_token import verify_organizer_credentials


def test_secrets_equal_same_and_different() -> None:
    assert secrets_equal("abc", "abc") is True
    assert secrets_equal("abc", "abd") is False
    assert secrets_equal("a", "ab") is False
    assert secrets_equal(None, "x") is False


def test_organizer_login_wrong_length_is_false_not_error() -> None:
    assert verify_organizer_credentials("organizer", "nope") is False
    assert verify_organizer_credentials("x", "changeme_organizer") is False


def test_agent_token_wrong_length() -> None:
    assert verify_agent_token(None) is False
    assert verify_agent_token("short") is False


def test_webhook_signature_short_header() -> None:
    raw = b'{"ok":true}'
    expected = sign_body("secret", raw)
    assert verify_signature("secret", raw, expected) is True
    assert verify_signature("secret", raw, "sha256=ab") is False
    assert verify_signature("secret", raw, None) is False


def test_webhook_signature_accepts_uppercase_hex() -> None:
    raw = b'{"ok":true}'
    expected = sign_body("secret", raw)
    upper = "sha256=" + expected.removeprefix("sha256=").upper()
    assert verify_signature("secret", raw, upper) is True


def test_hmac_ok_false_without_secret() -> None:
    from app.infrastructure.adapters.cs2.hmac_util import hmac_ok

    raw = b'{"match_id":"m1"}'
    assert hmac_ok(None, raw, sign_body("secret", raw)) is False
    assert hmac_ok("", raw, sign_body("secret", raw)) is False
    assert hmac_ok("secret", raw, sign_body("secret", raw)) is True


def test_mediamtx_short_signature_is_invalid_not_error() -> None:
    try:
        parse_mediamtx_bearer("mtx.abc.short")
    except ValueError:
        return
    raise AssertionError("expected ValueError")
