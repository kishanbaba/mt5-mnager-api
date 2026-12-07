# OD-15 Live SDK Validation Report — MT5 Manager Gateway

**Milestone:** OD-15 Live SDK Validation (Read-Only Technical Investigation)  
**Overall OD-15 Status:** **PARTIALLY VERIFIED / NOT CLOSED** (Tasks A, D, E, F passed; Tasks B & C verified for registration, `OnConnect`/`OnDisconnect`/`OnTick`/`OnTickStat`/`OnBook`/`*Sync`, while live event firing for `OrderAdd/Update/Delete`, `DealAdd/Update/Delete`, and `UserAccountSubscribe` margin/stop-out callbacks remains **BLOCKED** pending live trade/margin traffic on the test server).  
**Environment:** Windows Server 2019 x64 (`Windows-2019Server-10.0.17763-SP0`, `64bit AMD64`), Python `3.14.4`, `mt5manager 5.0.5735`, `numpy 2.4.4`.  
**Security Compliance:** All tests used the owner's dedicated test account via local git-ignored `.env`. Zero write/trade/balance operations were executed. All credentials, hosts, logins, and PII are excluded from this report.

---

## Summary Matrix

| Task | Scope | Outcome | Companion Document |
|---|---|---|---|
| **A** | `ManagerAPI` Connection, Auth, `LastError()`, Disconnect & Reconnect | **PASS** | This report (`OD15-A1`..`OD15-A4`) |
| **B** | Callback Signatures (`OrderSubscribe`, `DealSubscribe`, `UserAccountSubscribe`, `BookSubscribe`, `TickSubscribe`, `Subscribe`) | **PARTIAL / BLOCKED** (`OnBook`, `OnTick`, `OnTickStat`, `OnConnect`, `OnDisconnect`, `*Sync` verified; `OnOrderAdd/Update/Delete`, `OnDeal*`, `OnAccount*` blocked by zero live trade/margin events) | [OD15_CALLBACK_SIGNATURES.md](OD15_CALLBACK_SIGNATURES.md) |
| **C** | `DealSubscribe` Pump Flags | **PARTIAL / BLOCKED** (no `PUMP_MODE_DEALS` flag exists; registration + connect verified across 5 pump modes; live `OnDealAdd` firing not observed) | [OD15_PUMP_MODE_AND_FIELDS.md](OD15_PUMP_MODE_AND_FIELDS.md) |
| **D** | `MTAccount` & `MTUser` Fields in Pump Mode `0` + Direct `*Request` Reliability | **PASS** | [OD15_PUMP_MODE_AND_FIELDS.md](OD15_PUMP_MODE_AND_FIELDS.md) |
| **E** | `AdminAPI` Necessity for V1.0 Read-Only Scope | **PASS** (`AdminAPI` NOT required for V1.0) | This report (`OD15-E1`..`OD15-E2`) |
| **F** | Multi-Server Worker Process Isolation | **PASS** (2 isolated subprocesses tested against test server; 2nd distinct server host not configured) | [OD15_MULTISERVER_VALIDATION.md](OD15_MULTISERVER_VALIDATION.md) |

---

## Task A — `ManagerAPI` Connection & `LastError()` Tests

### `OD15-A1` — Clean Connection (`pump_mode=0`)
- **Date / Time (UTC):** `2026-12-07T20:09:11Z`
- **SDK / Python / Env:** `mt5manager 5.0.5735` / Python `3.14.4` / Windows Server 2019 x64
- **Test Procedure:** Create `ManagerAPI(temp_dir)` with unique temporary `data_path`; call `Connect(<TEST_SERVER>, <TEST_LOGIN>, <REDACTED>, 0, 30000)`. Inspect `LastError()`, `ManagerCurrent()`, `TimeServer()`, `NetworkBytesRead()`, `NetworkBytesSent()`, and `data_path` subdirectories.
- **Expected Result:** `Connect()` returns `True`, `LastError()` is `MT_RET_OK (0)`, `ManagerCurrent()` returns `MTConManager`, isolated `data_path` initialized.
- **Actual Result:** `Connect()` returned `True`; `LastError()` = `(0, <EnMTAPIRetcode.MT_RET_OK: 0>, '')`; `ManagerCurrent()` returned `MTConManager`; `TimeServer()` = `1796681352`; `bytes_read=3531`, `bytes_sent=162`; `data_path` created `['bases', 'logs']`.
- **Status:** **PASS**
- **Unresolved Questions:** None.

### `OD15-A2` — `LastError()` Immediately After Not-Found Read Failures
- **Date / Time (UTC):** `2026-12-07T20:09:11Z`
- **SDK / Python / Env:** `mt5manager 5.0.5735` / Python `3.14.4` / Windows Server 2019 x64
- **Test Procedure:** While connected, call `UserRequest(9999999999)` and `SymbolRequest("NONEXISTENT_SYM_OD15_XYZ")`; call `MT5Manager.LastError()` immediately after each call.
- **Expected Result:** Both calls return `False` without raising exceptions; `LastError()` reports `MT_RET_ERR_NOTFOUND`.
- **Actual Result:** Both returned `False`; `LastError()` = `(-1, <EnMTAPIRetcode.MT_RET_ERR_NOTFOUND: 13>, 'Not found')` after each call.
- **Status:** **PASS**
- **Unresolved Questions:** None.

### `OD15-A3` — Clean `Disconnect()` and Reconnect on Same Instance
- **Date / Time (UTC):** `2026-12-07T20:09:11Z`
- **SDK / Python / Env:** `mt5manager 5.0.5735` / Python `3.14.4` / Windows Server 2019 x64
- **Test Procedure:** After `OD15-A2`, call `Disconnect()`, inspect `LastError()`, call `Connect(..., 0, 30000)`, inspect `LastError()`, then call `Disconnect()`.
- **Expected Result:** `Disconnect()` and `Connect()` return `True`.
- **Actual Result:** `Disconnect()` returned `True`, `Connect()` returned `True`, second `Disconnect()` returned `True`. **Critical SDK Finding:** `MT5Manager.LastError()` remained `(-1, 13, 'Not found')` after both successful `Disconnect()` and successful `Connect()`!
- **Status:** **PASS** (with critical error-handling rule discovered)
- **Evidence / Rule:** Successful SDK calls do **not** clear `MT5Manager.LastError()`. Gateway code must check `result is False` first and only read `LastError()` on failure.
- **Unresolved Questions:** None.

### `OD15-A4` — `LastError()` on Unreachable Closed Loopback Port
- **Date / Time (UTC):** `2026-12-07T20:09:11Z`
- **SDK / Python / Env:** `mt5manager 5.0.5735` / Python `3.14.4` / Windows Server 2019 x64
- **Test Procedure:** Instantiate a fresh `ManagerAPI(temp_dir)` and call `Connect("127.0.0.1:1", 1, "dummy", 0, 2000)` (avoids wrong-password attempts against real test server).
- **Expected Result:** `Connect()` returns `False` and `LastError()` reports network failure.
- **Actual Result:** `Connect()` returned `False`; `LastError()` = `(-1, <EnMTAPIRetcode.MT_RET_ERR_NETWORK: 7>, 'Network error')`.
- **Status:** **PASS**
- **Unresolved Questions:** None.

---

## Task E — `AdminAPI` Necessity Check for V1.0 Read-Only Features

### `OD15-E1` — Complete V1.0 Read-Only Feature Verification via `ManagerAPI`
- **Date / Time (UTC):** `2026-12-07T20:09:40Z` – `2026-12-07T20:13:00Z`
- **SDK / Python / Env:** `mt5manager 5.0.5735` / Python `3.14.4` / Windows Server 2019 x64
- **Test Procedure:** Execute all V1.0 read operations via `ManagerAPI` (`GroupRequestArray`, `GroupRequest`, `UserRequest*`, `UserAccountRequest*`, `PositionRequest*`, `OrderRequest*`, `HistoryRequest*`, `DealRequest*`, `SymbolRequest*`, `ChartRequest`, `TickHistoryRequest`, `SummaryGetAll`, `ExposureGetAll`, plus pumped `TickLast`, `TickStat`, `OnlineGetArray`, `BookGet`/`BookSubscribe`).
- **Expected Result:** All approved V1.0 operations work through `ManagerAPI` without requiring `AdminAPI`.
- **Actual Result:** All tested V1.0 operations succeeded via `ManagerAPI`:
  - `GroupRequestArray("*")` -> `list` (3), `SymbolRequestArray("*", "")` -> `list` (233)
  - `UserRequestByGroup("*")` -> `list` (94), `UserRequest` -> `MTUser`, `UserAccountRequest` -> `MTAccount`
  - `PositionRequestByGroup` -> `list` (11), `PositionRequestByGroupNumPy` -> `ndarray` (11), `PositionRequest(active_login)` -> `list` (1)
  - `OrderRequestByGroup` -> `list` (44), `OrderRequestOpen(active_login)` -> `list` (6)
  - `HistoryRequestByGroup` -> `list` (2503), `HistoryRequestPage` -> `list` (6)
  - `DealRequestByGroup` -> `list` (2351), `DealRequestByGroupNumPy` -> `ndarray` (2351), `DealRequestPage` -> `list` (6)
  - `ChartRequest("EURUSD", ts-7d, ts)` -> `list` (7176), `TickHistoryRequest("EURUSD", ts-7d, ts)` -> `list` (656963)
  - Pumped (`PUMP_MODE_SYMBOLS | PUMP_MODE_ACTIVITY | PUMP_MODE_POSITIONS | PUMP_MODE_USERS`): `TickLast` -> `MTTickShort`, `TickStat` -> `MTTickStat`, `OnlineGetArray` -> `list` (18), `BookGet("XAUUSD")` -> `MTBook`
  - Note: `DailyRequest*` returned `(-1, 13, 'Not found')` on this test server for the checked 30d/90d ranges (server-side daily data availability dependent, not an `AdminAPI` gap—`AdminAPI` doesn't even expose `DailyRequest*`!).
- **Status:** **PASS**
- **Conclusion:** **`AdminAPI` is NOT required for any approved V1.0 read-only feature.** Furthermore, `AdminAPI` lacks `UserAccountRequest*`, `PositionRequest*`, `TickSubscribe`, and `BookSubscribe`.

### `OD15-E2` — `AdminAPI.Connect` Against Test Manager Endpoint
- **Date / Time (UTC):** `2026-12-07T20:10:05Z`
- **SDK / Python / Env:** `mt5manager 5.0.5735` / Python `3.14.4` / Windows Server 2019 x64
- **Test Procedure:** Attempt `MT5Manager.AdminAPI(temp_dir).Connect(<TEST_SERVER>, <TEST_LOGIN>, <REDACTED>, 0, 30000)`.
- **Expected Result:** Either connects if server permits AdminAPI on same port/login or fails cleanly with `LastError()`.
- **Actual Result:** Returned `False`; `LastError()` = `(-1, <EnMTAPIRetcode.MT_RET_ERR_NETWORK: 7>, 'Network error')`.
- **Status:** **PASS** (Confirms V1.0 should standardize exclusively on `ManagerAPI`.)

---

## Additional SDK Limitations & Behavioral Rules Discovered

1. **`LastError()` is sticky across successful calls:** Successful `Connect()` / `Disconnect()` do not reset `LastError()` to `MT_RET_OK`. Always gate error inspection on `result is False`.
2. **`MT_RET_ERR_NOTFOUND (13)` represents empty collections on single-login requests:** `PositionRequest(login)` and `OrderRequestOpen(login)` return `False` with `MT_RET_ERR_NOTFOUND (13)` when a valid login has 0 open positions or orders, whereas `PositionRequestByGroup` / `OrderRequestByGroup` return lists cleanly. Gateway service logic should verify login existence via `UserRequest(login)` and map `MT_RET_ERR_NOTFOUND` on list queries for an existing user to `[]`.
3. **`UserLogins(group)` requires `PUMP_MODE_USERS`:** In `pump_mode=0`, `UserLogins` returns `False` (`MT_RET_ERR_NOTFOUND`). Use `UserRequestByGroupNumPy(group, "Login")` in `pump_mode=0`.
4. **`BookSubscribe(symbol, sink)` requires loaded symbol cache & DOM-enabled symbol:** Fails with `MT_RET_ERR_NOTFOUND (13)` if called before `Connect(..., PUMP_MODE_SYMBOLS)` or on symbols without Depth of Market enabled (`EURUSD` failed; 158 of 233 symbols including `XAUUSD`, `XAGUSD`, `GBPUSD` succeeded after connect).
5. **Weekend/empty-window history returns `MT_RET_ERR_NOTFOUND`:** `ChartRequest` and `TickHistoryRequest` over a 24h Sunday window returned `Not found`, while a 7-day window succeeded (`7,176` bars and `656,963` ticks).
6. **`ManagerCurrent().RightGet(right)` inspection note:** When testing `RightGet(rval)` across `EnManagerRights`, every member (including `RIGHT_FIRST` and `RIGHT_LAST`) returned `True`—confirm exact return flag semantics (`EnManagerRightFlags`) before enforcing fine-grained manager-right checks in gateway diagnostics.

