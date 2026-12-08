"""Offline Ed25519 perpetual license verification, MachineGuid soft-binding, transfer & degraded mode."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import platform
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pydantic import BaseModel, Field

from mt5_gateway.core.errors import LicenseError
from mt5_gateway.storage.atomic_json import atomic_write_bytes
from mt5_gateway.storage.audit_log import JsonlLogger


class LicensePayload(BaseModel):
    """Canonical offline perpetual license payload verified via Ed25519 public key."""

    license_version: int = 1
    license_id: str
    customer_name: str
    issued_at_utc: datetime
    edition: str = "standard"
    perpetual: bool = True
    # Perpetual licenses have expires_at_utc=None; kept optional for legacy/explicitly bounded keys
    expires_at_utc: datetime | None = None
    max_activations: int = Field(default=2, ge=1, le=2)
    max_mt5_servers: int = Field(default=10, ge=1)
    entitlements: dict[str, Any] = Field(default_factory=dict)
    binding: dict[str, Any] = Field(default_factory=dict)


class SignedLicenseDocument(BaseModel):
    payload: LicensePayload
    signature_alg: str = "Ed25519"
    signature_b64: str


@dataclass(frozen=True, slots=True)
class LicensePolicyHooks:
    """Owner-approved licensing policy (OD-06): perpetual, MachineGuid soft-bind, max 2 activations, zero new connections in degraded mode."""

    enforce_machine_binding: bool = True
    enforce_expiry: bool = False  # Valid perpetual licenses never expire through ordinary passage of time
    degraded_mode_on_invalid: bool = True


def canonical_license_bytes(payload: LicensePayload) -> bytes:
    """Serialize payload deterministically for Ed25519 signing/verification."""
    data = payload.model_dump(mode="json")
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def read_windows_machine_guid() -> str:
    """Read Windows HKLM\\SOFTWARE\\Microsoft\\Cryptography\\MachineGuid (soft binding)."""
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Cryptography",
                0,
                winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
            ) as key:
                val, _ = winreg.QueryValueEx(key, "MachineGuid")
                if val:
                    return str(val).strip().lower()
        except OSError:
            pass
    return hashlib.sha256(f"{platform.node()}|{platform.machine()}".encode()).hexdigest()[:36]


def local_machine_fingerprint() -> str:
    """Deterministic SHA-256 hash of Windows MachineGuid."""
    return hashlib.sha256(read_windows_machine_guid().encode("utf-8")).hexdigest()


class OfflineLicenseVerifier:
    """Verifies signed license.lic locally with zero outbound network calls."""

    def __init__(
        self,
        license_path: Path,
        public_key_bytes: bytes,
        audit_logger: JsonlLogger,
        *,
        policy_hooks: LicensePolicyHooks | None = None,
    ) -> None:
        self._path = license_path
        self._activation_meta_path = license_path.with_name("license_activation_state.json")
        self._revocation_path = license_path.with_name("license_revocations.json")
        self._public_key = Ed25519PublicKey.from_public_bytes(public_key_bytes)
        self._audit = audit_logger
        self._hooks = policy_hooks or LicensePolicyHooks()

    def _is_revoked(self, license_id: str) -> bool:
        if self._activation_meta_path.exists():
            try:
                meta = json.loads(self._activation_meta_path.read_text(encoding="utf-8"))
                if license_id in meta.get("deactivated_license_ids", []) or license_id in meta.get("revoked_license_ids", []):
                    return True
            except Exception:
                return True
        if self._revocation_path.exists():
            try:
                rev = json.loads(self._revocation_path.read_text(encoding="utf-8"))
                if license_id in rev.get("revoked_license_ids", []):
                    return True
            except Exception:
                return True
        return False

    def revoke_license(self, license_id: str, reason: str = "revoked") -> None:
        """Record a license ID as locally revoked so validation fails and degraded mode engages."""
        data: dict[str, Any] = {"revoked_license_ids": [], "reasons": {}}
        if self._revocation_path.exists():
            try:
                loaded = json.loads(self._revocation_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    data.update(loaded)
            except Exception:
                pass
        rev_ids = list(data.setdefault("revoked_license_ids", []))
        if license_id not in rev_ids:
            rev_ids.append(license_id)
        data["revoked_license_ids"] = rev_ids
        data.setdefault("reasons", {})[license_id] = reason
        atomic_write_bytes(self._revocation_path, json.dumps(data, indent=2).encode("utf-8"))
        self._audit.log("license.revoked", level="WARN", license_id=license_id, reason=reason)

    def verify_document(self, doc: SignedLicenseDocument) -> LicensePayload:
        """Verify Ed25519 signature, machine binding, activation count, and transfer state."""
        if doc.signature_alg != "Ed25519":
            raise LicenseError("Unsupported license signature algorithm.")
        try:
            sig = base64.b64decode(doc.signature_b64, validate=True)
            self._public_key.verify(sig, canonical_license_bytes(doc.payload))
        except (InvalidSignature, ValueError) as exc:
            self._audit.log("license.validation_failed", level="WARN", reason="invalid_signature")
            raise LicenseError("Offline license signature verification failed.") from exc

        if self._is_revoked(doc.payload.license_id):
            self._audit.log("license.validation_failed", level="WARN", reason="revoked_or_transferred", license_id=doc.payload.license_id)
            raise LicenseError("License was deactivated or revoked and cannot be validated.")

        if (
            self._hooks.enforce_expiry
            and not doc.payload.perpetual
            and doc.payload.expires_at_utc is not None
            and datetime.now(UTC) >= doc.payload.expires_at_utc
        ):
            self._audit.log("license.validation_failed", level="WARN", reason="expired", license_id=doc.payload.license_id)
            raise LicenseError("Offline license has expired.")

        if self._hooks.enforce_machine_binding:
            bound_guids = doc.payload.binding.get("machine_guids")
            bound_fp = doc.payload.binding.get("machine_fingerprint")
            cur_guid = read_windows_machine_guid()
            cur_fp = local_machine_fingerprint()
            if isinstance(bound_guids, list) and bound_guids:
                if len(bound_guids) > doc.payload.max_activations:
                    raise LicenseError("License exceeds maximum allowed activations (2).")
                if cur_guid not in [str(g).strip().lower() for g in bound_guids]:
                    self._audit.log(
                        "license.validation_failed", level="WARN", reason="machine_guid_mismatch", license_id=doc.payload.license_id
                    )
                    raise LicenseError("Offline license MachineGuid does not match this Windows host.")
            elif bound_fp and bound_fp != cur_fp:
                self._audit.log(
                    "license.validation_failed", level="WARN", reason="machine_fp_mismatch", license_id=doc.payload.license_id
                )
                raise LicenseError("Offline license fingerprint does not match this machine.")

        return doc.payload

    def activate(self, raw_json: str) -> LicensePayload:
        """Validate signed license JSON and persist atomically to config/license.lic."""
        doc = SignedLicenseDocument.model_validate_json(raw_json)
        # Clear previous local deactivation record only if re-activating with newer/explicit activation
        if self._activation_meta_path.exists():
            try:
                meta = json.loads(self._activation_meta_path.read_text(encoding="utf-8"))
                deact = meta.get("deactivated_license_ids", [])
                if doc.payload.license_id in deact:
                    deact.remove(doc.payload.license_id)
                    meta["deactivated_license_ids"] = deact
                    atomic_write_bytes(self._activation_meta_path, json.dumps(meta, indent=2).encode("utf-8"))
            except Exception:
                pass
        payload = self.verify_document(doc)
        atomic_write_bytes(self._path, raw_json.encode("utf-8"))
        self._audit.log(
            "license.activated",
            license_id=payload.license_id,
            edition=payload.edition,
            perpetual=payload.perpetual,
            machine_guid_hash=local_machine_fingerprint()[:16],
        )
        return payload

    def deactivate_for_transfer(self) -> dict[str, Any]:
        """Manual offline deactivation producing a signed/hashed transfer receipt and removing local license."""
        if not self._path.exists():
            raise LicenseError("No active license file found to deactivate.")
        doc = SignedLicenseDocument.model_validate_json(self._path.read_text(encoding="utf-8"))
        lic_id = doc.payload.license_id
        cur_guid = read_windows_machine_guid()
        receipt_body = {
            "receipt_version": 1,
            "action": "offline_deactivation",
            "license_id": lic_id,
            "machine_guid": cur_guid,
            "machine_fingerprint": local_machine_fingerprint(),
            "deactivated_at_utc": datetime.now(UTC).isoformat(),
        }
        digest = hashlib.sha256(
            json.dumps(receipt_body, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        receipt = {**receipt_body, "receipt_sha256": digest}

        meta = {"deactivated_license_ids": []}
        if self._activation_meta_path.exists():
            try:
                meta = json.loads(self._activation_meta_path.read_text(encoding="utf-8"))
            except Exception:
                meta = {"deactivated_license_ids": []}
        if lic_id not in meta.setdefault("deactivated_license_ids", []):
            meta["deactivated_license_ids"].append(lic_id)
        atomic_write_bytes(self._activation_meta_path, json.dumps(meta, indent=2).encode("utf-8"))
        self._path.unlink(missing_ok=True)
        self._audit.log("license.deactivated_for_transfer", license_id=lic_id)
        return receipt

    def get_status(self) -> dict[str, Any]:
        """Return current verified license state including strict OD-06 degraded_mode flag."""
        if not self._path.exists():
            return {
                "valid": False,
                "degraded_mode": self._hooks.degraded_mode_on_invalid,
                "activated": False,
                "reason": "not_activated",
                "max_mt5_servers": 0,
                "allow_new_connections": False,
                "machine_guid": read_windows_machine_guid(),
                "entitlements": {},
            }
        try:
            doc = SignedLicenseDocument.model_validate_json(self._path.read_text(encoding="utf-8"))
            payload = self.verify_document(doc)
            return {
                "valid": True,
                "degraded_mode": False,
                "activated": True,
                "perpetual": payload.perpetual,
                "license_id": payload.license_id,
                "customer_name": payload.customer_name,
                "edition": payload.edition,
                "max_activations": payload.max_activations,
                "expires_at_utc": payload.expires_at_utc.isoformat() if payload.expires_at_utc else None,
                "max_mt5_servers": payload.max_mt5_servers,
                "allow_new_connections": True,
                "machine_guid": read_windows_machine_guid(),
                "entitlements": payload.entitlements,
            }
        except Exception as exc:
            return {
                "valid": False,
                "degraded_mode": self._hooks.degraded_mode_on_invalid,
                "activated": True,
                "reason": str(exc),
                "max_mt5_servers": 0,
                "allow_new_connections": False,
                "machine_guid": read_windows_machine_guid(),
                "entitlements": {},
            }

    def can_establish_new_connections(self) -> bool:
        """Per OD-06: invalid/degraded licenses must never establish new MT5 server connections."""
        return bool(self.get_status()["valid"])

    def assert_valid_for_servers(self, server_count: int) -> None:
        """Enforce license limits; degraded mode prohibits any new MT5 server connections."""
        st = self.get_status()
        if not st["valid"]:
            if server_count > 0 or not st.get("degraded_mode"):
                raise LicenseError(
                    f"Read-only degraded mode: cannot establish MT5 server connections ({st.get('reason', 'invalid_license')})."
                )
            return
        limit = int(st["max_mt5_servers"])
        if server_count > limit:
            raise LicenseError(f"Configured enabled servers ({server_count}) exceed licensed limit ({limit}).")
