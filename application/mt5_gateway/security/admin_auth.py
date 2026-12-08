"""Local web administration authentication: Argon2id, RFC 6238 TOTP, lockout, sessions, CSRF."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

from mt5_gateway.core.config_schemas import AdminUserRecord, AdminUsersConfig
from mt5_gateway.core.errors import AuthenticationError, RateLimitError
from mt5_gateway.security.api_keys import hash_secret, verify_secret
from mt5_gateway.security.auth import TokenBucketRateLimiter
from mt5_gateway.storage.atomic_json import AtomicJsonStore
from mt5_gateway.storage.audit_log import JsonlLogger
from mt5_gateway.storage.dpapi_secrets import DpapiSecretStore


def generate_totp_secret() -> str:
    """Generate a base32-encoded 160-bit TOTP secret."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def compute_totp(secret_b32: str, *, for_time: int | None = None, step: int = 30, digits: int = 6) -> str:
    """Compute RFC 6238 HMAC-SHA1 TOTP code."""
    padded = secret_b32.strip().upper()
    rem = len(padded) % 8
    if rem:
        padded += "=" * (8 - rem)
    key = base64.b32decode(padded, casefold=True)
    counter = int((for_time if for_time is not None else time.time()) // step)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % (10**digits)
    return f"{code_int:0{digits}d}"


def verify_totp(secret_b32: str, code: str, *, window: int = 1) -> bool:
    """Verify 6-digit TOTP code allowing +-window 30s steps in constant time."""
    clean = (code or "").strip()
    if len(clean) != 6 or not clean.isdigit():
        return False
    now = int(time.time())
    for delta in range(-window, window + 1):
        expected = compute_totp(secret_b32, for_time=now + delta * 30)
        if secrets.compare_digest(expected, clean):
            return True
    return False


def build_otpauth_uri(username: str, secret_b32: str, issuer: str = "MT5ManagerGateway") -> str:
    label = quote(f"{issuer}:{username}")
    return f"otpauth://totp/{label}?secret={secret_b32}&issuer={quote(issuer)}&digits=6&period=30"


@dataclass(slots=True)
class AdminSession:
    session_id: str
    username: str
    csrf_token: str
    expires_at_utc: datetime


class AdminAuthManager:
    """Manages local admin accounts (Argon2id + DPAPI-backed TOTP), lockout, and CSRF sessions."""

    def __init__(
        self,
        admin_users_path: Path,
        json_store: AtomicJsonStore,
        audit_logger: JsonlLogger,
        *,
        secret_store: DpapiSecretStore | None = None,
        max_failed_attempts: int = 5,
        lockout_minutes: int = 15,
        session_ttl_minutes: int = 60,
    ) -> None:
        self._path = admin_users_path
        self._store = json_store
        self._audit = audit_logger
        self._secrets = secret_store
        self._max_failed = max_failed_attempts
        self._lockout_mins = lockout_minutes
        self._session_ttl = timedelta(minutes=session_ttl_minutes)
        self._lock = threading.Lock()
        self._sessions: dict[str, AdminSession] = {}
        self._max_sessions = 64
        self._login_limiter = TokenBucketRateLimiter()

    def has_any_admin(self) -> bool:
        cfg, _ = self._store.read_model(self._path, AdminUsersConfig, default_factory=AdminUsersConfig)
        return len(cfg.admins) > 0

    def bootstrap_admin(self, username: str, password: str, *, enable_totp: bool = False) -> dict[str, str] | None:
        """Create initial local admin account if none exist; optionally returns TOTP provisioning info."""
        if len(password) < 12:
            raise ValueError("Admin password must be at least 12 characters.")
        cfg, _ = self._store.read_model(self._path, AdminUsersConfig, default_factory=AdminUsersConfig)
        if cfg.admins:
            raise RuntimeError("Admin user already exists; bootstrap is disabled.")

        totp_info: dict[str, str] | None = None
        totp_secret_id: str | None = None
        if enable_totp:
            if self._secrets is None:
                raise RuntimeError("DpapiSecretStore is required to enable TOTP.")
            sec = generate_totp_secret()
            totp_secret_id = f"admin_totp_{username}"
            self._secrets.set_secret(totp_secret_id, sec)
            totp_info = {"secret": sec, "otpauth_uri": build_otpauth_uri(username, sec)}

        cfg.admins.append(
            AdminUserRecord(
                username=username,
                password_hash=hash_secret(password),
                totp_secret_id=totp_secret_id,
                totp_enabled=enable_totp,
            )
        )
        self._store.write_model(self._path, cfg)
        self._audit.log("admin.bootstrapped", username=username, totp_enabled=enable_totp)
        return totp_info

    def provision_totp(self, username: str) -> dict[str, str]:
        """Enable/rotate TOTP secret for an existing admin account."""
        if self._secrets is None:
            raise RuntimeError("DpapiSecretStore is required to configure TOTP.")
        cfg, _ = self._store.read_model(self._path, AdminUsersConfig, default_factory=AdminUsersConfig)
        rec = next((a for a in cfg.admins if a.username == username), None)
        if rec is None:
            raise AuthenticationError("Unknown admin user.")
        sec = generate_totp_secret()
        secret_id = rec.totp_secret_id or f"admin_totp_{username}"
        self._secrets.set_secret(secret_id, sec)
        rec.totp_secret_id = secret_id
        rec.totp_enabled = True
        self._store.write_model(self._path, cfg)
        self._audit.log("admin.totp_provisioned", username=username)
        return {"secret": sec, "otpauth_uri": build_otpauth_uri(username, sec)}

    def login(
        self,
        username: str,
        password: str,
        *,
        totp_code: str | None = None,
        peer_ip: str = "127.0.0.1",
    ) -> AdminSession:
        if not self._login_limiter.allow(f"admin_login:{peer_ip}", requests_per_minute=60, burst=15):
            self._audit.log("admin.login_rate_limited", level="WARN", ip=peer_ip, username=username)
            raise RateLimitError("Too many administrator login attempts.")
        cfg, _ = self._store.read_model(self._path, AdminUsersConfig, default_factory=AdminUsersConfig)
        now = datetime.now(UTC)
        rec = next((a for a in cfg.admins if a.username == username), None)
        if rec is None or not rec.active:
            self._audit.log(
                "admin.login_failed", level="WARN", username=username, ip=peer_ip, reason="unknown_or_inactive"
            )
            raise AuthenticationError("Invalid administrator credentials.")

        if rec.locked_until_utc and now < rec.locked_until_utc:
            self._audit.log("admin.login_failed", level="WARN", username=username, ip=peer_ip, reason="locked_out")
            raise AuthenticationError("Administrator account temporarily locked.")

        if not verify_secret(password, rec.password_hash):
            rec.failed_attempts += 1
            if rec.failed_attempts >= self._max_failed:
                rec.locked_until_utc = now + timedelta(minutes=self._lockout_mins)
            self._store.write_model(self._path, cfg)
            self._audit.log("admin.login_failed", level="WARN", username=username, ip=peer_ip, reason="bad_password")
            raise AuthenticationError("Invalid administrator credentials.")

        if rec.totp_enabled:
            secret_b32 = self._secrets.get_secret(rec.totp_secret_id) if (self._secrets and rec.totp_secret_id) else None
            if not secret_b32 or not verify_totp(secret_b32, totp_code or ""):
                rec.failed_attempts += 1
                if rec.failed_attempts >= self._max_failed:
                    rec.locked_until_utc = now + timedelta(minutes=self._lockout_mins)
                self._store.write_model(self._path, cfg)
                self._audit.log("admin.login_failed", level="WARN", username=username, ip=peer_ip, reason="invalid_totp")
                raise AuthenticationError("Invalid or missing TOTP verification code.")

        rec.failed_attempts = 0
        rec.locked_until_utc = None
        self._store.write_model(self._path, cfg)

        sess = AdminSession(
            session_id=secrets.token_urlsafe(32),
            username=rec.username,
            csrf_token=secrets.token_urlsafe(24),
            expires_at_utc=now + self._session_ttl,
        )
        with self._lock:
            expired = [k for k, v in self._sessions.items() if now >= v.expires_at_utc]
            for k in expired:
                del self._sessions[k]
            while len(self._sessions) >= self._max_sessions:
                oldest_key = next(iter(self._sessions))
                del self._sessions[oldest_key]
            self._sessions[sess.session_id] = sess
        self._audit.log("admin.login", username=username, ip=peer_ip, totp_verified=rec.totp_enabled)
        return sess

    def validate_session(
        self, session_id: str | None, *, csrf_token: str | None = None, require_csrf: bool = False
    ) -> AdminSession:
        if not session_id:
            raise AuthenticationError("Missing admin session.")
        now = datetime.now(UTC)
        with self._lock:
            sess = self._sessions.get(session_id)
            if sess is None or now >= sess.expires_at_utc:
                if sess is not None:
                    del self._sessions[session_id]
                raise AuthenticationError("Admin session invalid or expired.")
            if require_csrf and (not csrf_token or not secrets.compare_digest(csrf_token, sess.csrf_token)):
                raise AuthenticationError("Invalid CSRF token.")
            return sess

    def logout(self, session_id: str | None) -> None:
        if session_id:
            with self._lock:
                self._sessions.pop(session_id, None)
