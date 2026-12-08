"""Integrity-checked backup export and restore (never writes plaintext secrets)."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import tempfile
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from mt5_gateway.core.config_schemas import (
    AdminUsersConfig,
    ApplicationConfig,
    ClientsConfig,
    PermissionsConfig,
    ServersConfig,
)
from mt5_gateway.core.errors import ValidationError
from mt5_gateway.core.paths import GatewayPaths
from mt5_gateway.storage.atomic_json import AtomicJsonStore, atomic_write_bytes

CONFIG_FILES = (
    ("application.json", ApplicationConfig),
    ("servers.json", ServersConfig),
    ("clients.json", ClientsConfig),
    ("permissions.json", PermissionsConfig),
    ("admin_users.json", AdminUsersConfig),
)


_ALLOWED_ARCHIVE_PREFIXES = ("config/", "secure/")
_ALLOWED_ARCHIVE_EXACT = frozenset(
    {
        "manifest.json",
        "config/application.json",
        "config/servers.json",
        "config/clients.json",
        "config/permissions.json",
        "config/admin_users.json",
        "config/license.lic",
        "secure/protected_secrets.enc",
    }
)


def _safe_stage_path(stage: Path, member_name: str) -> Path:
    norm = member_name.replace("\\", "/")
    if norm.startswith("/") or ".." in norm.split("/"):
        raise ValidationError(f"Unsafe path in backup archive: {member_name}")
    if norm not in _ALLOWED_ARCHIVE_EXACT:
        raise ValidationError(f"Unexpected entry in backup archive: {member_name}")
    resolved_stage = stage.resolve()
    target = (resolved_stage / norm).resolve()
    if resolved_stage not in target.parents and target != resolved_stage:
        raise ValidationError(f"Path escape detected in backup archive: {member_name}")
    return target


def _derive_key(passphrase: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=310_000,
    )
    return kdf.derive(passphrase.encode("utf-8"))


class BackupManager:
    """Creates and restores SHA-256 verified configuration archives."""

    def __init__(self, paths: GatewayPaths, json_store: AtomicJsonStore) -> None:
        self._paths = paths
        self._json = json_store

    def export_backup(
        self,
        *,
        label: str = "manual",
        include_encrypted_secrets: bool = False,
        secrets_passphrase: str | None = None,
    ) -> Path:
        """Create a verified ZIP backup under backups/; secrets require explicit passphrase."""
        if include_encrypted_secrets and (not secrets_passphrase or len(secrets_passphrase) < 12):
            raise ValidationError("Passphrase (>= 12 chars) is required to include encrypted secrets in backup.")

        ts = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        safe_label = "".join(c for c in label if c.isalnum() or c in ("-", "_")) or "backup"
        dest = self._paths.backups_dir / f"backup_{safe_label}_{ts}.zip"
        manifest: dict[str, str] = {}

        with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for fname, _ in CONFIG_FILES:
                fp = self._paths.config_dir / fname
                if fp.exists():
                    data = fp.read_bytes()
                    arc = f"config/{fname}"
                    zf.writestr(arc, data)
                    manifest[arc] = hashlib.sha256(data).hexdigest()

            lic = self._paths.config_dir / "license.lic"
            if lic.exists():
                data = lic.read_bytes()
                zf.writestr("config/license.lic", data)
                manifest["config/license.lic"] = hashlib.sha256(data).hexdigest()

            if include_encrypted_secrets and secrets_passphrase:
                vault = self._paths.secure_dir / "protected_secrets.dat"
                if vault.exists():
                    salt = os.urandom(16)
                    nonce = os.urandom(12)
                    key = _derive_key(secrets_passphrase, salt)
                    ct = AESGCM(key).encrypt(nonce, vault.read_bytes(), b"mt5gw-backup-vault-v1")
                    wrapped = json.dumps(
                        {
                            "kdf": "pbkdf2-sha256",
                            "iterations": 310_000,
                            "salt_b64": base64.b64encode(salt).decode("ascii"),
                            "nonce_b64": base64.b64encode(nonce).decode("ascii"),
                            "ciphertext_b64": base64.b64encode(ct).decode("ascii"),
                        }
                    ).encode("utf-8")
                    zf.writestr("secure/protected_secrets.enc", wrapped)
                    manifest["secure/protected_secrets.enc"] = hashlib.sha256(wrapped).hexdigest()

            manifest_bytes = json.dumps({"created_at_utc": ts, "files": manifest}, indent=2, sort_keys=True).encode(
                "utf-8"
            )
            zf.writestr("manifest.json", manifest_bytes)
        return dest

    def restore_backup(self, archive_path: Path, *, secrets_passphrase: str | None = None) -> list[str]:
        """Validate archive manifest + schemas in staging before applying atomically."""
        if archive_path.is_symlink() or not archive_path.exists():
            raise ValidationError(f"Backup archive not found or unsafe: {archive_path}")

        with tempfile.TemporaryDirectory(prefix="mt5gw_restore_") as tmp_dir:
            stage = Path(tmp_dir)
            with zipfile.ZipFile(archive_path, "r") as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    target = _safe_stage_path(stage, info.filename)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(info, "r") as src, open(target, "wb") as dst:
                        dst.write(src.read())

            manifest_file = stage / "manifest.json"
            if not manifest_file.exists():
                raise ValidationError("Backup archive missing manifest.json")
            manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
            files_map: dict[str, str] = manifest.get("files", {})

            # 1. Verify all SHA-256 digests and schemas in staging first
            for arc, expected_sha in files_map.items():
                staged_file = _safe_stage_path(stage, arc)
                if not staged_file.exists():
                    raise ValidationError(f"Missing archived file listed in manifest: {arc}")
                actual_sha = hashlib.sha256(staged_file.read_bytes()).hexdigest()
                if actual_sha != expected_sha:
                    raise ValidationError(f"Checksum mismatch in backup archive for {arc}")

            for fname, model_cls in CONFIG_FILES:
                staged_cfg = stage / "config" / fname
                if staged_cfg.exists():
                    self._json._parse_and_verify(staged_cfg, model_cls, allow_template_sha=False)

            decrypted_vault_bytes: bytes | None = None
            enc_vault = stage / "secure" / "protected_secrets.enc"
            if enc_vault.exists():
                if not secrets_passphrase:
                    raise ValidationError("Backup contains encrypted secrets; secrets_passphrase is required.")
                blob = json.loads(enc_vault.read_text(encoding="utf-8"))
                salt = base64.b64decode(blob["salt_b64"])
                nonce = base64.b64decode(blob["nonce_b64"])
                ct = base64.b64decode(blob["ciphertext_b64"])
                key = _derive_key(secrets_passphrase, salt)
                decrypted_vault_bytes = AESGCM(key).decrypt(nonce, ct, b"mt5gw-backup-vault-v1")

            # 2. Take automatic pre-restore backup before touching live config
            self.export_backup(label="pre_restore")

            # 3. Apply atomically
            restored: list[str] = []
            for fname, _ in CONFIG_FILES:
                staged_cfg = stage / "config" / fname
                if staged_cfg.exists():
                    atomic_write_bytes(self._paths.config_dir / fname, staged_cfg.read_bytes())
                    restored.append(f"config/{fname}")

            staged_lic = stage / "config" / "license.lic"
            if staged_lic.exists():
                atomic_write_bytes(self._paths.config_dir / "license.lic", staged_lic.read_bytes())
                restored.append("config/license.lic")

            if decrypted_vault_bytes is not None:
                atomic_write_bytes(self._paths.secure_dir / "protected_secrets.dat", decrypted_vault_bytes)
                restored.append("secure/protected_secrets.dat")

            return restored
