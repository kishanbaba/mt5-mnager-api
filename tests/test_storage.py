"""Unit tests for local file storage, DPAPI secrets, atomic JSON, WAL, and backups."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path

import pytest

from mt5_gateway.core.config_schemas import ApplicationConfig
from mt5_gateway.core.models import EventScope, GatewayEvent
from mt5_gateway.core.paths import GatewayPaths
from mt5_gateway.storage.atomic_json import AtomicJsonStore
from mt5_gateway.storage.audit_log import JsonlLogger
from mt5_gateway.storage.backup import BackupManager
from mt5_gateway.storage.dpapi_secrets import DpapiSecretStore
from mt5_gateway.storage.event_wal import EventRecoveryWal


def test_atomic_json_write_and_corruption_recovery(tmp_path: Path) -> None:
    store = AtomicJsonStore()
    cfg_path = tmp_path / "config" / "application.json"
    cfg1 = ApplicationConfig(api_port=8001)
    cfg2 = ApplicationConfig(api_port=8002)

    store.write_model(cfg_path, cfg1)
    store.write_model(cfg_path, cfg2)

    # Corrupt primary file
    cfg_path.write_text("{corrupt-json", encoding="utf-8")
    loaded, recovered = store.read_model(cfg_path, ApplicationConfig)
    assert recovered is True
    assert loaded.api_port == 8001
    assert any(p.name.startswith("application.json.corrupt.") for p in cfg_path.parent.iterdir())


@pytest.mark.skipif(os.name != "nt", reason="Windows DPAPI test")
def test_dpapi_secret_vault_roundtrip(tmp_path: Path) -> None:
    vault = DpapiSecretStore(tmp_path / "secure" / "protected_secrets.dat")
    vault.set_secret("srv_1_pwd", "SuperSecret!123")
    raw_disk = (tmp_path / "secure" / "protected_secrets.dat").read_bytes()
    assert b"SuperSecret!123" not in raw_disk
    assert vault.get_secret("srv_1_pwd") == "SuperSecret!123"
    assert vault.list_secret_ids() == ["srv_1_pwd"]
    assert vault.delete_secret("srv_1_pwd") is True
    assert vault.get_secret("srv_1_pwd") is None


def test_audit_logger_scrubs_secrets(tmp_path: Path) -> None:
    logger = JsonlLogger(tmp_path / "logs", "audit")
    logger.log(
        "test.event",
        password="my_password_123",
        header="Bearer mt5gw_v1_abc_secret999",
        nested={"api_key": "mt5gw_v1_xyz_123"},
    )
    entries = logger.tail(10)
    assert len(entries) == 1
    dumped = json.dumps(entries[0])
    assert "my_password_123" not in dumped
    assert "secret999" not in dumped
    assert "mt5gw_v1_xyz_123" not in dumped


def test_event_wal_truncates_partial_crash_tail(tmp_path: Path) -> None:
    wal = EventRecoveryWal(tmp_path / "wal", "srv_a", max_segment_bytes=1024, max_segments=3)
    for seq in (1, 2, 3):
        wal.append(
            GatewayEvent(
                event_id=f"evt_{seq}",
                server_id="srv_a",
                seq=seq,
                ts_utc=datetime.now(UTC),
                channel="server",
                event_type="server.connected",
                scope=EventScope(),
                data={"n": seq},
            )
        )
    # Append incomplete crash line without trailing newline
    seg = next((tmp_path / "wal" / "srv_a").glob("seg_*.jsonl"))
    with open(seg, "ab") as f:
        f.write(b'{"event_id":"partial_corrupt"')

    wal2 = EventRecoveryWal(tmp_path / "wal", "srv_a", max_segment_bytes=1024, max_segments=3)
    assert wal2.last_seq == 3
    evs, earliest, gap = wal2.read_after(1, limit=10)
    assert [e.seq for e in evs] == [2, 3]
    assert earliest == 1
    assert gap is False


def test_event_wal_enforces_24h_ttl_and_max_events_cap(tmp_path: Path) -> None:
    from datetime import timedelta

    wal = EventRecoveryWal(
        tmp_path / "wal2", "srv_b", max_events=3, retention_hours=24, max_segment_bytes=1024 * 1024, max_segments=5
    )
    old_ts = datetime.now(UTC) - timedelta(hours=25)
    wal.append(
        GatewayEvent(
            event_id="old",
            server_id="srv_b",
            seq=1,
            ts_utc=old_ts,
            channel="server",
            event_type="server.connected",
            scope=EventScope(),
        )
    )
    for seq in (2, 3, 4, 5):
        wal.append(
            GatewayEvent(
                event_id=f"new_{seq}",
                server_id="srv_b",
                seq=seq,
                ts_utc=datetime.now(UTC),
                channel="server",
                event_type="server.connected",
                scope=EventScope(),
            )
        )
    evs, _, _ = wal.read_after(0, limit=10)
    # Expired seq=1 excluded and total capped at newest 3 events (seq 3,4,5)
    assert [e.seq for e in evs] == [3, 4, 5]


def test_backup_export_and_restore_never_leaks_plaintext_secrets(tmp_path: Path) -> None:
    paths = GatewayPaths.from_home(tmp_path)
    paths.ensure_directories()
    store = AtomicJsonStore()
    store.write_model(paths.config_dir / "application.json", ApplicationConfig(api_port=9001))
    vault = DpapiSecretStore(paths.secure_dir / "protected_secrets.dat")
    vault.set_secret("srv_a", "SecretPwd!999")

    mgr = BackupManager(paths, store)
    archive = mgr.export_backup(
        label="test",
        include_encrypted_secrets=True,
        secrets_passphrase="StrongPassphrase!2026",
    )
    # Ensure plaintext secret does not appear anywhere in archive bytes
    assert b"SecretPwd!999" not in archive.read_bytes()

    # Modify live config, then restore
    store.write_model(paths.config_dir / "application.json", ApplicationConfig(api_port=9999))
    restored = mgr.restore_backup(archive, secrets_passphrase="StrongPassphrase!2026")
    assert "config/application.json" in restored
    loaded, _ = store.read_model(paths.config_dir / "application.json", ApplicationConfig)
    assert loaded.api_port == 9001
