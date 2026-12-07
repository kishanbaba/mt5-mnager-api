# MT5 Manager Gateway — Project Status

**Current Stage:** V1.0 Read-Only Implementation, Testing & Portable Packaging Complete  
**Coding Authorization:** Authorized by Owner (Master Execution Order)  
**Scope Boundary:** Strictly **Read-Only V1.0** (No trading or financial write operations; V2.0 deferred 6+ months)

## Approved Product & Engineering Decisions
- **Runtime & Platform:** Python `3.14.4` Windows x64 embeddable runtime (Win 10 min, Win 11 target, Win Server 2019 validated).
- **MT5 SDK:** Official MetaQuotes `MT5Manager 5.0.5735` (`ManagerAPI` only for V1.0; `AdminAPI` not required).
- **Multi-Server Architecture:** Dedicated isolated worker subprocess per MT5 server, unique `data_path`, authenticated local IPC (`64 MB` buffer), heartbeats, and crash recovery.
- **Interfaces:**
  - REST API (`/api/v1/`, 39 `GET`-only endpoints, `limit=100` default / `1000` max, unlimited historical date range, sorting, no automatic PII masking).
  - WebSocket (`/ws/v1/events`) + REST polling (`100,000` events/server, `24h` WAL retention, in-memory tick throttling).
  - MCP Server (`stdio` transport only, 21 read-only tools, 3 resources, 2 prompts).
  - Local Admin Panel (`https://127.0.0.1:8443/admin`, Argon2id + RFC 6238 TOTP, localhost-only by default).
- **Auth & Isolation:** `mt5gw_live_<id>_<secret>` tokens, dual-key rotation grace window, deny-first per-server/group/login/symbol/capability scopes.
- **Storage & Licensing:** Local file storage only (DPAPI vault, atomic JSON, `.bak1`/`.bak2`, zero external DBs); perpetual offline Ed25519 license with `MachineGuid` soft binding, max 2 activations, offline transfer receipt, and read-only degraded mode.
- **Portable Distribution:** `dist/MT5ManagerGateway_Portable.zip` (`install_mt5_sdk.bat` customer-provided SDK workflow active pending `OD-09` written permission).

## OD-15 Status (Partially Verified — Tracked Non-Blocking Risk)
- **Verified:** `ManagerAPI` connect/disconnect/reconnect, sticky `LastError()`, `MTUser` (48 fields) & `MTAccount` (24 fields) in `pump_mode=0`, `ManagerAPI` V1.0 sufficiency, two-process worker isolation, `OnConnect()`, `OnDisconnect()`, `OnTick(str, MTTickShort)`, `OnTickStat(MTTickStat)`, `OnBook(MTBook)`, and `*Sync()`.
- **Still Open (Disabled/Gated Off):** Live `OnOrderAdd/Update/Delete`, `OnDealAdd/Update/Delete`, `OnAccountMarginCall*/StopOut*` callbacks and minimal `DealSubscribe` pump flag remain isolated behind `enable_unverified_experimental_sinks=false`.

## Trackers & Release Evidence
- Progress Tracker: `IMPLEMENTATION_PROGRESS.md`
- Test Evidence: `TEST_RESULTS.md`
- Release Acceptance: `RELEASE_CHECKLIST.md`
- Open Decisions: `planning/OPEN_DECISIONS.md`
