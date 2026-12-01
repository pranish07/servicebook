"""Human-readable booking references: BK- plus 8 Crockford base32 characters."""

from __future__ import annotations

import secrets

ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
REFERENCE_LENGTH = 8


def generate_reference() -> str:
    suffix = "".join(secrets.choice(ALPHABET) for _ in range(REFERENCE_LENGTH))
    return f"BK-{suffix}"
