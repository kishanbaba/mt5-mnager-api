"""Client authentication, IP allowlisting, trusted-proxy handling, and rate limiting."""

from __future__ import annotations

import ipaddress
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from mt5_gateway.core.config_schemas import (
    ApiClientRecord,
    ClientPermissionPolicy,
    ClientsConfig,
    PermissionsConfig,
)
from mt5_gateway.core.errors import AuthenticationError, AuthorizationError, RateLimitError
from mt5_gateway.security.api_keys import ApiKeyVerificationCache
from mt5_gateway.storage.atomic_json import AtomicJsonStore
from mt5_gateway.storage.audit_log import JsonlLogger


@dataclass(frozen=True, slots=True)
class ClientPrincipal:
    """Authenticated API client identity and server-side resolved policy."""

    client_id: str
    name: str
    record: ApiClientRecord
    policy: ClientPermissionPolicy
    policy_version: int


def ip_in_cidrs(ip_str: str, cidrs: list[str]) -> bool:
    """Return True if ip_str belongs to any CIDR network in cidrs."""
    if not cidrs:
        return False
    try:
        addr = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    for cidr in cidrs:
        try:
            net = ipaddress.ip_network(cidr, strict=False)
            if addr in net:
                return True
        except ValueError:
            continue
    return False


def resolve_client_ip(
    peer_ip: str,
    x_forwarded_for: str | None,
    trusted_proxies: list[str],
) -> str:
    """Trust X-Forwarded-For ONLY when peer is in trusted_proxies, walking right-to-left past trusted hops."""
    if not (x_forwarded_for and trusted_proxies and ip_in_cidrs(peer_ip, trusted_proxies)):
        return peer_ip
    hops = [h.strip() for h in x_forwarded_for.split(",") if h.strip()]
    for hop in reversed(hops):
        try:
            ipaddress.ip_address(hop)
        except ValueError:
            return peer_ip
        if not ip_in_cidrs(hop, trusted_proxies):
            return hop
    return hops[0] if hops else peer_ip


class TokenBucketRateLimiter:
    """Thread-safe per-key token bucket rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, tuple[float, float]] = {}

    def allow(self, key: str, requests_per_minute: int, burst: int) -> bool:
        now = time.monotonic()
        rate_per_sec = max(requests_per_minute, 1) / 60.0
        capacity = float(max(burst, 1))
        with self._lock:
            tokens, last_ts = self._buckets.get(key, (capacity, now))
            elapsed = max(0.0, now - last_ts)
            tokens = min(capacity, tokens + elapsed * rate_per_sec)
            if tokens < 1.0:
                self._buckets[key] = (tokens, now)
                return False
            self._buckets[key] = (tokens - 1.0, now)
            return True


class Authenticator:
    """Authenticates REST, WebSocket, and MCP requests against clients.json & permissions.json."""

    def __init__(
        self,
        clients_path: Path,
        permissions_path: Path,
        json_store: AtomicJsonStore,
        audit_logger: JsonlLogger,
        *,
        trusted_proxies: list[str] | None = None,
    ) -> None:
        self._clients_path = clients_path
        self._permissions_path = permissions_path
        self._store = json_store
        self._audit = audit_logger
        self._trusted_proxies = trusted_proxies or []
        self._verify_cache = ApiKeyVerificationCache(ttl_seconds=30.0)
        self._rate_limiter = TokenBucketRateLimiter()
        self._lock = threading.RLock()
        self._policy_version = 1
        self._clients: dict[str, ApiClientRecord] = {}
        self._permissions: dict[str, ClientPermissionPolicy] = {}
        self.reload()

    @property
    def policy_version(self) -> int:
        with self._lock:
            return self._policy_version

    def reload(self) -> None:
        """Reload client registry and permission policies atomically."""
        clients_cfg, _ = self._store.read_model(self._clients_path, ClientsConfig, default_factory=ClientsConfig)
        perms_cfg, _ = self._store.read_model(
            self._permissions_path, PermissionsConfig, default_factory=PermissionsConfig
        )
        with self._lock:
            self._clients = {c.client_id: c for c in clients_cfg.clients}
            self._permissions = dict(perms_cfg.permissions)
            self._policy_version += 1
            self._verify_cache.invalidate_all()

    def get_principal_if_active(self, client_id: str) -> ClientPrincipal | None:
        """Fetch latest principal state for active WebSocket re-validation."""
        with self._lock:
            rec = self._clients.get(client_id)
            if rec is None or rec.status != "active":
                return None
            if rec.expires_at_utc and datetime.now(UTC) >= rec.expires_at_utc:
                return None
            pol = self._permissions.get(client_id) or ClientPermissionPolicy(client_id=client_id)
            return ClientPrincipal(
                client_id=rec.client_id,
                name=rec.name,
                record=rec,
                policy=pol,
                policy_version=self._policy_version,
            )

    def authenticate(
        self,
        raw_token: str | None,
        *,
        peer_ip: str = "127.0.0.1",
        x_forwarded_for: str | None = None,
        interface: str = "rest",
    ) -> ClientPrincipal:
        """Validate API token, status, expiry, IP allowlist, and rate limit."""
        client_ip = resolve_client_ip(peer_ip, x_forwarded_for, self._trusted_proxies)

        # Per-IP unauthenticated burst shield
        if not self._rate_limiter.allow(f"ip:{client_ip}", requests_per_minute=1200, burst=120):
            self._audit.log("auth.rate_limited", level="WARN", ip=client_ip, interface=interface)
            raise RateLimitError("Too many requests from IP address.")

        if not raw_token or not raw_token.startswith("mt5gw_live_"):
            self._audit.log(
                "auth.failure", level="WARN", reason="missing_or_malformed_key", ip=client_ip, interface=interface
            )
            raise AuthenticationError("Missing or invalid API key.")

        now = datetime.now(UTC)

        with self._lock:
            candidates = [
                c
                for c in self._clients.values()
                if raw_token.startswith(c.key_prefix)
                or (c.secondary_key_prefix is not None and raw_token.startswith(c.secondary_key_prefix))
            ]
            perms_snapshot = dict(self._permissions)
            p_ver = self._policy_version

        prefix = raw_token[:20]
        matched: ApiClientRecord | None = None
        for cand in candidates:
            if raw_token.startswith(cand.key_prefix) and self._verify_cache.verify(raw_token, cand.key_hash):
                matched = cand
                break
            if (
                cand.secondary_key_prefix
                and raw_token.startswith(cand.secondary_key_prefix)
                and cand.secondary_key_hash
                and (cand.secondary_expires_at_utc is None or now < cand.secondary_expires_at_utc)
                and self._verify_cache.verify(raw_token, cand.secondary_key_hash)
            ):
                matched = cand
                break

        if matched is None:
            self._audit.log(
                "auth.failure", level="WARN", reason="invalid_key", key_prefix=prefix, ip=client_ip, interface=interface
            )
            raise AuthenticationError("Invalid API key.")

        if matched.status != "active":
            self._audit.log(
                "auth.failure",
                level="WARN",
                reason=f"client_{matched.status}",
                client_id=matched.client_id,
                ip=client_ip,
            )
            raise AuthenticationError(f"API client is {matched.status}.")

        if matched.expires_at_utc and now >= matched.expires_at_utc:
            self._audit.log(
                "auth.failure", level="WARN", reason="expired_client", client_id=matched.client_id, ip=client_ip
            )
            raise AuthenticationError("API client key has expired.")

        if not ip_in_cidrs(client_ip, matched.ip_allowlist):
            self._audit.log(
                "auth.ip_blocked", level="WARN", client_id=matched.client_id, ip=client_ip, interface=interface
            )
            raise AuthorizationError("Source IP is not in client IP allowlist.")

        if not self._rate_limiter.allow(
            f"client:{matched.client_id}",
            requests_per_minute=matched.rate_limit.requests_per_minute,
            burst=matched.rate_limit.burst,
        ):
            self._audit.log(
                "auth.rate_limited", level="WARN", client_id=matched.client_id, ip=client_ip, interface=interface
            )
            raise RateLimitError("Client rate limit exceeded.")

        policy = perms_snapshot.get(matched.client_id) or ClientPermissionPolicy(client_id=matched.client_id)
        self._audit.log("auth.success", client_id=matched.client_id, ip=client_ip, interface=interface)
        return ClientPrincipal(
            client_id=matched.client_id,
            name=matched.name,
            record=matched,
            policy=policy,
            policy_version=p_ver,
        )
