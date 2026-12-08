# Release Notes — MT5 Manager Gateway V1.0 (`RC2`)

**Version:** `1.0.0rc2` (V1.0 Read-Only Monitoring & Integration Gateway)  
**Target Platform:** Windows x64 (`Python 3.14.4` embeddable runtime, `MT5Manager 5.0.5735`)

## Included in V1.0 RC2
- **Production Offline License Infrastructure:** Replaced placeholder key with production Ed25519 public verification key (`e9f8ed17738750fd`), perpetual licensing, 2-activation soft `MachineGuid` binding, revocation checks, manual offline transfer receipt support, and strict `OD-06` read-only degraded mode (`0` new MT5 connections permitted).
- **Customer First-Run Experience:** Added `setup_gateway.bat` (`mt5-gateway setup`), `verify-license`, `verify-connectivity`, `verify_compatibility.bat`, clear error diagnostics, and Windows NTFS DACL hardening (`icacls`) for `secure\`, `certificates\`, `config\`, and `admin_key.pem`.
- **Multi-Server Worker Architecture:** Isolated subprocess per MT5 server (`ManagerAPI`-only), unique `data_path`, one-time-token loopback IPC (`64 MB`), heartbeats, crash recovery.
- **Interfaces (Strictly Read-Only):** `39` `GET`-only `/api/v1/` endpoints (`limit=100` default / `1000` max, unlimited historical windows, `OD-11` unmasked default PII), `/ws/v1/events` WebSocket streaming + WAL polling (`100k` / `24h`), official MCP `stdio` server (`21` read-only tools), and `https://127.0.0.1:8443/admin` (11 Admin sections, Argon2id + TOTP, CSRF, CSP).

## Known Limitations & External Prerequisites
1. **Strict V1.0 Read-Only Scope:** Zero trade execution, order/position modification, balance/credit adjustment, or MT5 user/group write operations exist (deferred to V2.0).
2. **`OD-09` Customer-Provided MetaQuotes SDK:** `MT5APIManager64.dll` is intentionally omitted from portable ZIPs pending written MetaQuotes commercial permission; install customer-licensed SDK via `install_mt5_sdk.bat`.
3. **`OD-15` Unverified Live Event Callbacks Gated Off:** `OrderSubscribe`, `DealSubscribe`, `PositionSubscribe`, and `UserAccountSubscribe` margin/stop-out event channels remain isolated behind `enable_unverified_experimental_sinks=false` until live trade/margin traffic capture confirms signatures.
4. **Platform Coverage:** Validated on Windows Server 2019 x64; Windows 10 x64, Windows 11 x64, Windows Server 2022, and Windows Server 2025 clean VM runs remain **NOT TESTED** until executed with `verify_compatibility.bat`.
5. **Dual Distinct MT5 Server Hosts (`OD-14`):** Multi-worker crash/restart isolation verified locally; simultaneous benchmarking across two distinct physical MT5 server hosts remains external.
