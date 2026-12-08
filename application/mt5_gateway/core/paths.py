"""Portable filesystem layout resolution for MT5 Manager Gateway."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path


def _system32_exe(name: str) -> str:
    sys_root = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    return str(sys_root / "System32" / name)


def _current_windows_sid() -> str | None:
    if os.name != "nt":
        return None
    try:
        raw = subprocess.check_output([_system32_exe("whoami.exe"), "/user", "/fo", "csv", "/nh"], text=True, timeout=5)
        sid = raw.strip().split(",")[-1].strip().strip('"')
        return sid if sid.startswith("S-1-") else None
    except Exception:
        return None


def harden_path_permissions(target: Path) -> bool:
    """Apply restrictive Windows NTFS DACLs (owner SID + Administrators + SYSTEM only)."""
    if os.name != "nt" or not target.exists():
        return False
    sid = _current_windows_sid()
    inherit = "(OI)(CI)F" if target.is_dir() else "F"
    grants = [f"*S-1-5-32-544:{inherit}", f"*S-1-5-18:{inherit}"]
    if sid:
        grants.insert(0, f"*{sid}:{inherit}")
    try:
        res = subprocess.run(
            [_system32_exe("icacls.exe"), str(target), "/inheritance:r", "/grant:r", *grants],
            capture_output=True,
            text=True,
            timeout=10,
        )
        return res.returncode == 0
    except Exception:
        return False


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
        if os.name == "nt" and not os.environ.get("PYTEST_CURRENT_TEST"):
            self.apply_ntfs_acls()

    def apply_ntfs_acls(self) -> dict[str, bool]:
        """Restrict sensitive directories (secure, certificates, config, backups, logs, data) on Windows NTFS."""
        return {
            "secure": harden_path_permissions(self.secure_dir),
            "certificates": harden_path_permissions(self.certificates_dir),
            "config": harden_path_permissions(self.config_dir),
            "backups": harden_path_permissions(self.backups_dir),
            "logs": harden_path_permissions(self.logs_dir),
            "data": harden_path_permissions(self.data_dir),
        }

    def server_mt5_data_path(self, server_id: str) -> Path:
        """Return isolated ManagerAPI data_path for a single server worker."""
        path = self.servers_data_dir / server_id / "mt5_api"
        path.mkdir(parents=True, exist_ok=True)
        return path
