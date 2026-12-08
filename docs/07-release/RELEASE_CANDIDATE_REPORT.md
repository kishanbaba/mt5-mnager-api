# Release Candidate Report — MT5 Manager Gateway V1.0 RC1

**Release Candidate Artifact:** `dist\MT5ManagerGateway_Portable_RC1.zip` (`40,956,232` bytes)  
**SHA-256 Checksum:** `5a0e915de831c918794e6939e303f768649fd63e7de8d3746c818dccee9de96e` (also recorded in `dist\SHA256SUMS.txt`)  
**Release Classification:** **Engineering Release Candidate 1 (RC1)** — Hardened, audited, and all achievable single-host / Windows Server 2019 tests verified (`29/29 pytest`, `ruff=0`, `pip check=0`). **Pending external VM/dual-host/legal gates before General Availability.**

---

## 1. Release Readiness & Hardening Summary

During Master Task 2 hardening & audit:
- **Compliance Corrected (`OD-06`, `OD-11`, `OD-02`):**
  - Removed the unapproved `degraded_max_servers = 1` allowance: invalid, missing, corrupted, wrong-machine, or revoked licenses set `max_mt5_servers = 0`, `allow_new_connections = False`, and block all new MT5 worker subprocess connections while keeping monitoring & cached WAL recovery operational.
  - Aligned REST `limit` caps (`/prices/bars`, `/prices/ticks/history`) to `default=100, max=1000` (`OD-11`) and verified zero automatic PII masking across REST, MCP, WS, reports, and admin endpoints.
  - Tightened server-side parameter tampering checks across explicit `group`, `logins`, and `symbol` parameters (`central.py`, `websocket_v1.py`, `rest_v1.py`).
- **Critical & High Security Fixes Applied:**
  - Right-to-left `X-Forwarded-For` parsing in `resolve_client_ip` (`auth.py`).
  - Fail-closed `"0.0.0.0"` peer IP fallback when `request.client` is `None`.
  - WebSocket subscription scope validation (`groups`/`logins`/`symbols`), WAL `after_seq` replay filter parity, `max_ws_connections` (`4429`) enforcement, and malformed frame error handling.
  - One-time worker `ipc_token` consumption after handshake + `INVALID_IPC_FRAME` handling.
  - Strict `BackupManager` Zip Slip path traversal whitelist & resolved-path enforcement + `AdminService.restore_backup` filename validation.
  - Admin security headers (`X-Content-Type-Options`, `X-Frame-Options`, `CSP`, `Cache-Control: no-store`), `Path=/admin` + `Max-Age` cookie hardening, per-IP login limiter, session cap (`64`), `400 VALIDATION_ERROR` on malformed `Content-Length`, and explicit TLS 1.2+ cipher config.

---

## 2. Platform Compatibility Matrix

| Platform | Verification Status | Notes |
|---|---|---|
| **Windows Server 2019 x64** (`10.0.17763-SP0`) | **PASS (Verified)** | Full `pytest` (29 tests), live `ManagerAPI` worker smoke test, and isolated RC1 ZIP extraction passed |
| **Windows 10 x64** | **NOT TESTED** | Unavailable in current environment; external clean VM test required |
| **Windows 11 x64** | **NOT TESTED** | Unavailable in current environment; external clean VM test required |
| **Windows Server 2022 x64** | **NOT TESTED** | Unavailable in current environment; external clean VM test required |
| **Windows Server 2025 x64** | **NOT TESTED** | Unavailable in current environment; external clean VM test required |

### Microsoft Visual C++ Runtime Requirements
- Embedded Python `3.14.4` (`application\python\`) bundles `vcruntime140.dll` and `vcruntime140_1.dll`; `numpy.libs` bundles `msvcp140-*.dll`.
- Customer deployments on bare Windows 10 / 11 / Server hosts should install **Microsoft Visual C++ Redistributable 2015–2022 (x64)** as standard prerequisite for native `MT5APIManager64.dll` and C-extension CRT compatibility.

---

## 3. Multi-Server Validation Status (`OD-14`)

- **Verified:** Two independent subprocess workers (`srv_a`, `srv_b`) with distinct `data_path`s (`data/servers/srv_a/mt5_api`, `data/servers/srv_b/mt5_api`), independent IPC authentication, forced crash + automatic restart of `srv_a` while `srv_b` stayed healthy, plus live two-process isolation test `OD15-F1`.
- **Outstanding External Item:** Simultaneous connection against **2 distinct external physical/virtual MT5 servers** (`MT5_TEST_SERVER_2` not configured) remains **NOT TESTED**.

---

## 4. Mandatory External / Owner Pre-GA Gates

1. Replace `_DEFAULT_PLACEHOLDER_PUBKEY` in `application/mt5_gateway/app_runtime.py` with your production Ed25519 public key and rebuild before customer distribution.
2. Confirm MetaQuotes written commercial redistribution permission for `MT5APIManager64.dll` (`OD-09`), or continue shipping with `MT5APIManager64.dll` excluded and the verified customer-supplied `install_mt5_sdk.bat` workflow.
3. Validate `dist\MT5ManagerGateway_Portable_RC1.zip` on clean Windows 10 x64, Windows 11 x64, Windows Server 2022 x64, and Windows Server 2025 x64 VMs.
4. Connect a second distinct MT5 Manager server (`MT5_TEST_SERVER_2`) and capture live trade/margin events if enabling `OrderAdd/Update/Delete` or `DealSubscribe` callbacks (`OD-15`).

