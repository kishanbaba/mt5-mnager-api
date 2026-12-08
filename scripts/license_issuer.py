"""Owner-only offline Ed25519 license signing, verification, and transfer utility.

SECURITY WARNING: Run this tool strictly in the owner's offline environment.
Never copy private keys or this signing utility into the customer portable package.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

# Ensure application/ is importable when run from repo root
_REPO_ROOT = Path(__file__).resolve().parents[1]
_APP_DIR = _REPO_ROOT / "application"
if str(_APP_DIR) not in sys.path:
    sys.path.insert(0, str(_APP_DIR))

from mt5_gateway.security.licensing import LicensePayload, SignedLicenseDocument, canonical_license_bytes  # noqa: E402


def _assert_outside_repo(target: Path, allow_repo: bool) -> None:
    resolved = target.resolve()
    if not allow_repo and (_REPO_ROOT in resolved.parents or resolved == _REPO_ROOT):
        raise ValueError(
            f"Refusing to write private key inside repository ({resolved}). "
            "Store private keys outside the repo or pass --allow-repo-path explicitly."
        )


def cmd_keygen(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    _assert_outside_repo(out_dir, allow_repo=bool(args.allow_repo_path))
    out_dir.mkdir(parents=True, exist_ok=True)

    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key()
    enc = (
        serialization.BestAvailableEncryption(args.passphrase.encode("utf-8"))
        if args.passphrase
        else serialization.NoEncryption()
    )
    priv_pem = priv.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, enc)
    pub_pem = pub.public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    pub_b64 = base64.b64encode(pub.public_bytes_raw()).decode("ascii")

    priv_path = out_dir / "ed25519_private.pem"
    pub_path = out_dir / "ed25519_public.pem"
    pub_b64_path = out_dir / "ed25519_public.b64"
    priv_path.write_bytes(priv_pem)
    pub_path.write_bytes(pub_pem)
    pub_b64_path.write_text(pub_b64 + "\n", encoding="utf-8")

    fp = hashlib.sha256(pub.public_bytes_raw()).hexdigest()[:16]
    print(json.dumps({"out_dir": str(out_dir), "public_key_b64": pub_b64, "fingerprint": fp}, indent=2))
    return 0


def _load_private_key(path: Path, passphrase: str | None) -> Ed25519PrivateKey:
    key = serialization.load_pem_private_key(
        path.read_bytes(), password=(passphrase.encode("utf-8") if passphrase else None)
    )
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError("Private key is not an Ed25519PrivateKey.")
    return key


def _sign_payload(priv: Ed25519PrivateKey, payload: LicensePayload) -> dict[str, Any]:
    sig = base64.b64encode(priv.sign(canonical_license_bytes(payload))).decode("ascii")
    return {
        "payload": payload.model_dump(mode="json"),
        "signature_alg": "Ed25519",
        "signature_b64": sig,
    }


def cmd_sign(args: argparse.Namespace) -> int:
    guids = [g.strip().lower() for g in (args.machine_guid or []) if g.strip()]
    if not guids:
        raise ValueError("At least one --machine-guid is required for MachineGuid binding (OD-04).")
    if len(guids) != len(set(guids)):
        raise ValueError("Duplicate --machine-guid values are not permitted.")
    if len(guids) > args.max_activations:
        raise ValueError(f"Machine GUID count ({len(guids)}) exceeds max_activations ({args.max_activations}).")

    entitlements = json.loads(args.entitlements_json) if args.entitlements_json else {
        "rest_api": True,
        "websocket": True,
        "mcp_server": True,
    }
    payload = LicensePayload(
        license_version=1,
        license_id=args.license_id,
        customer_name=args.customer,
        issued_at_utc=datetime.now(UTC),
        edition=args.edition,
        perpetual=True,
        expires_at_utc=None,
        max_activations=args.max_activations,
        max_mt5_servers=args.max_servers,
        entitlements=entitlements,
        binding={"mode": "windows_machine_guid_soft", "machine_guids": guids},
    )
    priv = _load_private_key(Path(args.private_key), args.passphrase)
    doc = _sign_payload(priv, payload)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Signed perpetual license '{args.license_id}' -> {out_path}")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    if args.public_key_b64:
        pub_raw = base64.b64decode(args.public_key_b64.strip())
    elif args.public_key_pem:
        pub_obj = serialization.load_pem_public_key(Path(args.public_key_pem).read_bytes())
        if not isinstance(pub_obj, Ed25519PublicKey):
            raise ValueError("Not an Ed25519 public key")
        pub_raw = pub_obj.public_bytes_raw()
    else:
        from mt5_gateway.app_runtime import _PRODUCTION_ED25519_PUBKEY
        pub_raw = _PRODUCTION_ED25519_PUBKEY

    doc = SignedLicenseDocument.model_validate_json(Path(args.license_file).read_text(encoding="utf-8"))
    pub = Ed25519PublicKey.from_public_bytes(pub_raw)
    pub.verify(base64.b64decode(doc.signature_b64), canonical_license_bytes(doc.payload))
    print(json.dumps({"valid_signature": True, "license_id": doc.payload.license_id, "customer_name": doc.payload.customer_name, "perpetual": doc.payload.perpetual, "max_mt5_servers": doc.payload.max_mt5_servers, "max_activations": doc.payload.max_activations, "binding": doc.payload.binding}, indent=2))
    return 0


def cmd_transfer(args: argparse.Namespace) -> int:
    """Validate an offline deactivation receipt SHA-256 and issue an updated .lic replacing old MachineGuid."""
    receipt = json.loads(Path(args.receipt_file).read_text(encoding="utf-8"))
    body = {k: v for k, v in receipt.items() if k != "receipt_sha256"}
    expected_sha = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    if expected_sha != receipt.get("receipt_sha256"):
        raise ValueError("Deactivation receipt SHA-256 integrity check failed.")

    old_doc = SignedLicenseDocument.model_validate_json(Path(args.prior_license).read_text(encoding="utf-8"))
    if old_doc.payload.license_id != receipt.get("license_id"):
        raise ValueError("Receipt license_id does not match prior license.")

    old_guid = str(receipt["machine_guid"]).strip().lower()
    new_guid = args.new_machine_guid.strip().lower()
    guids = [str(g).strip().lower() for g in (old_doc.payload.binding.get("machine_guids") or [])]
    if old_guid not in guids:
        raise ValueError("Deactivated MachineGuid was not bound on the prior license.")
    updated_guids = [new_guid if g == old_guid else g for g in guids]
    if len(set(updated_guids)) > old_doc.payload.max_activations:
        raise ValueError("Transfer exceeds max_activations limit.")

    new_payload = old_doc.payload.model_copy(
        update={
            "license_id": args.new_license_id or f"{old_doc.payload.license_id}_xfer",
            "issued_at_utc": datetime.now(UTC),
            "binding": {"mode": "windows_machine_guid_soft", "machine_guids": updated_guids, "transferred_from": old_guid},
        }
    )
    priv = _load_private_key(Path(args.private_key), args.passphrase)
    new_doc = _sign_payload(priv, new_payload)
    out_path = Path(args.out)
    out_path.write_text(json.dumps(new_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Transferred license to MachineGuid={new_guid} -> {out_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="license_issuer", description="Offline Ed25519 license utility (Owner-Only)")
    sub = p.add_subparsers(dest="cmd", required=True)

    kg = sub.add_parser("keygen", help="Generate offline Ed25519 private/public keypair outside repository")
    kg.add_argument("--out-dir", required=True)
    kg.add_argument("--passphrase", default=None)
    kg.add_argument("--allow-repo-path", action="store_true")

    sg = sub.add_parser("sign", help="Sign a perpetual offline MachineGuid-bound license")
    sg.add_argument("--private-key", required=True)
    sg.add_argument("--passphrase", default=None)
    sg.add_argument("--license-id", required=True)
    sg.add_argument("--customer", required=True)
    sg.add_argument("--machine-guid", action="append", required=True, help="Repeat up to 2 times for max activations")
    sg.add_argument("--max-activations", type=int, default=2, choices=[1, 2])
    sg.add_argument("--max-servers", type=int, default=5)
    sg.add_argument("--edition", default="enterprise")
    sg.add_argument("--entitlements-json", default=None)
    sg.add_argument("--out", required=True)

    vf = sub.add_parser("verify", help="Verify an offline license file against public key")
    vf.add_argument("--license-file", required=True)
    vf.add_argument("--public-key-b64", default=None)
    vf.add_argument("--public-key-pem", default=None)

    tr = sub.add_parser("transfer", help="Re-issue perpetual license using customer deactivation receipt")
    tr.add_argument("--private-key", required=True)
    tr.add_argument("--passphrase", default=None)
    tr.add_argument("--prior-license", required=True)
    tr.add_argument("--receipt-file", required=True)
    tr.add_argument("--new-machine-guid", required=True)
    tr.add_argument("--new-license-id", default=None)
    tr.add_argument("--out", required=True)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd == "keygen":
        return cmd_keygen(args)
    if args.cmd == "sign":
        return cmd_sign(args)
    if args.cmd == "verify":
        return cmd_verify(args)
    if args.cmd == "transfer":
        return cmd_transfer(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

