# MT5 Live Host Validation Report (`OD-14` & `OD-15`) — V1.0 (`RC3`)

**Audit Date:** 2026-12-08  
**Environment:** `Windows-2019Server-10.0.17763-SP0`, Python `3.14.4`, `mt5manager 5.0.5735`  
**Live Host Tested:** Owner dedicated test server configured in local git-ignored `.env` (`MT5_TEST_SERVER`). Second host (`MT5_TEST_SERVER_2`) is **NOT CONFIGURED** in `.env`.

---

## 1. Live Validation Results Matrix

| Validation Item | Status | Evidence / Executed Test | Notes & Limitations |
|---|---|---|---|
| `ManagerAPI` connect, disconnect & reconnect (`pump_mode=0`) | **PASS** | `test_live_mt5_host_read_only_checklist_and_reconnect`, `OD15-A1`..`OD15-A4` | Subprocess worker connects, reads `TimeServer()`, reconnects via `AdminService.reconnect_server()`, disconnects cleanly. |
| Account (`MTAccount`) & User (`MTUser`) reads | **PASS** | `test_live_mt5_host_read_only_checklist_and_reconnect`, `OD15_PUMP_MODE_AND_FIELDS.md` | `list_users`, `list_accounts`, `MTUser` (48 fields) & `MTAccount` (24 fields) verified in `pump_mode=0`. |
| Group (`MTConGroup`) & Symbol (`MTConSymbol`) reads | **PASS** | `test_live_worker_subprocess_read_only_smoke`, `test_live_mt5_host_read_only_checklist_and_reconnect` | Non-empty group & symbol lists verified via subprocess IPC against live server. |
| Open positions & orders (`PositionRequest*`, `OrderRequest*`) | **PASS** | `test_live_mt5_host_read_only_checklist_and_reconnect` | Verified read-only execution + `MT_RET_ERR_NOTFOUND` empty-list mapping. |
| Historical deals (`DealRequest*`) + Exposure / Summary | **PASS** | `test_live_mt5_host_read_only_checklist_and_reconnect`, `OD15-E1` | 7-day deal history, `ExposureGetAll`, `SummaryGetAll` verified live. |
| Tick (`TickSubscribe` / `OnTick` / `OnTickStat`) & Book (`BookSubscribe` / `OnBook`) | **PASS** | `OD15_CALLBACK_SIGNATURES.md` | Registered & signature-verified (`OnBook` on DOM-enabled symbols). |
| Order & Deal lifecycle callbacks (`OnOrderAdd/Update/Delete`, `OnDealAdd/Update/Delete`) | **BLOCKED** | `OD15_LIVE_SDK_VALIDATION_REPORT.md` | No live trade execution traffic on test server; isolated & **disabled** behind `enable_unverified_experimental_sinks=false`. |
| Account margin-call / stop-out callbacks (`UserAccountSubscribe`) | **BLOCKED** | `OD15_CALLBACK_SIGNATURES.md` | No margin/stop-out event firing observed; isolated & **disabled** behind `enable_unverified_experimental_sinks=false`. |
| Position change event callbacks & account/group event isolation on live stream | **PARTIAL** | Gateway event isolation & `IsEventAllowed` verified in `tests/`; live sink stream gated | Event isolation works via `AuthorizationService`; live MT5 position callback stream gated off until `OD-15` capture. |
| Worker crash isolation & unique `data_path` | **PASS (1 Live Host + Mock Dual)** | `OD15-F1` (two processes -> 1 host) + `test_multi_worker_crash_restart_isolation_and_ipc_security` | Two workers never share `data_path`; forced crash on Worker A leaves Worker B operational. |
| **Simultaneous Live Connection to Two Distinct Physical/Virtual MT5 Server Hosts** | **NOT TESTED** | `MT5_TEST_SERVER_2` unavailable in `.env` | Explicitly preserved as outstanding external validation item; dual workers on 1 host is NOT claimed as dual-host proof. |

