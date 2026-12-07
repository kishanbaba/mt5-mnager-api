"""Windows DPAPI-encrypted local secret vault (secure/protected_secrets.dat)."""

from __future__ import annotations

import ctypes
import ctypes.wintypes
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from mt5_gateway.core.errors import StorageCorruptionError
from mt5_gateway.storage.atomic_json import atomic_write_bytes
from mt5_gateway.storage.file_lock import FileLockManager

CRYPTPROTECT_LOCAL_MACHINE = 0x04
CRYPTPROTECT_UI_FORBIDDEN = 0x01


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", ctypes.wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_ubyte)),
    ]


def dpapi_protect(plaintext: bytes, *, local_machine: bool = False) -> bytes:
    """Encrypt bytes using Windows DPAPI CryptProtectData."""
    if os.name != "nt":
        raise RuntimeError("Windows DPAPI is only supported on Windows platforms")
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    in_buf = (ctypes.c_ubyte * len(plaintext)).from_buffer_copy(plaintext)
    in_blob = _DATA_BLOB(len(plaintext), in_buf)
    out_blob = _DATA_BLOB()
    flags = CRYPTPROTECT_UI_FORBIDDEN | (CRYPTPROTECT_LOCAL_MACHINE if local_machine else 0)

    ok = crypt32.CryptProtectData(
        ctypes.byref(in_blob),
        "MT5ManagerGatewayVault",
        None,
        None,
        None,
        flags,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise ctypes.WinError()
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def dpapi_unprotect(ciphertext: bytes) -> bytes:
    """Decrypt bytes protected by Windows DPAPI CryptUnprotectData."""
    if os.name != "nt":
        raise RuntimeError("Windows DPAPI is only supported on Windows platforms")
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    in_buf = (ctypes.c_ubyte * len(ciphertext)).from_buffer_copy(ciphertext)
    in_blob = _DATA_BLOB(len(ciphertext), in_buf)
    out_blob = _DATA_BLOB()

    ok = crypt32.CryptUnprotectData(
        ctypes.byref(in_blob),
        None,
        None,
        None,
        None,
        CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise ctypes.WinError()
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


class DpapiSecretStore:
    """Manages MT5 Manager credentials and gateway pepper in protected_secrets.dat."""

    def __init__(
        self,
        vault_path: Path,
        *,
        local_machine: bool = False,
        lock_manager: FileLockManager | None = None,
    ) -> None:
        self._path = vault_path
        self._local_machine = local_machine
        self._locks = lock_manager or FileLockManager()

    def _load_map(self) -> dict[str, dict[str, str]]:
        if not self._path.exists():
            return {}
        try:
            encrypted = self._path.read_bytes()
            decrypted = dpapi_unprotect(encrypted)
            data = json.loads(decrypted.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Vault root must be a dict")
            return data
        except Exception as exc:
            raise StorageCorruptionError(f"Failed to decrypt secret vault {self._path.name}: {exc}") from exc

    def _save_map(self, data: dict[str, dict[str, str]]) -> None:
        raw = json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        encrypted = dpapi_protect(raw, local_machine=self._local_machine)
        atomic_write_bytes(self._path, encrypted)

    def set_secret(self, secret_id: str, plaintext: str) -> None:
        """Store or update a secret under secret_id."""
        with self._locks.acquire(self._path):
            data = self._load_map()
            data[secret_id] = {
                "value": plaintext,
                "updated_at_utc": datetime.now(UTC).isoformat(),
            }
            self._save_map(data)

    def get_secret(self, secret_id: str) -> str | None:
        """Retrieve plaintext secret for internal use only; returns None if missing."""
        with self._locks.acquire(self._path):
            data = self._load_map()
            entry = data.get(secret_id)
            return entry.get("value") if isinstance(entry, dict) else None

    def delete_secret(self, secret_id: str) -> bool:
        """Remove a secret from the vault."""
        with self._locks.acquire(self._path):
            data = self._load_map()
            if secret_id not in data:
                return False
            del data[secret_id]
            self._save_map(data)
            return True

    def list_secret_ids(self) -> list[str]:
        """Return secret identifiers only (never plaintext values)."""
        with self._locks.acquire(self._path):
            return sorted(self._load_map().keys())
