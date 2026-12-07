"""Versioned configuration schema migration runner."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from mt5_gateway.core.config_schemas import CURRENT_CONFIG_SCHEMA_VERSION
from mt5_gateway.storage.atomic_json import _canonical_sha256, atomic_write_bytes

MigrationFn = Callable[[dict[str, Any]], dict[str, Any]]


class ConfigMigrationRunner:
    """Applies deterministic schema_version migrations with pre-migration backups."""

    def __init__(self) -> None:
        self._steps: dict[tuple[str, int], MigrationFn] = {}

    def register(self, config_name: str, from_version: int, fn: MigrationFn) -> None:
        self._steps[(config_name, from_version)] = fn

    def migrate_if_needed(self, path: Path, config_name: str, backup_fn: Callable[[str], Path] | None = None) -> bool:
        """Migrate envelope file in-place up to CURRENT_CONFIG_SCHEMA_VERSION; returns True if migrated."""
        if not path.exists():
            return False
        raw = json.loads(path.read_text(encoding="utf-8"))
        ver = int(raw.get("schema_version", 1))
        if ver >= CURRENT_CONFIG_SCHEMA_VERSION:
            return False
        if backup_fn is not None:
            backup_fn(f"pre_migration_v{ver}")
        payload = dict(raw.get("payload", {}))
        while ver < CURRENT_CONFIG_SCHEMA_VERSION:
            step = self._steps.get((config_name, ver))
            if step is not None:
                payload = step(payload)
            ver += 1
        raw["schema_version"] = CURRENT_CONFIG_SCHEMA_VERSION
        raw["payload"] = payload
        raw["sha256"] = _canonical_sha256(payload)
        atomic_write_bytes(path, json.dumps(raw, indent=2, ensure_ascii=False).encode("utf-8"))
        return True
