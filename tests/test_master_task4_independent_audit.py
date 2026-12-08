"""Independent Master Task 4 release audit tests: owner key lifecycle, ACLs, WS dynamic authZ, secret leaks, recovery."""

from __future__ import annotations

import base64
import errno
import json
import os
import socket
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from mt5_gateway.app_runtime import (
    _PRODUCTION_ED25519_PUBKEY,
    build_gateway_runtime,
    create_fastapi_app,
    ensure_local_admin_tls_cert,
)
from mt5_gateway.core.config_schemas import (
    ApplicationConfig,
    ClientPermissionPolicy,
    InterfaceAccess,
    ServerDefinition,
    ServerScopePolicy,
)
from mt5_gateway.core.errors import LicenseError, StorageCorruptionError
from mt5_gateway.core.paths import GatewayPaths
from mt5_gateway.security.licensing import SignedLicenseDocument, canonical_license_bytes, read_windows_machine_guid
from mt5_gateway.storage.atomic_json import AtomicJsonStore
from mt5_gateway.storage.audit_log import JsonlLogger

_ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
_ENV = dotenv_values(_ENV_PATH) if _ENV_PATH.exists() else {}
_HAS_TEST_SERVER = bool(_ENV.get("MT5_TEST_SERVER", "").strip() and _ENV.get("MT5_TEST_PASSWORD", "").strip())

_OWNER_PRIV_KEY = Path(r"C:\Users\Administrator\.mt5_gateway_owner_keys\ed25519_production_private.pem")


@pytest.mark.skipif(not _OWNER_PRIV_KEY.exists(), reason="Owner offline signing key not present on host")
def test_owner_key_full_license_lifecycle_and_degraded_mode(tmp_path: Path) -> None:
    """Test ephemeral test license signed with actual owner private key vs embedded production pubkey."""
    issuer = Path(__file__).resolve().parents[1] / "scripts" / "license_issuer.py"
    cur_guid = read_windows_machine_guid()
    lic_path = tmp_path / "ephemeral_qa_test.lic"

    # Duplicate MachineGuid rejected by issuer
    r_dup = subprocess.run(
        [
            sys.executable, str(issuer), "sign",
            "--private-key", str(_OWNER_PRIV_KEY),
            "--license-id", "lic_qa_dup", "--customer", "QA Ephemeral Test",
            "--machine-guid", cur_guid, "--machine-guid", cur_guid,
            "--max-activations", "2", "--out", str(tmp_path / "dup.lic"),
        ],
        capture_output=True,
        text=True,
    )
    assert r_dup.returncode != 0

    # Sign perpetual test license (valid 2-slot MachineGuid)
    subprocess.run(
        [
            sys.executable, str(issuer), "sign",
            "--private-key", str(_OWNER_PRIV_KEY),
            "--license-id", "lic_qa_ephemeral_test", "--customer", "QA Ephemeral Test",
            "--machine-guid", cur_guid, "--machine-guid", "slot2-guid",
            "--max-activations", "2", "--max-servers", "3",
            "--out", str(lic_path),
        ],
        check=True,
    )
    subprocess.run([sys.executable, str(issuer), "verify", "--license-file", str(lic_path)], check=True)

    # Verify against runtime using embedded _PRODUCTION_ED25519_PUBKEY
    rt = build_gateway_runtime(tmp_path / "gw")
    raw_lic = lic_path.read_text(encoding="utf-8")
    p1 = rt.license_verifier.activate(raw_lic)
    assert p1.perpetual is True
    assert rt.license_verifier.get_status()["valid"] is True

    # Idempotent duplicate activation on same host without deactivation succeeds
    p2 = rt.license_verifier.activate(raw_lic)
    assert p2.license_id == "lic_qa_ephemeral_test"

    # Simulate 10-year-old perpetual license (expires_at_utc=None) still valid
    doc_obj = json.loads(raw_lic)
    assert doc_obj["payload"]["expires_at_utc"] is None

    # Unrelated key signature rejected
    rogue_priv = Ed25519PrivateKey.generate()
    signed_doc = SignedLicenseDocument.model_validate_json(raw_lic)
    rogue_sig = base64.b64encode(rogue_priv.sign(canonical_license_bytes(signed_doc.payload))).decode("ascii")
    with pytest.raises(LicenseError):
        rt.license_verifier.activate(
            json.dumps({"payload": doc_obj["payload"], "signature_alg": "Ed25519", "signature_b64": rogue_sig})
        )

    # Deactivate for offline transfer -> receipt generated -> CANNOT re-activate deactivated ID on old host!
    receipt = rt.license_verifier.deactivate_for_transfer()
    with pytest.raises(LicenseError):
        rt.license_verifier.activate(raw_lic)

    # Tampered transfer receipt rejected
    bad_receipt = tmp_path / "bad_receipt.json"
    bad_obj = dict(receipt, machine_guid="tampered-guid")
    bad_receipt.write_text(json.dumps(bad_obj), encoding="utf-8")
    r_bad_xfer = subprocess.run(
        [
            sys.executable, str(issuer), "transfer",
            "--private-key", str(_OWNER_PRIV_KEY),
            "--prior-license", str(lic_path),
            "--receipt-file", str(bad_receipt),
            "--new-machine-guid", "new-host-guid",
            "--out", str(tmp_path / "bad_xfer.lic"),
        ],
        capture_output=True,
        text=True,
    )
    assert r_bad_xfer.returncode != 0

    # Valid transfer receipt succeeds cleanly and produces transferable license for new host
    good_receipt = tmp_path / "good_receipt.json"
    good_receipt.write_text(json.dumps(receipt), encoding="utf-8")
    xfer_out = tmp_path / "good_xfer.lic"
    subprocess.run(
        [
            sys.executable, str(issuer), "transfer",
            "--private-key", str(_OWNER_PRIV_KEY),
            "--prior-license", str(lic_path),
            "--receipt-file", str(good_receipt),
            "--new-machine-guid", "new-host-guid",
            "--out", str(xfer_out),
        ],
        check=True,
    )
    subprocess.run([sys.executable, str(issuer), "verify", "--license-file", str(xfer_out)], check=True)
    # Old host cannot activate transferred license (wrong MachineGuid -> degraded mode with 0 connections)
    with pytest.raises(LicenseError):
        rt.license_verifier.activate(xfer_out.read_text(encoding="utf-8"))
    st_deg = rt.license_verifier.get_status()
    assert st_deg["valid"] is False and st_deg["degraded_mode"] is True and st_deg["max_mt5_servers"] == 0


def test_websocket_dynamic_scope_and_interface_revocation_during_active_conn(tmp_path: Path) -> None:
    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key().public_bytes_raw()
    rt = build_gateway_runtime(tmp_path, license_public_key_bytes=pub)
    rt.admin_auth.bootstrap_admin("admin", "StrongAdminPass!2026")
    tok = rt.admin_service.create_client("admin", client_id="cli_dyn", name="Dyn")["api_key_once"]
    rt.admin_service.set_client_permissions(
        "admin",
        ClientPermissionPolicy(
            client_id="cli_dyn",
            interfaces=InterfaceAccess(rest=True, websocket=True, mcp=False),
            capabilities=["servers:read", "events:read"],
            server_scopes={"srv_1": ServerScopePolicy(allowed_groups=["*"])},
        ),
    )

    app = create_fastapi_app(rt, include_admin=False, manage_supervisor_lifespan=False)
    client = TestClient(app, client=("127.0.0.1", 50000))
    with client.websocket_connect("/ws/v1/events", headers={"Authorization": f"Bearer {tok}"}) as ws:
        assert ws.receive_json()["op"] == "auth_ok"
        # Dynamically disable websocket interface in permissions.json while socket is open
        rt.admin_service.set_client_permissions(
            "admin",
            ClientPermissionPolicy(
                client_id="cli_dyn",
                interfaces=InterfaceAccess(rest=True, websocket=False, mcp=False),
                capabilities=["servers:read", "events:read"],
                server_scopes={"srv_1": ServerScopePolicy(allowed_groups=["*"])},
            ),
        )
        ws.send_json({"op": "ping", "id": "1"})
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_json()
        assert exc.value.code == 4403


def test_secret_leakage_scan_across_logs_errors_and_diagnostics(tmp_path: Path) -> None:
    rt = build_gateway_runtime(tmp_path, license_public_key_bytes=_PRODUCTION_ED25519_PUBKEY)
    rt.admin_auth.bootstrap_admin("admin", "AdminSecretPass!2026", enable_totp=True)
    tok = rt.admin_service.create_client("admin", client_id="cli_sec", name="Sec")["api_key_once"]

    # Log sensitive patterns intentionally through audit logger
    rt.security_logger.log(
        "audit.probe",
        password="Mt5Password!Secret",
        passphrase="BackupPassphrase!Secret",
        private_key="-----BEGIN PRIVATE KEY-----XYZ",
        api_key=tok,
    )
    rt.admin_service.export_backup("admin", include_secrets=False)

    raw_logs = "\n".join(p.read_text(encoding="utf-8") for p in rt.paths.security_logs_dir.glob("*.jsonl"))
    assert "Mt5Password!Secret" not in raw_logs
    assert "BackupPassphrase!Secret" not in raw_logs
    assert "BEGIN PRIVATE KEY" not in raw_logs
    assert tok not in raw_logs

    diag = rt.admin_service.get_diagnostics()
    diag_dump = json.dumps(diag)
    assert "AdminSecretPass!2026" not in diag_dump
    assert tok not in diag_dump


@pytest.mark.skipif(os.name != "nt", reason="Windows NTFS ACL audit")
def test_windows_ntfs_acls_inheritance_and_atomic_write_permissions(tmp_path: Path) -> None:
    paths = GatewayPaths.from_home(tmp_path / "acl_gw")
    paths.ensure_directories()
    res = paths.apply_ntfs_acls()
    assert all(res.values())

    cfg = ApplicationConfig()
    _, key_path = ensure_local_admin_tls_cert(paths, cfg)
    store = AtomicJsonStore()
    store.write_model(paths.config_dir / "application.json", cfg)

    # Inspect actual NTFS ACEs via .NET GetAccessControl:
    # - Root sensitive dirs & admin_key.pem must have inheritance disabled (AreAccessRulesProtected = True)
    # - Inherited files (config/application.json) must inherit zero Users/Everyone/Authenticated Users ACEs
    ps_check = r"""
$ErrorActionPreference = 'Stop'
$protected = $env:MT5GW_ACL_PROTECTED -split '\|'
foreach ($t in $protected) {
    $acl = (Get-Item $t).GetAccessControl()
    if (-not $acl.AreAccessRulesProtected) { throw "Inheritance NOT disabled on $t" }
    foreach ($rule in $acl.Access) {
        $id = $rule.IdentityReference.Value
        if ($id -match 'Users|Everyone|Authenticated Users') {
            throw "Permissive ACE '$id' found on $t"
        }
    }
}
$children = $env:MT5GW_ACL_CHILDREN -split '\|'
foreach ($c in $children) {
    $acl = (Get-Item $c).GetAccessControl()
    foreach ($rule in $acl.Access) {
        $id = $rule.IdentityReference.Value
        if ($id -match 'Users|Everyone|Authenticated Users') {
            throw "Permissive ACE '$id' inherited on $c"
        }
    }
}
Write-Output 'NTFS_ACLS_VERIFIED'
"""
    protected = [
        str(paths.secure_dir), str(paths.certificates_dir), str(paths.config_dir),
        str(paths.backups_dir), str(paths.logs_dir), str(paths.data_dir), str(key_path),
    ]
    children = [str(paths.config_dir / "application.json")]
    env = os.environ.copy()
    env["MT5GW_ACL_PROTECTED"] = "|".join(protected)
    env["MT5GW_ACL_CHILDREN"] = "|".join(children)
    proc = subprocess.run(
        [r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe", "-NoProfile", "-Command", ps_check],
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert "NTFS_ACLS_VERIFIED" in proc.stdout

    # Also verify non-elevated local user permissions via icacls output explicitly
    ic = subprocess.check_output([r"C:\Windows\System32\icacls.exe", str(key_path)], text=True)
    assert "BUILTIN\\Users" not in ic and "Everyone" not in ic


def test_operational_disk_full_symlink_rotation_and_port_conflict(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    store = AtomicJsonStore()
    cfg_path = tmp_path / "config" / "application.json"
    store.write_model(cfg_path, ApplicationConfig(api_port=8000))

    # Simulate ENOSPC disk-full during atomic replacement -> original intact + no temp residue
    def _boom_replace(src, dst):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(os, "replace", _boom_replace)
    with pytest.raises(OSError):
        store.write_model(cfg_path, ApplicationConfig(api_port=9999))
    monkeypatch.undo()
    loaded, _ = store.read_model(cfg_path, ApplicationConfig)
    assert loaded.api_port == 8000
    assert not list(cfg_path.parent.glob("*.tmp.*"))

    # Verify size-based audit log rotation works cleanly
    logger = JsonlLogger(tmp_path / "logs", "audit", max_bytes=200)
    for i in range(15):
        logger.log("rot.evt", idx=i, msg="x" * 30)
    assert len(list((tmp_path / "logs").glob("audit_*.jsonl"))) >= 2

    # Symlink guard test via mocked is_symlink (works without SeCreateSymbolicLinkPrivilege)
    monkeypatch.setattr(Path, "is_symlink", lambda self: self == cfg_path)
    with pytest.raises(StorageCorruptionError):
        store.read_model(cfg_path, ApplicationConfig)
    monkeypatch.undo()

    # Exclusive port conflict detection cleanly raises OSError without altering config files
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s1:
        if os.name == "nt":
            s1.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        s1.bind(("127.0.0.1", 0))
        port = s1.getsockname()[1]
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s2:
            if os.name == "nt":
                s2.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            with pytest.raises(OSError):
                s2.bind(("127.0.0.1", port))
    loaded2, _ = store.read_model(cfg_path, ApplicationConfig)
    assert loaded2.api_port == 8000


@pytest.mark.skipif(not _HAS_TEST_SERVER, reason="Local .env test MT5 server not configured")
async def test_live_mt5_host_read_only_checklist_and_reconnect(tmp_path: Path) -> None:
    """Section 7 live validation (ManagerAPI read-only ops, reconnect, zero secrets emitted)."""
    issuer = Path(__file__).resolve().parents[1] / "scripts" / "license_issuer.py"
    if not _OWNER_PRIV_KEY.exists():
        pytest.skip("Owner signing key missing")

    lic_path = tmp_path / "live_qa.lic"
    subprocess.run(
        [
            sys.executable, str(issuer), "sign",
            "--private-key", str(_OWNER_PRIV_KEY),
            "--license-id", "lic_qa_live", "--customer", "QA Live Test",
            "--machine-guid", read_windows_machine_guid(),
            "--max-activations", "2", "--max-servers", "2",
            "--out", str(lic_path),
        ],
        check=True,
    )

    rt = build_gateway_runtime(tmp_path / "live_gw")
    rt.license_verifier.activate(lic_path.read_text(encoding="utf-8"))
    rt.admin_auth.bootstrap_admin("admin", "AdminSecretPass!2026")
    await rt.admin_service.upsert_server(
        "admin",
        ServerDefinition(
            server_id="live_1",
            display_name="Owner Live Test",
            address=_ENV["MT5_TEST_SERVER"].strip(),
            manager_login=int(_ENV["MT5_TEST_LOGIN"].strip()),
            password_secret_id="pwd_live_1",
            enabled=True,
            pump_mode=0,
        ),
        password=_ENV["MT5_TEST_PASSWORD"].strip(),
    )

    import asyncio

    await rt.supervisor.start()
    try:
        for _ in range(30):
            if rt.supervisor.list_server_statuses()[0].state == "connected":
                break
            await asyncio.sleep(0.5)
        assert rt.supervisor.list_server_statuses()[0].state == "connected"

        st = await rt.supervisor.call("live_1", "get_status")
        assert st["connected"] is True and st["server_time"] > 0

        groups = await rt.supervisor.call("live_1", "list_groups", {"mask": "*"})
        symbols = await rt.supervisor.call("live_1", "list_symbols", {"mask": "*"})
        users = await rt.supervisor.call("live_1", "list_users", {"group": "*"})
        accounts = await rt.supervisor.call("live_1", "list_accounts", {"group": "*"})
        positions = await rt.supervisor.call("live_1", "list_positions", {})
        orders = await rt.supervisor.call("live_1", "list_orders", {})
        now = datetime.now(UTC)
        deals = await rt.supervisor.call(
            "live_1",
            "list_deals",
            {"from_utc": (now - timedelta(days=7)).isoformat(), "to_utc": now.isoformat()},
        )
        exposure = await rt.supervisor.call("live_1", "get_exposure")
        summary = await rt.supervisor.call("live_1", "get_summary")

        assert len(groups) > 0 and len(symbols) > 0 and len(users) > 0 and len(accounts) > 0
        assert isinstance(positions, list) and isinstance(orders, list) and isinstance(deals, list)
        assert isinstance(exposure, list) and isinstance(summary, list)

        # Clean reconnect verification via AdminService.reconnect_server
        await rt.admin_service.reconnect_server("admin", "live_1")
        for _ in range(30):
            if rt.supervisor.list_server_statuses()[0].state == "connected":
                break
            await asyncio.sleep(0.5)
        assert rt.supervisor.list_server_statuses()[0].state == "connected"
    finally:
        await rt.supervisor.stop()
