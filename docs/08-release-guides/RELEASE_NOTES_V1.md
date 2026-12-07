# Release Notes — MT5 Manager Gateway V1.0

**Version:** `1.0.0a1` (V1.0 Read-Only Monitoring & Integration Gateway)  
**Target Platform:** Windows 10/11 x64 & Windows Server 2019+ x64 (Python `3.14.4` embeddable runtime)

## Included in V1.0
- Multi-server isolated worker subprocess architecture with authenticated local IPC (`ManagerAPI` only) and automatic heartbeat/crash recovery.
- Read-only REST API (`/api/v1/`, 39 `GET`-only endpoints across 13 modules) with OpenAPI docs, sorting, pagination (`default=100`, `max=1000`), and unlimited historical query windows.
- WebSocket event gateway (`/ws/v1/events`) + REST polling backed by a 100k-event / 24h recovery WAL and in-memory tick throttling.
- Official Python MCP `stdio` server (21 read-only tools, 3 resources, 2 prompts).
- Local HTTPS Web Administration Panel (`https://127.0.0.1:8443/admin`) with Argon2id + RFC 6238 TOTP, CSRF protection, and masked secrets.
- Windows DPAPI credential vault, atomic SHA-256 config storage with `.bak1`/`.bak2` recovery, and integrity-checked backup/restore.
- Offline Ed25519 perpetual licensing with Windows `MachineGuid` soft binding, max 2 activations, offline transfer receipt, and read-only degraded mode.

## Known Limitations & Excluded Scope
1. **Strict V1.0 Read-Only Boundary:** Trade execution, order/position modification, balance/credit operations, and MT5 user/config writes are excluded and deferred to V2.0 (6+ months).
2. **OD-15 Partial Verification:** Live `OnOrderAdd/Update/Delete`, `OnDealAdd/Update/Delete`, `OnAccountMarginCall*/StopOut*` callback arities and minimal `DealSubscribe` pump flags remain unverified and disabled behind `enable_unverified_experimental_sinks=false`.
3. **Multi-Host Load Benchmark:** Process isolation was verified with two concurrent workers against one test server; dual physical/virtual host benchmarking awaits a second distinct MT5 server.
4. **Customer-Provided MetaQuotes SDK (`OD-09`):** `MT5Manager` (`MT5APIManager64.dll`) is not redistributed inside `MT5ManagerGateway_Portable.zip` pending written MetaQuotes commercial permission; install locally via `install_mt5_sdk.bat`.

