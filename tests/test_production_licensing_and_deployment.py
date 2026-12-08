"""Production licensing infrastructure, keypair separation, transfer, NTFS ACL, and setup CLI tests."""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from mt5_gateway.__main__ import main as cli_main
from mt5_gateway.app_runtime import _PRODUCTION_ED25519_PUBKEY, _PRODUCTION_ED25519_PUBKEY_B64, build_gateway_runtime
from mt5_gateway.core.errors import LicenseError
from mt5_gateway.core.paths import GatewayPaths
from mt5_gateway.security.licensing import read_windows_machine_guid


def test_production_pubkey_embedded_and_no_private_key_in_repo() -> None:
    assert len(_PRODUCTION_ED25519_PUBKEY) == 32
    repo_root = Path(__file__).resolve().parents[1]
    assert not hasattr(__import__("mt5_gateway.app_runtime", fromlist=["*"]), "_DEFAULT_PLACEHOLDER_PUBKEY")

    # Verify zero private key headers live anywhere in application/ or config/
    for folder in ("application", "config"):
        for pyf in (repo_root / folder).rglob("*"):
            if pyf.is_file() and pyf.suffix in (".py", ".json", ".pem", ".key", ".txt"):
                txt = pyf.read_text(encoding="utf-8", errors="replace")
                assert "BEGIN PRIVATE KEY" not in txt, f"Private key leaked in {pyf}"
                assert "BEGIN ENCRYPTED PRIVATE KEY" not in txt, f"Encrypted key leaked in {pyf}"

    # Verify external owner public key matches embedded production key if present on build machine
    ext_pub = Path(r"C:\Users\Administrator\.mt5_gateway_owner_keys\ed25519_production_public.b64")
    if ext_pub.exists():
        assert ext_pub.read_text(encoding="utf-8").strip() == _PRODUCTION_ED25519_PUBKEY_B64


def test_offline_license_issuer_perpetual_transfer_corrupt_and_revoked(tmp_path: Path) -> None:
    issuer_script = Path(__file__).resolve().parents[1] / "scripts" / "license_issuer.py"
    from scripts.license_issuer import cmd_keygen

    # Refuses writing keypair inside repository by default
    repo_bad = Path(__file__).resolve().parents[1] / "dist" / "_forbidden_test_key"
    ns_bad = type("Args", (), {"out_dir": str(repo_bad), "passphrase": None, "allow_repo_path": False})()
    with pytest.raises(ValueError):
        cmd_keygen(ns_bad)

    key_dir = tmp_path / "external_keys"
    r_kg = subprocess.run(
        [sys.executable, str(issuer_script), "keygen", "--out-dir", str(key_dir)],
        capture_output=True,
        text=True,
        check=True,
    )
    kg_info = json.loads(r_kg.stdout)
    pub_bytes = base64.b64decode(kg_info["public_key_b64"])

    # Issuing > 2 activations rejected by CLI
    bad_act = subprocess.run(
        [
            sys.executable, str(issuer_script), "sign",
            "--private-key", str(key_dir / "ed25519_private.pem"),
            "--license-id", "lic_bad", "--customer", "QA",
            "--machine-guid", "a", "--machine-guid", "b", "--machine-guid", "c",
            "--max-activations", "2", "--out", str(tmp_path / "bad.lic"),
        ],
        capture_output=True,
        text=True,
    )
    assert bad_act.returncode != 0

    # Sign perpetual test license bound to this machine + 1 secondary slot
    cur_guid = read_windows_machine_guid()
    lic_path = tmp_path / "qa_test.lic"
    subprocess.run(
        [
            sys.executable, str(issuer_script), "sign",
            "--private-key", str(key_dir / "ed25519_private.pem"),
            "--license-id", "lic_qa_01", "--customer", "QA Broker Test",
            "--machine-guid", cur_guid, "--machine-guid", "secondary-host-guid",
            "--max-activations", "2", "--max-servers", "4",
            "--out", str(lic_path),
        ],
        check=True,
    )
    subprocess.run(
        [
            sys.executable, str(issuer_script), "verify",
            "--license-file", str(lic_path),
            "--public-key-b64", kg_info["public_key_b64"],
        ],
        check=True,
    )

    rt = build_gateway_runtime(tmp_path / "gw_host1", license_public_key_bytes=pub_bytes)
    activated = rt.license_verifier.activate(lic_path.read_text(encoding="utf-8"))
    assert activated.perpetual is True and activated.max_activations == 2
    assert rt.license_verifier.get_status()["valid"] is True

    # Corrupted license JSON forces degraded mode with 0 new connections
    (rt.paths.config_dir / "license.lic").write_text("{corrupt", encoding="utf-8")
    st_corrupt = rt.license_verifier.get_status()
    assert st_corrupt["valid"] is False and st_corrupt["degraded_mode"] is True and st_corrupt["max_mt5_servers"] == 0

    # Re-activate cleanly, then deactivate & test offline transfer receipt to new MachineGuid
    rt.license_verifier.activate(lic_path.read_text(encoding="utf-8"))
    receipt = rt.license_verifier.deactivate_for_transfer()
    receipt_file = tmp_path / "transfer_receipt.json"
    receipt_file.write_text(json.dumps(receipt), encoding="utf-8")

    # Old host cannot re-use old license while deactivated receipt is active
    assert rt.license_verifier.get_status()["valid"] is False
    with pytest.raises(LicenseError):
        rt.license_verifier.verify_document(
            __import__("mt5_gateway.security.licensing", fromlist=["SignedLicenseDocument"]).SignedLicenseDocument.model_validate_json(
                lic_path.read_text(encoding="utf-8")
            )
        )

    # Owner issues transferred license replacing old MachineGuid with new MachineGuid
    xfer_lic = tmp_path / "qa_transferred.lic"
    subprocess.run(
        [
            sys.executable, str(issuer_script), "transfer",
            "--private-key", str(key_dir / "ed25519_private.pem"),
            "--prior-license", str(lic_path),
            "--receipt-file", str(receipt_file),
            "--new-machine-guid", "new-target-host-guid",
            "--out", str(xfer_lic),
        ],
        check=True,
    )
    xfer_doc = json.loads(xfer_lic.read_text(encoding="utf-8"))
    assert "new-target-host-guid" in xfer_doc["payload"]["binding"]["machine_guids"]
    assert cur_guid not in xfer_doc["payload"]["binding"]["machine_guids"]


def test_ntfs_acl_hardening_and_setup_cli_error_messages(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    home = tmp_path / "gw_setup"
    paths = GatewayPaths.from_home(home)
    paths.ensure_directories()
    if os.name == "nt":
        acl_res = paths.apply_ntfs_acls()
        assert acl_res["secure"] is True and acl_res["certificates"] is True and acl_res["config"] is True

    # Setup CLI failure on short password (<12 chars) gives actionable message
    monkeypatch.setenv("MT5GW_SETUP_ADMIN_PASS", "short")
    rc_pwd = cli_main(["--home", str(home), "setup", "--non-interactive", "--admin-user", "admin", "--no-totp"])
    out_pwd = capsys.readouterr().out
    if "MT5Manager SDK is missing" not in out_pwd:
        assert rc_pwd == 10 and "at least 12 characters" in out_pwd

    # Valid non-interactive setup succeeds (skipped server/client leaves clean degraded state)
    monkeypatch.setenv("MT5GW_SETUP_ADMIN_PASS", "StrongSetupPass!2026")
    rc_ok = cli_main(["--home", str(home), "setup", "--non-interactive", "--admin-user", "admin", "--no-totp"])
    out_ok = capsys.readouterr().out
    if "MT5Manager SDK is missing" not in out_ok:
        assert rc_ok == 0 and "Setup complete" in out_ok

    # verify-license fails cleanly on missing file
    rc_vlic = cli_main(["--home", str(home), "verify-license", "--file", str(tmp_path / "nonexistent.lic")])
    assert rc_vlic == 2
    assert "not found" in capsys.readouterr().out.lower()

    # verify-connectivity fails cleanly when server not configured
    rc_vconn = cli_main(["--home", str(home), "verify-connectivity", "--server-id", "missing_srv"])
    assert rc_vconn in (2, 4)
