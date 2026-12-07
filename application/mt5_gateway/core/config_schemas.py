"""Pydantic v2 configuration file envelopes and schemas (no plaintext MT5 secrets)."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

SERVER_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,31}$")
CURRENT_CONFIG_SCHEMA_VERSION = 1

CAPABILITY_V1_READ_ONLY = Literal[
    "servers:read",
    "users:read",
    "accounts:read",
    "groups:read",
    "positions:read",
    "orders:read",
    "deals:read",
    "symbols:read",
    "prices:read",
    "reports:read",
    "events:read",
]


class ConfigEnvelope(BaseModel):
    """Integrity-checked configuration file envelope."""

    schema_version: int = CURRENT_CONFIG_SCHEMA_VERSION
    updated_at_utc: datetime = Field(default_factory=lambda: datetime.now(UTC))
    sha256: str = ""
    payload: dict[str, Any]


class ApplicationConfig(BaseModel):
    """Global gateway runtime settings (config/application.json)."""

    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    admin_host: str = "127.0.0.1"
    admin_port: int = Field(default=8443, ge=1, le=65535)
    admin_tls_enabled: bool = True
    admin_tls_cert_path: str = "certificates/admin_cert.pem"
    admin_tls_key_path: str = "certificates/admin_key.pem"
    admin_allow_remote: bool = False
    admin_ip_allowlist: list[str] = Field(default_factory=lambda: ["127.0.0.1/32"])
    tls_enabled: bool = False
    tls_cert_path: str = "certificates/server.crt"
    tls_key_path: str = "certificates/server.key"
    cors_allowed_origins: list[str] = Field(default_factory=list)
    trusted_proxies: list[str] = Field(default_factory=list)
    max_request_body_bytes: int = Field(default=1_048_576, ge=1024, le=16_777_216)
    # Unlimited historical date range by default (owner decision OD-11); optional safety cap if configured
    max_history_window_days: int | None = Field(default=None, ge=1, le=36500)
    query_timeout_s: float = Field(default=30.0, ge=1.0, le=300.0)
    event_wal_max_events_per_server: int = Field(default=100_000, ge=100, le=10_000_000)
    event_wal_retention_hours: int = Field(default=24, ge=1, le=720)
    event_wal_max_segment_bytes: int = Field(default=10_485_760, ge=65_536)
    event_wal_max_segments: int = Field(default=20, ge=1, le=1000)
    tick_throttle_ms: int = Field(default=100, ge=0, le=60_000)
    worker_heartbeat_interval_s: float = Field(default=10.0, ge=2.0, le=120.0)
    worker_heartbeat_timeout_s: float = Field(default=30.0, ge=5.0, le=300.0)
    ws_heartbeat_interval_s: int = Field(default=20, ge=5, le=300)
    ws_heartbeat_timeout_s: int = Field(default=45, ge=10, le=600)
    ws_max_outbound_queue: int = Field(default=2000, ge=100, le=50_000)
    enable_unverified_experimental_sinks: bool = False
    openapi_docs_enabled: bool = True


class ServerDefinition(BaseModel):
    """Single MT5 Manager server definition (config/servers.json). No plaintext password."""

    server_id: str
    display_name: str = Field(min_length=1, max_length=128)
    address: str = Field(min_length=3, max_length=255)
    manager_login: int = Field(ge=1)
    password_secret_id: str = Field(min_length=1, max_length=128)
    enabled: bool = True
    pump_mode: int = Field(default=0, ge=0)
    connect_timeout_ms: int = Field(default=30000, ge=1000, le=300000)
    reconnect_min_delay_s: float = Field(default=2.0, ge=0.5, le=60.0)
    reconnect_max_delay_s: float = Field(default=60.0, ge=1.0, le=600.0)
    tick_symbols_mode: Literal["configured_list", "all"] = "configured_list"
    tick_symbols: list[str] = Field(default_factory=list)
    enable_book_stream: bool = False
    enable_unverified_experimental_sinks: bool = False

    @field_validator("server_id")
    @classmethod
    def _validate_server_id(cls, v: str) -> str:
        if not SERVER_ID_RE.match(v):
            raise ValueError("server_id must match ^[a-z0-9][a-z0-9_-]{1,31}$")
        return v


class ServersConfig(BaseModel):
    servers: list[ServerDefinition] = Field(default_factory=list)


class RateLimitPolicy(BaseModel):
    requests_per_minute: int = Field(default=600, ge=1, le=100_000)
    burst: int = Field(default=60, ge=1, le=10_000)
    max_ws_connections: int = Field(default=5, ge=0, le=1000)


class ApiClientRecord(BaseModel):
    """Registered API client metadata (config/clients.json). Keys stored hashed only."""

    client_id: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    status: Literal["active", "disabled", "revoked"] = "active"
    created_at_utc: datetime = Field(default_factory=lambda: datetime.now(UTC))
    expires_at_utc: datetime | None = None
    key_prefix: str = Field(min_length=6, max_length=40)
    key_hash: str = Field(min_length=16)
    secondary_key_prefix: str | None = None
    secondary_key_hash: str | None = None
    secondary_expires_at_utc: datetime | None = None
    ip_allowlist: list[str] = Field(default_factory=lambda: ["127.0.0.1/32"])
    rate_limit: RateLimitPolicy = Field(default_factory=RateLimitPolicy)


class ClientsConfig(BaseModel):
    clients: list[ApiClientRecord] = Field(default_factory=list)


class ServerScopePolicy(BaseModel):
    """Per-server access boundaries for an API client."""

    allowed_groups: list[str] = Field(default_factory=list)
    denied_groups: list[str] = Field(default_factory=list)
    allowed_logins: list[int] = Field(default_factory=list)
    denied_logins: list[int] = Field(default_factory=list)
    allowed_symbols: list[str] = Field(default_factory=lambda: ["*"])
    # Owner decision: no automatic PII masking; visibility controlled by authorization
    pii_access: Literal["full", "masked", "none"] = "full"


class InterfaceAccess(BaseModel):
    rest: bool = True
    websocket: bool = True
    mcp: bool = False


class ClientPermissionPolicy(BaseModel):
    """Authorization policy for one API client."""

    client_id: str
    interfaces: InterfaceAccess = Field(default_factory=InterfaceAccess)
    capabilities: list[CAPABILITY_V1_READ_ONLY] = Field(default_factory=list)
    server_scopes: dict[str, ServerScopePolicy] = Field(default_factory=dict)


class PermissionsConfig(BaseModel):
    permissions: dict[str, ClientPermissionPolicy] = Field(default_factory=dict)


class AdminUserRecord(BaseModel):
    """Local gateway web administrator account (config/admin_users.json)."""

    username: str = Field(min_length=3, max_length=64)
    password_hash: str = Field(min_length=16)
    totp_secret_id: str | None = None
    totp_enabled: bool = False
    active: bool = True
    failed_attempts: int = 0
    locked_until_utc: datetime | None = None
    created_at_utc: datetime = Field(default_factory=lambda: datetime.now(UTC))


class AdminUsersConfig(BaseModel):
    admins: list[AdminUserRecord] = Field(default_factory=list)
