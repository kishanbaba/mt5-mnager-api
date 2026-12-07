"""Cryptographically random API key generation (`mt5gw_live_<id>_<secret>`) and Argon2id verification."""

from __future__ import annotations

import hashlib
import re
import secrets
import threading
import time

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

_HASHER = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)
_SAFE_ID_RE = re.compile(r"[^a-zA-Z0-9_-]")


def generate_api_key(client_short_id: str | None = None) -> tuple[str, str, str]:
    """Generate (raw_token, key_prefix, argon2id_hash) using mt5gw_live_<id>_<secret>."""
    cleaned = _SAFE_ID_RE.sub("", (client_short_id or secrets.token_hex(4)))[:12] or secrets.token_hex(4)
    secret_part = secrets.token_urlsafe(32)
    raw_token = f"mt5gw_live_{cleaned}_{secret_part}"
    prefix = raw_token[: len("mt5gw_live_") + len(cleaned) + 5]
    return raw_token, prefix, _HASHER.hash(raw_token)


def hash_secret(secret_text: str) -> str:
    """Hash a password or API token with Argon2id."""
    return _HASHER.hash(secret_text)


def verify_secret(plain_text: str, hashed: str) -> bool:
    """Verify plaintext against an Argon2id hash."""
    try:
        return _HASHER.verify(hashed, plain_text)
    except (VerifyMismatchError, InvalidHashError):
        return False


class ApiKeyVerificationCache:
    """Short-TTL digest-keyed cache avoiding repeated Argon2id KDF cost on hot REST paths."""

    def __init__(self, ttl_seconds: float = 30.0) -> None:
        self._ttl = ttl_seconds
        self._lock = threading.Lock()
        self._entries: dict[str, tuple[str, float]] = {}

    @staticmethod
    def _digest(raw_token: str) -> str:
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    def verify(self, raw_token: str, stored_hash: str) -> bool:
        dig = self._digest(raw_token)
        now = time.monotonic()
        with self._lock:
            cached = self._entries.get(dig)
            if cached is not None and cached[0] == stored_hash and cached[1] > now:
                return True
        if verify_secret(raw_token, stored_hash):
            with self._lock:
                self._entries[dig] = (stored_hash, now + self._ttl)
            return True
        return False

    def invalidate_all(self) -> None:
        with self._lock:
            self._entries.clear()
