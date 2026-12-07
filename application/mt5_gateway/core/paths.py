"""Portable filesystem layout resolution for MT5 Manager Gateway."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class GatewayPaths:
    """Resolved directory paths under a portable gateway home root."""

    home: Path
    config_dir: Path
    secure_dir: Path
    data_dir: Path
    servers_data_dir: Path
    event_recovery_dir: Path
    logs_dir: Path
    app_logs_dir: Path
    security_logs_dir: Path
    connection_logs_dir: Path
    certificates_dir: Path
    backups_dir: Path

    @classmethod
    def from_home(cls, home: Path | str | None = None) -> GatewayPaths:
        """Resolve all standard gateway directories from GATEWAY_HOME or cwd."""
        if home is None:
            env_home = os.environ.get("MT5_GATEWAY_HOME", "").strip()
            root = Path(env_home).resolve() if env_home else Path.cwd().resolve()
        else:
            root = Path(home).resolve()

        data = root / "data"
        logs = root / "logs"
        return cls(
            home=root,
            config_dir=root / "config",
            secure_dir=root / "secure",
            data_dir=data,
            servers_data_dir=data / "servers",
            event_recovery_dir=data / "event_recovery",
            logs_dir=logs,
            app_logs_dir=logs / "application",
            security_logs_dir=logs / "security",
            connection_logs_dir=logs / "connection",
            certificates_dir=root / "certificates",
            backups_dir=root / "backups",
        )

    def ensure_directories(self) -> None:
        """Create required runtime directories if missing."""
        for p in (
            self.config_dir,
            self.secure_dir,
            self.data_dir,
            self.servers_data_dir,
            self.event_recovery_dir,
            self.logs_dir,
            self.app_logs_dir,
            self.security_logs_dir,
            self.connection_logs_dir,
            self.certificates_dir,
            self.backups_dir,
        ):
            p.mkdir(parents=True, exist_ok=True)

    def server_mt5_data_path(self, server_id: str) -> Path:
        """Return isolated ManagerAPI data_path for a single server worker."""
        path = self.servers_data_dir / server_id / "mt5_api"
        path.mkdir(parents=True, exist_ok=True)
        return path
