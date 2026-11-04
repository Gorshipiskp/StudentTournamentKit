"""Constant-time string compare that does not raise on length mismatch."""

from __future__ import annotations

import hashlib
import hmac


def secrets_equal(left: str | None, right: str | None) -> bool:
    """True if both strings are equal. Safe for login/HMAC headers of any length."""
    if left is None or right is None:
        return False
    digest_left = hashlib.sha256(left.encode("utf-8")).digest()
    digest_right = hashlib.sha256(right.encode("utf-8")).digest()
    return hmac.compare_digest(digest_left, digest_right)
