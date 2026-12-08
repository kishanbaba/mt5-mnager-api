"""Local Gateway Administration Service (manages servers, clients, permissions, license, backups)."""

from __future__ import annotations

import importlib.util
import platform
import re
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from mt5_gateway.core.config_schemas import (
    SERVER_ID_RE,
    ApiClientRecord,
    ApplicationConfig,
    ClientPermissionPolicy,
    ClientsConfig,
    PermissionsConfig,
    ServerDefinition,
    ServersConfig,
)
from mt5_gateway.core.errors import NotFoundError, ValidationError
from mt5_gateway.core.paths import GatewayPaths
from mt5_gateway.engine.event_pipeline import EventPipeline
from mt5_gateway.engine.supervisor import WorkerSupervisor
from mt5_gateway.security.admin_auth import AdminAuthManager
from mt5_gateway.security.api_keys import generate_api_key
from mt5_gateway.security.auth import Authenticator
from mt5_gateway.security.licensing import OfflineLicenseVerifier, read_windows_machine_guid
from mt5_gateway.storage.atomic_json import AtomicJsonStore
from mt5_gateway.storage.audit_log import JsonlLogger
from mt5_gateway.storage.backup import BackupManager
from mt5_gateway.storage.dpapi_secrets import DpapiSecretStore

_CLIENT_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{1,63}$")


class AdminService:
    """Admin-only service; never leaks MT5 passwords or API key hashes."""

    def __init__(
        self,
        paths: GatewayPaths,
        json_store: AtomicJsonStore,
        secret_store: DpapiSecretStore,
        authenticator: Authenticator,
        supervisor: WorkerSupervisor,
        license_verifier: OfflineLicenseVerifier,
        backup_manager: BackupManager,
        security_logger: JsonlLogger,
        app_logger: JsonlLogger,
        event_pipeline: EventPipeline | None = None,
        admin_auth: AdminAuthManager | None = None,
    ) -> None:
        self._paths = paths
        self._store = json_store
        self._secrets = secret_store
        self._auth = authenticator
        self._sup = supervisor
        self._license = license_verifier
        self._backup = backup_manager
        self._sec_log = security_logger
        self._app_log = app_logger
        self._events = event_pipeline
        self._admin_auth = admin_auth

    def dashboard_summary(self, actor: str) -> dict[str, Any]:
        servers = self._sup.list_server_statuses()
        clients_cfg, _ = self._store.read_model(
            self._paths.config_dir / "clients.json", ClientsConfig, default_factory=ClientsConfig
        )
        return {
            "admin_user": actor,
            "mode": "read_only",
            "license": self._license.get_status(),
            "servers_total": len(servers),
            "servers_connected": sum(1 for s in servers if s.state == "connected"),
            "clients_active": sum(1 for c in clients_cfg.clients if c.status == "active"),
            "servers": [s.model_dump(mode="json") for s in servers],
        }

    def list_servers_masked(self) -> list[dict[str, Any]]:
        cfg, _ = self._store.read_model(
            self._paths.config_dir / "servers.json", ServersConfig, default_factory=ServersConfig
        )
        statuses = {s.server_id: s for s in self._sup.list_server_statuses()}
        out: list[dict[str, Any]] = []
        for s in cfg.servers:
            st = statuses.get(s.server_id)
            out.append(
                {
                    "server_id": s.server_id,
                    "display_name": s.display_name,
                    "address": s.address,
                    "manager_login": s.manager_login,
                    "password_masked": "********" if self._secrets.get_secret(s.password_secret_id) else "(missing)",
                    "enabled": s.enabled,
                    "pump_mode": s.pump_mode,
                    "tick_symbols_mode": s.tick_symbols_mode,
                    "tick_symbols": s.tick_symbols,
                    "enable_book_stream": s.enable_book_stream,
                    "enable_unverified_experimental_sinks": s.enable_unverified_experimental_sinks,
                    "runtime_state": st.state if st else "disabled",
                }
            )
        return out

    async def upsert_server(self, actor: str, definition: ServerDefinition, password: str | None = None) -> None:
        cfg_path = self._paths.config_dir / "servers.json"
        cfg, _ = self._store.read_model(cfg_path, ServersConfig, default_factory=ServersConfig)
        existing_idx = next((i for i, s in enumerate(cfg.servers) if s.server_id == definition.server_id), None)

        if password:
            self._secrets.set_secret(definition.password_secret_id, password)
        elif self._secrets.get_secret(definition.password_secret_id) is None:
            raise ValidationError("Initial MT5 Manager password is required for a new server.")

        if existing_idx is None:
            cfg.servers.append(definition)
            ev = "admin.server_created"
        else:
            cfg.servers[existing_idx] = definition
            ev = "admin.server_updated"

        enabled_count = sum(1 for s in cfg.servers if s.enabled)
        if enabled_count > 0:
            self._license.assert_valid_for_servers(enabled_count)

        self._store.write_model(cfg_path, cfg)
        self._sec_log.log(ev, actor=actor, server_id=definition.server_id)
        await self._sup.reload_servers()

    async def delete_server(self, actor: str, server_id: str) -> None:
        cfg_path = self._paths.config_dir / "servers.json"
        cfg, _ = self._store.read_model(cfg_path, ServersConfig, default_factory=ServersConfig)
        target = next((s for s in cfg.servers if s.server_id == server_id), None)
        if target is None:
            raise NotFoundError(f"Server {server_id} not found.")
        cfg.servers = [s for s in cfg.servers if s.server_id != server_id]
        self._store.write_model(cfg_path, cfg)
        self._secrets.delete_secret(target.password_secret_id)
        self._sec_log.log("admin.server_deleted", actor=actor, server_id=server_id)
        await self._sup.reload_servers()

    def list_clients(self) -> list[dict[str, Any]]:
        cfg, _ = self._store.read_model(
            self._paths.config_dir / "clients.json", ClientsConfig, default_factory=ClientsConfig
        )
        return [
            {
                "client_id": c.client_id,
                "name": c.name,
                "status": c.status,
                "key_prefix": c.key_prefix,
                "ip_allowlist": c.ip_allowlist,
                "rate_limit": c.rate_limit.model_dump(),
                "created_at_utc": c.created_at_utc.isoformat(),
                "expires_at_utc": c.expires_at_utc.isoformat() if c.expires_at_utc else None,
            }
            for c in cfg.clients
        ]

    def create_client(
        self,
        actor: str,
        *,
        client_id: str,
        name: str,
        ip_allowlist: list[str] | None = None,
        expires_days: int | None = None,
    ) -> dict[str, Any]:
        c_path = self._paths.config_dir / "clients.json"
        cfg, _ = self._store.read_model(c_path, ClientsConfig, default_factory=ClientsConfig)
        if not _CLIENT_ID_RE.match(client_id):
            raise ValidationError("client_id must match ^[a-zA-Z0-9][a-zA-Z0-9_-]{1,63}$.")
        if any(c.client_id == client_id for c in cfg.clients):
            raise ValidationError(f"Client {client_id} already exists.")
        raw_token, prefix, key_hash = generate_api_key(client_id)
        exp = (datetime.now(UTC) + timedelta(days=expires_days)) if expires_days else None
        rec = ApiClientRecord(
            client_id=client_id,
            name=name,
            key_prefix=prefix,
            key_hash=key_hash,
            ip_allowlist=ip_allowlist or ["127.0.0.1/32"],
            expires_at_utc=exp,
        )
        cfg.clients.append(rec)
        self._store.write_model(c_path, cfg)
        self._auth.reload()
        self._sec_log.log("admin.client_created", actor=actor, client_id=client_id, key_prefix=prefix)
        return {"client_id": client_id, "api_key_once": raw_token, "key_prefix": prefix}

    def rotate_client_key(self, actor: str, client_id: str, *, grace_hours: int = 24) -> dict[str, Any]:
        c_path = self._paths.config_dir / "clients.json"
        cfg, _ = self._store.read_model(c_path, ClientsConfig, default_factory=ClientsConfig)
        rec = next((c for c in cfg.clients if c.client_id == client_id), None)
        if rec is None:
            raise NotFoundError(f"Client {client_id} not found.")
        raw_token, prefix, key_hash = generate_api_key(client_id)
        rec.secondary_key_prefix = rec.key_prefix
        rec.secondary_key_hash = rec.key_hash
        rec.secondary_expires_at_utc = datetime.now(UTC) + timedelta(hours=grace_hours)
        rec.key_prefix = prefix
        rec.key_hash = key_hash
        self._store.write_model(c_path, cfg)
        self._auth.reload()
        self._sec_log.log("admin.client_key_rotated", actor=actor, client_id=client_id, key_prefix=prefix)
        return {"client_id": client_id, "api_key_once": raw_token, "key_prefix": prefix}

    def set_client_status(self, actor: str, client_id: str, status: str) -> None:
        if status not in ("active", "disabled", "revoked"):
            raise ValidationError("status must be active, disabled, or revoked.")
        c_path = self._paths.config_dir / "clients.json"
        cfg, _ = self._store.read_model(c_path, ClientsConfig, default_factory=ClientsConfig)
        rec = next((c for c in cfg.clients if c.client_id == client_id), None)
        if rec is None:
            raise NotFoundError(f"Client {client_id} not found.")
        rec.status = status  # type: ignore[assignment]
        self._store.write_model(c_path, cfg)
        self._auth.reload()
        self._sec_log.log("admin.client_status_changed", actor=actor, client_id=client_id, status=status)

    def set_client_permissions(self, actor: str, policy: ClientPermissionPolicy) -> None:
        p_path = self._paths.config_dir / "permissions.json"
        cfg, _ = self._store.read_model(p_path, PermissionsConfig, default_factory=PermissionsConfig)
        cfg.permissions[policy.client_id] = policy
        self._store.write_model(p_path, cfg)
        self._auth.reload()
        self._sec_log.log("admin.permissions_updated", actor=actor, client_id=policy.client_id)

    def get_permissions(self) -> dict[str, Any]:
        p_path = self._paths.config_dir / "permissions.json"
        cfg, _ = self._store.read_model(p_path, PermissionsConfig, default_factory=PermissionsConfig)
        return {k: v.model_dump(mode="json") for k, v in cfg.permissions.items()}

    async def reconnect_server(self, actor: str, server_id: str) -> None:
        """Restart one server worker cleanly (gateway-level lifecycle only; blocked in degraded mode)."""
        if not SERVER_ID_RE.match(server_id):
            raise ValidationError("Invalid server_id.")
        if not self._sup.has_server(server_id):
            raise NotFoundError(f"Server {server_id} not found.")
        self._license.assert_valid_for_servers(1)
        await self._sup.stop_server(server_id)
        await self._sup.reload_servers()
        self._sec_log.log("admin.server_reconnected", actor=actor, server_id=server_id)

    def activate_license(self, actor: str, raw_json: str) -> dict[str, Any]:
        payload = self._license.activate(raw_json)
        self._sec_log.log("admin.license_activated", actor=actor, license_id=payload.license_id)
        return self._license.get_status()

    def deactivate_license_for_transfer(self, actor: str) -> dict[str, Any]:
        receipt = self._license.deactivate_for_transfer()
        self._sec_log.log("admin.license_deactivated", actor=actor, license_id=receipt["license_id"])
        return receipt

    def provision_totp(self, actor: str) -> dict[str, str]:
        if self._admin_auth is None:
            raise ValidationError("AdminAuthManager unavailable.")
        return self._admin_auth.provision_totp(actor)

    def list_recent_events(self, server_id: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        if self._events is None:
            return []
        known_ids = {s.server_id for s in self._sup.list_server_statuses()}
        if server_id is not None:
            if not SERVER_ID_RE.match(server_id) or server_id not in known_ids:
                raise NotFoundError(f"Unknown server_id: {server_id}")
            targets = [server_id]
        else:
            targets = sorted(known_ids)
        out: list[dict[str, Any]] = []
        for sid in targets:
            evs, _, _, _ = self._events.poll_events(server_id=sid, after_seq=0, limit=limit)
            out.extend(e.model_dump(mode="json") for e in evs)
        out.sort(key=lambda e: str(e.get("ts_utc", "")), reverse=True)
        return out[:limit]

    def get_diagnostics(self) -> dict[str, Any]:
        mt5_spec = importlib.util.find_spec("MT5Manager")
        mt5_loaded = False
        mt5_error = None
        if mt5_spec is not None:
            try:
                import MT5Manager  # noqa: F401
                mt5_loaded = True
            except Exception as exc:
                mt5_error = str(exc)
        return {
            "python_version": sys.version,
            "platform": platform.platform(),
            "machine_guid": read_windows_machine_guid(),
            "mt5manager_installed": mt5_spec is not None,
            "mt5manager_loaded": mt5_loaded,
            "mt5manager_error": mt5_error,
            "license": self._license.get_status(),
            "secret_ids_count": len(self._secrets.list_secret_ids()),
            "servers": [s.model_dump(mode="json") for s in self._sup.list_server_statuses()],
        }

    def get_app_settings(self) -> dict[str, Any]:
        cfg, _ = self._store.read_model(
            self._paths.config_dir / "application.json", ApplicationConfig, default_factory=ApplicationConfig
        )
        return cfg.model_dump(mode="json")

    def update_app_settings(self, actor: str, new_cfg: ApplicationConfig) -> dict[str, Any]:
        self._store.write_model(self._paths.config_dir / "application.json", new_cfg)
        self._sec_log.log("admin.settings_updated", actor=actor)
        return new_cfg.model_dump(mode="json")

    def tail_security_logs(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._sec_log.tail(limit)

    def tail_application_logs(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._app_log.tail(limit)

    def tail_connection_logs(self, limit: int = 100) -> list[dict[str, Any]]:
        conn_logger = JsonlLogger(self._paths.connection_logs_dir, "conn")
        return conn_logger.tail(limit)

    def export_backup(self, actor: str, *, include_secrets: bool = False, passphrase: str | None = None) -> str:
        path = self._backup.export_backup(
            label="admin", include_encrypted_secrets=include_secrets, secrets_passphrase=passphrase
        )
        self._sec_log.log("admin.backup_exported", actor=actor, file=path.name, encrypted_secrets=include_secrets)
        return path.name

    def restore_backup(self, actor: str, filename: str, *, passphrase: str | None = None) -> list[str]:
        if not filename or "/" in filename or "\\" in filename or ".." in filename or not filename.endswith(".zip"):
            raise ValidationError("Invalid backup filename.")
        safe_name = Path(filename).name
        target = (self._paths.backups_dir / safe_name).resolve()
        backups_root = self._paths.backups_dir.resolve()
        if backups_root not in target.parents:
            raise ValidationError("Backup filename escapes backups directory.")
        restored = self._backup.restore_backup(target, secrets_passphrase=passphrase)
        self._auth.reload()
        self._sec_log.log("admin.backup_restored", actor=actor, file=safe_name, restored=restored)
        return restored
