# Final Release Readiness Report — MT5 Manager Gateway V1.0 (`RC2`)

**Date:** 2026-12-08  
**Release Candidate Artifact:** `dist\MT5ManagerGateway_Portable_RC2.zip` (`40,970,797` bytes)  
**RC2 SHA-256 Checksum:** `184844c855ebdf7367ad3de8e0e211221b4680df726d2fdc8748505c1919c9f9`  
**Preserved Rollback Artifact:** `dist\MT5ManagerGateway_Portable_RC1.zip` (`5a0e915de831c918794e6939e303f768649fd63e7de8d3746c818dccee9de96e`, untouched)

---

## 1. Explicit Release Gate Separation (No Premature GA Declaration)

| Gate Dimension | Status | Verified Facts & Evidence | Remaining External Blocker for GA |
|---|---|---|---|
| **1. Technically Complete** | **YES (Complete for V1.0 Read-Only Scope)** | Production Ed25519 keypair generated externally (`e9f8ed17738750fd`), public key embedded (`app_runtime.py`), offline `scripts\license_issuer.py`, `setup` / `verify-license` / `verify-connectivity` CLI, Windows NTFS DACL hardening (`icacls`), 39 `GET`-only REST endpoints, WS gateway, 21 `stdio` MCP tools, 11-section HTTPS Admin UI, DPAPI vault, `.bak1`/`.bak2` atomic storage, 100k/24h WAL. | Non-blocking `OD-15`: unverified order/deal/margin callbacks remain safely disabled (`enable_unverified_experimental_sinks=false`). |
| **2. Tested** | **YES (Single-Host Automated Suite + Clean Portable RC2 Verified)** | `32/32` `pytest` checks, `ruff=0`, `pip check=0`, `compileall=0`, AST banned symbol scan (`[]`), live `.env` `ManagerAPI` worker test, isolated RC2 extraction (`diagnose_gateway.bat`, `verify_compatibility.bat`, `install_mt5_sdk.bat`, `setup`, NTFS ACLs, embedded production pubkey verification). | External Windows 10 x64, Windows 11 x64, Server 2022, Server 2025 clean VMs (**NOT TESTED**); 2nd distinct live MT5 host (`MT5_TEST_SERVER_2`, **NOT TESTED**). |
| **3. Legally Cleared** | **PENDING (`OD-09` Technical Workaround Active)** | RC2 bundles zero MetaQuotes proprietary DLLs (`MT5APIManager64.dll` omitted; `HAS_MT5_BINARY=False`) and uses customer-supplied `install_mt5_sdk.bat`. `THIRD_PARTY_NOTICES.md` and `sbom_inventory.json` generated for 70 runtime/transitive components. | Confirm MetaQuotes written commercial redistribution permission if desiring bundled DLL delivery, or approve shipping with customer-supplied SDK policy permanently. |
| **4. Commercially Ready** | **CONTROLLED PILOT / PRE-GA** | Release package, rollback RC1, `SHA256SUMS.txt`, owner `LICENSE_GENERATION_GUIDE.md`, `CUSTOMER_DEPLOYMENT_GUIDE.md`, operational/upgrade guides, and compatibility verification scripts are complete. **Zero customer licenses issued.** | Must NOT declare General Availability (GA) until: (a) owner approves legal `OD-09` model, (b) external target Windows OS VMs pass `verify_compatibility.bat`, and (c) owner authorizes issuing customer licenses. |

---

## 2. Production Security Sign-Off Summary (12-Area Final Review)

- **Secrets:** DPAPI (`CryptProtectData`), stdin worker pipe only, log redaction, zero plaintext secrets in configs/backups.
- **Licensing:** Production Ed25519 public verification key (`_PRODUCTION_ED25519_PUBKEY_B64`); private key isolated outside repo & ZIP; invalid/corrupted/revoked licenses enforce `max_mt5_servers=0`.
- **API Keys:** `mt5gw_live_<id>_<secret>`, Argon2id (`64 MiB`), dual-key rotation grace, instant revocation.
- **Admin Auth:** Localhost-only default, Argon2id `>=12` chars, RFC 6238 TOTP MFA, 5-attempt lockout, per-IP rate limit, CSRF tokens, `Path=/admin; HttpOnly; SameSite=Strict; Secure` session cookies.
- **TLS:** Localhost self-signed SAN RSA-2048 cert auto-generated with restricted NTFS key ACL; explicit `ssl.PROTOCOL_TLS_SERVER` + AEAD/ECDHE ciphers.
- **IP Allowlists & Proxies:** CIDR allowlists enforced before API rate limits; right-to-left `X-Forwarded-For` walking over configured `trusted_proxies`.
- **Authorization:** Centralized deny-first `server -> group -> login -> symbol -> capability` enforcement; parameter tampering rejected (`403`); zero automatic PII masking (`OD-11`).
- **WebSocket & MCP Isolation:** Query-string tokens closed `4401`; `max_ws_connections` enforced (`4429`); WAL replay respects client scope; MCP uses local `stdio` only (`21` read-only tools).
- **Worker IPC & File Permissions:** One-time `ipc_auth_token` consumed on worker `hello`; restrictive Windows NTFS DACLs applied to `secure\`, `certificates\`, `config\`, and `admin_key.pem`.
- **Audit Logging:** Size-rotating JSONL logs in `logs\security\` scrubbing credentials/tokens automatically.

