"""Secure API-key generation and verification."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

from modelops.security.identities import CredentialRecord

_KEY_PREFIX = "mops_"
_HASH_ALGORITHM = "scrypt-v1"


@dataclass(frozen=True)
class GeneratedCredential:
    record: CredentialRecord
    plaintext_key: str


def parse_api_key(value: str | None) -> tuple[str, str] | None:
    if not value or not value.startswith(_KEY_PREFIX):
        return None
    parts = value.split("_", 2)
    if len(parts) != 3 or parts[0] != "mops" or not parts[1] or not parts[2]:
        return None
    return parts[1], parts[2]


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def hash_api_secret(secret: str, *, salt: bytes | None = None) -> str:
    actual_salt = salt or secrets.token_bytes(16)
    derived = hashlib.scrypt(secret.encode("utf-8"), salt=actual_salt, n=2**14, r=8, p=1, dklen=32)
    return f"{_HASH_ALGORITHM}${_encode(actual_salt)}${_encode(derived)}"


def verify_api_secret(secret: str, stored_hash: str) -> bool:
    try:
        algorithm, encoded_salt, encoded_derived = stored_hash.split("$", 2)
        if algorithm != _HASH_ALGORITHM:
            return False
        expected = _decode(encoded_derived)
        actual = hashlib.scrypt(
            secret.encode("utf-8"), salt=_decode(encoded_salt), n=2**14, r=8, p=1, dklen=32
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def generate_api_credential(
    principal_id: str,
    *,
    description: str | None = None,
    expires_at: str | None = None,
    rotated_from: str | None = None,
) -> GeneratedCredential:
    credential_id = uuid4().hex[:16]
    secret = secrets.token_urlsafe(32)
    record = CredentialRecord(
        credential_id=credential_id,
        principal_id=principal_id,
        secret_hash=hash_api_secret(secret),
        hash_algorithm=_HASH_ALGORITHM,
        created_at=datetime.now(timezone.utc).isoformat(),
        expires_at=expires_at,
        rotated_from=rotated_from,
        description=description,
    )
    return GeneratedCredential(
        record=record,
        plaintext_key=f"{_KEY_PREFIX}{credential_id}_{secret}",
    )
