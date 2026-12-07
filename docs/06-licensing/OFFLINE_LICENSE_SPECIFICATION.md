# Offline License Specification — MT5 Manager Gateway

**Status:** Technical Architecture Specified; **Commercial Policies Unresolved** (`OPEN_DECISIONS.md` OD-04 to OD-07)

---

## 1. Core Requirement
- Licensing MUST operate **100% offline** via locally verified cryptographic license files/keys.
- No outbound HTTP calls to an online license server and no recurring online check-ins are permitted.

---

## 2. Cryptographic Architecture (Approved Technical Direction)

```text
[Vendor Offline Signing Environment (Air-Gapped / Secure HSM)]
   │  Signs canonical JSON license payload using Vendor Ed25519 Private Key
   ▼
[Signed License Artifact: license.lic / Base64 Token]
   │  Delivered to Customer out-of-band
   ▼
[MT5ManagerGateway_Portable (Customer Machine)]
   │  Contains embedded Ed25519 Public Verification Key ONLY
   │  Verifies signature locally via `cryptography` (Ed25519PublicKey.verify)
   ▼
[LicenseEntitlementGuard]
   │  Enforces max_servers, expiry, and enabled capabilities
```

### 2.1 Why Ed25519 (Asymmetric Signature)
- **Zero Secret Distribution:** Only the public verification key ships inside the application; extracting the binary cannot forge new licenses.
- **Canonical Serialization:** Payload is serialized deterministically (RFC 8785 canonical JSON or sorted-key UTF-8 JSON without whitespace) prior to signing and verification.
- **File Integrity:** Stored in `config/license.lic` with atomic writes and automatic backup on activation.

### 2.2 Proposed Technical License Payload Schema
```json
{
  "license_version": 1,
  "license_id": "lic_01J...",
  "customer_name": "Example Broker Ltd",
  "issued_at_utc": "2026-12-08T00:00:00Z",
  "edition": "<UNRESOLVED: OD-07>",
  "expires_at_utc": "<UNRESOLVED: OD-06>",
  "max_mt5_servers": "<UNRESOLVED: OD-07>",
  "entitlements": {
    "rest_api": true,
    "websocket": true,
    "mcp_server": true,
    "max_api_clients": "<UNRESOLVED: OD-07>"
  },
  "binding": {
    "mode": "<UNRESOLVED: OD-04>",
    "machine_fingerprint": "<optional>"
  },
  "signature_alg": "Ed25519",
  "signature_b64": "<base64-ed25519-signature>"
}
```

---

## 3. Known Limitations of Offline Licensing
- **Immediate Remote Revocation:** Without an online server, revoked keys cannot be pushed remotely in real time (mitigated via version/revocation lists bundled in software upgrades if desired).
- **Clock Tampering:** Local wall-clock rollback can bypass naive date checks; optional monotonic high-water timestamp tracking in local protected storage (`last_verified_utc`) can detect backward clock jumps if enabled by policy.

---

## 4. Unresolved Commercial Policies (Do Not Invent — Owner Approval Required)

The following business rules are intentionally left **Unresolved** (`planning/OPEN_DECISIONS.md`):
1. **OD-04 — Machine Binding:** Unbound vs. soft Windows `MachineGuid` binding vs. hardware fingerprint binding.
2. **OD-05 — Activation Count & Transfer Policy:** Number of allowed machines per license and offline rehosting/transfer workflow.
3. **OD-06 — Expiry & Grace Behavior:** Perpetual vs. subscription duration; hard stop vs. grace period vs. read-only degraded behavior upon expiry.
4. **OD-07 — Editions, Server Limits & Feature Entitlements:** Exact edition names, `max_mt5_servers` limits per tier, and feature gating across REST/WS/MCP.

