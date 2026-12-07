# MT5 Manager Gateway — Feature Matrix

**Classification Tags:**
- **V1.0 approved** — Confirmed in scope for V1.0 read-only monitoring & integration gateway.
- **V2.0 future** — Strictly excluded from V1.0; deferred to future trading milestone (6+ months).
- **Unresolved** — Policy, transport, or design parameter awaiting explicit project-owner decision (see `planning/OPEN_DECISIONS.md`).
- **SDK verification required** — Underlying `MT5Manager` behavior, live payload, or pump requirement must be validated against a real MT5 Trade/Manager server.

| ID | Domain | Feature / Capability | Classification | SDK Basis (`ManagerAPI`) | Notes |
|---|---|---|---|---|---|
| F-01 | Multi-Server | Configure multiple independent MT5 Manager servers | V1.0 approved | `ManagerAPI(data_path)`, `Connect` | Unique `data_path` per server; worker-process isolation recommended |
| F-02 | Multi-Server | Connect / disconnect / health check per server | V1.0 approved | `Connect`, `Disconnect`, `Subscribe` (`OnConnect`/`OnDisconnect`), `NetworkBytes*` | Per-server state & safe exponential-backoff reconnect |
| F-03 | Multi-Server | Isolate server failures & errors per server | V1.0 approved | `LastError()`, worker isolation | Failure on Server A must not impact Server B |
| F-04 | Accounts & Users | Get user profile by login | V1.0 approved | `UserRequest` / `UserGet` | Filtered by client's authorized servers/groups/logins |
| F-05 | Accounts & Users | List users / logins by authorized group | V1.0 approved | `UserRequestByGroup*`, `UserLogins`, `UserGetByGroup*` | NumPy/CSV bulk extraction supported by SDK |
| F-06 | Accounts & Users | Get account balance, equity, credit, margin, floating P&L | V1.0 approved | `UserAccountRequest*`, `UserAccountGet*`, `UserRequest` | Live field differences between `MTAccount` and `MTUser` -> **SDK verification required** |
| F-07 | Groups | List & inspect MT5 groups | V1.0 approved | `GroupRequest`, `GroupRequestArray`, `GroupGet`, `GroupNext`, `GroupTotal` | Filtered to groups authorized for API client |
| F-08 | Trading Read | Get current open positions (by login, group, ticket, symbol) | V1.0 approved | `PositionRequest*`, `PositionGet*` | Read-only monitoring |
| F-09 | Trading Read | Get open orders & order details | V1.0 approved | `OrderRequest*`, `OrderGet*` | Read-only monitoring |
| F-10 | Trading Read | Get historical orders (`MTOrder` history) | V1.0 approved | `HistoryRequest*`, `HistoryRequestPage*` | Pagination & date-range limits -> **SDK verification required** |
| F-11 | Trading Read | Get historical deals (`MTDeal`) | V1.0 approved | `DealRequest*`, `DealRequestPage*` | Authoritative source for historical reporting |
| F-12 | Trading Read | Daily account snapshots (`MTDaily`) | V1.0 approved (SDK verification required) | `DailyRequest*`, `DailyRequestLight*` | Useful for EOD balance/equity reporting |
| F-13 | Market Data | List & inspect symbols (`MTConSymbol`) | V1.0 approved | `SymbolRequest*`, `SymbolGet*`, `SymbolGroup*` | Includes symbol specs, digits, contract size, sessions |
| F-14 | Market Data | Current ticks / market prices (`MTTickShort`, `MTTickStat`) | V1.0 approved (SDK verification required) | `TickLast*`, `TickStat`, `SelectedAdd*` | Requires `PUMP_MODE_SYMBOLS` + symbol selection; verify `TickLast` behavior |
| F-15 | Market Data | Historical ticks & OHLC bars (`MTTick`, `MTChartBar`) | SDK verification required | `TickHistoryRequest*`, `ChartRequest` | Signature verified in `_core.pyi`; scope & rate limits need owner/SDK check |
| F-16 | Market Data | Order book / Depth of Market (`MTBook`) | SDK verification required | `BookGet`, `BookSubscribe*` | `OnBook` callback verified; live broker availability varies |
| F-17 | Risk & Summary | Dealing summary & currency exposure (`MTSummary`, `MTExposure`) | SDK verification required | `SummaryGet*`, `ExposureGet*`, `SummarySubscribe`, `ExposureSubscribe` | Requires manager permissions; verify live server availability |
| F-18 | Online Status | Active connected trading terminals (`MTOnline`) | SDK verification required | `OnlineGet*`, `OnlineNext`, `OnlineTotal` | Useful for Risk Desk monitoring |
| F-19 | Reporting | Balance, equity, credit, margin, free margin, margin level report | V1.0 approved | `UserAccountRequest*`, `UserRequest*` | Distinct, non-conflated financial fields |
| F-20 | Reporting | Floating P&L & open position report | V1.0 approved | `PositionRequest*`, `UserAccountRequest*` | Computed/reported from authoritative MT5 snapshots |
| F-21 | Reporting | Realized P&L & trading volume report | V1.0 approved | `DealRequest*`, `DealRequestPage*` | Backed by authoritative MT5 historical deals, never event stream alone |
| F-22 | Reporting | Account & group summary rollups | V1.0 approved | `UserRequestByGroupNumPy`, `PositionRequestByGroupNumPy`, `DealRequestByGroupNumPy` | NumPy acceleration reduces overhead for group rollups |
| F-23 | Real-Time Events | Position open / update / close / partial close events | V1.0 approved (SDK verification required) | `PositionSubscribe` (`OnPositionAdd/Update/Delete`) + `DealSubscribe` | Distinguish deal execution vs position update vs balance adjustment |
| F-24 | Real-Time Events | Order add / update / delete events | V1.0 approved (SDK verification required) | `OrderSubscribe` (`OnOrderAdd/Update/Delete`) | Requires `PUMP_MODE_ORDERS` |
| F-25 | Real-Time Events | Deal execution & balance adjustment events | V1.0 approved (SDK verification required) | `DealSubscribe` (`OnDealAdd/Update/Delete`) | Verify pump flag on live server |
| F-26 | Real-Time Events | Live price & tick stat events | V1.0 approved | `TickSubscribe` (`OnTick`, `OnTickStat`) + `SelectedAdd` | Bounded queue & coalescing/backpressure required |
| F-27 | Real-Time Events | User / group / symbol / margin-call / stop-out / connection events | V1.0 approved (SDK verification required) | `UserSubscribe`, `UserAccountSubscribe`, `GroupSubscribe`, `SymbolSubscribe`, `Subscribe` | Re-validate client permissions on every event delivery |
| F-28 | Real-Time Delivery | WebSocket streaming + REST event polling | V1.0 approved | Event engine + local recovery ring/log | Cursor-based recovery (`after_seq`); retention window -> **Unresolved** |
| F-29 | Interfaces | Versioned REST API (`/api/v1/`) + OpenAPI/Swagger | V1.0 approved | Central service layer | Strict read-only endpoints |
| F-30 | Interfaces | Official Python MCP server (read-only AI tools & resources) | V1.0 approved | Central service layer | Transport/deployment details -> **Unresolved** |
| F-31 | Security | API client registry, hashed API keys, RBAC/scope permissions, IP allowlist, rate limit, audit log | V1.0 approved | Local JSON + DPAPI secrets | Key format & exact permission matrix -> **Unresolved** |
| F-32 | Storage | Local file-based storage (atomic writes, locking, backups, recovery, migrations) | V1.0 approved | Local files only | Zero external DBs |
| F-33 | Admin Panel | Local web admin UI (`127.0.0.1` default) for servers, clients, permissions, license, logs, backups | V1.0 approved | Local web UI + admin backend | Port & admin auth details -> **Unresolved** |
| F-34 | Licensing | Offline asymmetric-signed license verification | V1.0 approved | Ed25519 / RSA local verification | Commercial terms (binding, editions, limits) -> **Unresolved** |
| F-35 | Packaging | Portable Windows x64 ZIP (`MT5ManagerGateway_Portable.zip`) | V1.0 approved | Portable Python bundle / PyInstaller / Nuitka | Final bundler choice & MetaQuotes DLL legal check -> **Unresolved** |
| F-36 | Trading Write | Open market trade, close/partial close position, modify SL/TP/position | **V2.0 future** | `DealerSend`, `PositionUpdate`, `PositionDelete*` | **Strictly excluded from V1.0** |
| F-37 | Trading Write | Create, modify, or cancel pending orders | **V2.0 future** | `OrderAdd*`, `OrderUpdate*`, `OrderCancel*`, `OrderDelete*` | **Strictly excluded from V1.0** |
| F-38 | Financial Write | Deposits, withdrawals, credit operations, balance fixes | **V2.0 future** | `DealerBalance`, `DealerBalanceRaw`, `DealAdd*`, `DealPerform*`, `UserBalanceCheck*` | **Strictly excluded from V1.0** |
| F-39 | Account/Config Write | Create/update/delete/archive users, change passwords, modify groups/symbols/servers | **V2.0 future** | `UserAdd`, `UserUpdate*`, `UserDelete*`, `UserPasswordChange`, `GroupUpdate*`, `SymbolUpdate*` | **Strictly excluded from V1.0** |

