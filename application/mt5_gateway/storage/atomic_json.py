"""Atomic, checksummed, schema-validated JSON store with corruption recovery."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel
from pydantic import ValidationError as PydanticValidationError

from mt5_gateway.core.errors import StorageCorruptionError
from mt5_gateway.storage.file_lock import FileLockManager

ModelT = TypeVar("ModelT", bound=BaseModel)


def _canonical_sha256(payload_dict: dict) -> str:
    encoded = json.dumps(payload_dict, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def atomic_write_bytes(target_path: Path, raw_bytes: bytes) -> None:
    """Write bytes atomically in the same directory using flush + fsync + os.replace."""
    if target_path.is_symlink():
        raise StorageCorruptionError(f"Refusing to overwrite symlink/reparse target: {target_path.name}")
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_name(f"{target_path.name}.tmp.{os.getpid()}.{uuid.uuid4().hex}")
    try:
        with open(tmp_path, "wb") as f:
            f.write(raw_bytes)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, target_path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


class AtomicJsonStore:
    """Reads/writes integrity-checked JSON config envelopes with .bak1/.bak2 recovery."""

    def __init__(self, lock_manager: FileLockManager | None = None) -> None:
        self._locks = lock_manager or FileLockManager()

    def write_model(
        self,
        path: Path,
        model: BaseModel,
        *,
        schema_version: int = 1,
    ) -> None:
        """Validate, rotate backups, compute SHA-256, and atomically write model."""
        payload = model.model_dump(mode="json")
        envelope = {
            "schema_version": schema_version,
            "updated_at_utc": datetime.now(UTC).isoformat(),
            "sha256": _canonical_sha256(payload),
            "payload": payload,
        }
        raw = json.dumps(envelope, indent=2, ensure_ascii=False).encode("utf-8")
        with self._locks.acquire(path):
            self._rotate_backups(path)
            atomic_write_bytes(path, raw)

    def read_model(
        self,
        path: Path,
        model_cls: type[ModelT],
        *,
        default_factory: type[ModelT] | None = None,
        allow_template_sha: bool = False,
    ) -> tuple[ModelT, bool]:
        """Load and verify model; returns (model, recovered_from_backup)."""
        if path.is_symlink():
            raise StorageCorruptionError(f"Refusing to read symlink/reparse config file: {path.name}")
        with self._locks.acquire(path):
            if not path.exists():
                if default_factory is not None:
                    default_obj = default_factory()
                    self.write_model(path, default_obj)
                    return default_obj, False
                raise FileNotFoundError(f"Missing required config file: {path}")

            try:
                return self._parse_and_verify(path, model_cls, allow_template_sha=allow_template_sha), False
            except Exception as primary_exc:
                # Quarantine corrupt primary file, then try .bak1 -> .bak2
                ts = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
                corrupt_path = path.with_name(f"{path.name}.corrupt.{ts}")
                shutil.copy2(path, corrupt_path)

                for bak_suffix in (".bak1", ".bak2"):
                    bak_path = path.with_name(f"{path.name}{bak_suffix}")
                    if bak_path.exists():
                        try:
                            recovered = self._parse_and_verify(
                                bak_path, model_cls, allow_template_sha=allow_template_sha
                            )
                            # Restore clean backup over primary atomically
                            atomic_write_bytes(path, bak_path.read_bytes())
                            return recovered, True
                        except Exception:
                            continue
                raise StorageCorruptionError(
                    f"Config file {path.name} is corrupt and no valid backup exists: {primary_exc}"
                ) from primary_exc

    def _rotate_backups(self, path: Path) -> None:
        bak1 = path.with_name(f"{path.name}.bak1")
        bak2 = path.with_name(f"{path.name}.bak2")
        if bak1.exists():
            shutil.copy2(bak1, bak2)
        if path.exists():
            shutil.copy2(path, bak1)

    def _parse_and_verify(
        self,
        path: Path,
        model_cls: type[ModelT],
        *,
        allow_template_sha: bool,
    ) -> ModelT:
        raw = path.read_text(encoding="utf-8")
        envelope = json.loads(raw)
        if not isinstance(envelope, dict) or "payload" not in envelope or "sha256" not in envelope:
            raise ValueError("Missing envelope fields (payload/sha256)")
        payload = envelope["payload"]
        if not isinstance(payload, dict):
            raise ValueError("Envelope payload must be a JSON object")
        expected_sha = _canonical_sha256(payload)
        stored_sha = envelope["sha256"]
        if not (allow_template_sha and stored_sha == "template") and stored_sha != expected_sha:
            raise ValueError(f"Checksum mismatch in {path.name}")
        try:
            return model_cls.model_validate(payload)
        except PydanticValidationError as exc:
            raise ValueError(f"Schema validation failed for {path.name}: {exc}") from exc
