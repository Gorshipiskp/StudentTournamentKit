"""HMAC for CS2 webhooks — ARCHITECTURE §15.3 / CONTRACT §2."""

from __future__ import annotations

import hashlib
import hmac
import os

from app.infrastructure.security.constant_time import secrets_equal


def sign_body(secret: str, raw_body: bytes) -> str:
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_signature(secret: str, raw_body: bytes, header_value: str | None) -> bool:
    if not header_value:
        return False
    expected = sign_body(secret, raw_body)
    got = _normalize_signature_header(header_value)
    return secrets_equal(expected, got)


def hmac_ok(secret: str | None, raw_body: bytes, header_value: str | None) -> bool:
    """False when the match has no secret or the header does not match the body."""
    if not secret:
        return False
    return verify_signature(secret, raw_body, header_value)


def _normalize_signature_header(header_value: str) -> str:
    got = header_value.strip()
    prefix = "sha256="
    if got.lower().startswith(prefix):
        return prefix + got[len(prefix) :].lower()
    return got


def resolve_webhook_secret(match_secret: str | None) -> str | None:
    if match_secret:
        return match_secret
    return os.environ.get("CS2_WEBHOOK_SECRET") or os.environ.get(
        "FAKE_CS2_WEBHOOK_SECRET"
    )
