# MT5 Manager Gateway — Master Project Specification

**Version:** 1.0-PLANNING  
**Stage:** Planning & Architecture Specification (Implementation NOT Yet Authorized)  
**Primary Sources of Truth:**
- `docs/01-project-understanding/AI_AGENT_UNDERSTANDING.md`
- `docs/02-technical-reference/mt5manager_python_sdk_mcp_server_blueprint.md`
- `planning/SDK_METHOD_INVENTORY.md`

---

## 1. Executive Summary & Confirmed Product Decisions

**MT5 Manager Gateway** is a commercial-grade, portable Windows x64 Python gateway connecting multiple MetaTrader 5 Manager servers via MetaQuotes' official `MT5Manager` package, exposing unified read-only access over **REST**, **WebSocket**, and **MCP**.

| Area | Confirmed Non-Negotiable Decision |
|---|---|
| **Product** | MT5 Manager Gateway |
| **Language & Platform** | Python on Windows x64 (`win_amd64`) |
| **MT5 Integration** | Official MetaQuotes `MT5Manager` package (`mt5manager 5.0.5735` verified) |
| **MT5 Connections** | Multiple independent MT5 Manager servers |
| **External Interfaces** | REST (`/api/v1/`), WebSocket (`/ws/v1/events`) + REST polling, MCP Server |
| **Storage** | Local file-based storage only (**zero external databases**) |
| **Administration** | Local web-based administration panel (`127.0.0.1` default) |
| **Licensing** | Offline asymmetric license-key activation |
| **Distribution** | Portable ZIP only (`MT5ManagerGateway_Portable.zip`) |
| **V1.0 Scope** | Strictly **read-only** monitoring, reporting, market data, and event streaming |
| **V2.0 Scope** | Full trading & financial writes (deferred milestone after 6+ months; excluded from V1.0) |

---

## 2. Verified SDK Findings Summary (`mt5manager 5.0.5735`)

Direct runtime and `_core.pyi` introspection confirmed:
- **Environment:** Python `3.14.4` (64-bit AMD64), `mt5manager 5.0.5735` (`cp314-cp314-win_amd64`), `numpy 2.4.4`.
- **Native Components:** `MT5APIManager64.dll` (6.90 MB), `_core.cp314-win_amd64.pyd` (3.17 MB), `_core.pyi` (21,825 lines).
- **Method Surface:** `ManagerAPI` (356 methods), `AdminAPI` (410 methods), 4 module functions (`InitializeManagerAPIPath`, `LastError`, `LicenseCheckManager`, `LicenseCheckAdmin`), 82 classes, 16 `ManagerAPI.EnPumpModes` flags, 197 `EnMTAPIRetcode` members.
- **Verified Sink Callbacks:** `Subscribe` (`OnConnect`, `OnDisconnect`), `PositionSubscribe` (`OnPositionAdd/Update/Delete/Clean/Sync`), `OrderSubscribe` (`OnOrderAdd/Update/Delete/Clean/Sync`), `DealSubscribe` (`OnDealAdd/Update/Delete/Clean/Sync`), `TickSubscribe` (`OnTick`, `OnTickStat`, `OnTickFeeder`, `OnTickStatFeeder`), `UserSubscribe` (`OnUserAdd/Update/Delete/Login/Logout/...`), `UserAccountSubscribe` (`OnAccountMarginCallEnter/Leave`, `OnAccountStopOutEnter/Leave`), `GroupSubscribe`, `SymbolSubscribe`, `SummarySubscribe`, `ExposureSubscribe`, `BookSubscribe` (`OnBook`), `TimeSubscribe`.
- **Pending Live Verification (`OPEN_DECISIONS.md` OD-15):** Callback parameter arities not shown in the blueprint, `DealSubscribe` pump flag requirements, `UserAccountRequest*` vs `UserRequest*` field parity, and live multi-server load behavior require testing against a live MT5 server.

---

## 3. Specification Suite Map

| Domain | Specification Document |
|---|---|
| **System Architecture** | [SYSTEM_ARCHITECTURE.md](03-architecture/SYSTEM_ARCHITECTURE.md) |
| **Multi-Server Engine** | [MULTI_SERVER_ARCHITECTURE.md](03-architecture/MULTI_SERVER_ARCHITECTURE.md) |
| **Security Architecture** | [SECURITY_ARCHITECTURE.md](03-architecture/SECURITY_ARCHITECTURE.md) |
| **Local File Storage** | [DATA_STORAGE_ARCHITECTURE.md](03-architecture/DATA_STORAGE_ARCHITECTURE.md) |
| **REST API (`/api/v1/`)** | [REST_API_SPECIFICATION.md](04-api/REST_API_SPECIFICATION.md) (36 read-only endpoints across 13 modules) |
| **WebSocket Events** | [WEBSOCKET_EVENT_SPECIFICATION.md](04-api/WEBSOCKET_EVENT_SPECIFICATION.md) |
| **MCP Server** | [MCP_TOOL_SPECIFICATION.md](04-api/MCP_TOOL_SPECIFICATION.md) (18 read-only tools, 3 resources, 2 prompts) |
| **Offline Licensing** | [OFFLINE_LICENSE_SPECIFICATION.md](06-licensing/OFFLINE_LICENSE_SPECIFICATION.md) |
| **Portable Packaging** | [PORTABLE_PACKAGING.md](07-release/PORTABLE_PACKAGING.md) |
| **Development Roadmap** | [DEVELOPMENT_ROADMAP.md](05-development/DEVELOPMENT_ROADMAP.md) |
| **Testing Strategy** | [TESTING_STRATEGY.md](05-development/TESTING_STRATEGY.md) |
| **Coding Standards** | [CODING_STANDARDS.md](05-development/CODING_STANDARDS.md) |
| **SDK Inventory** | [SDK_METHOD_INVENTORY.md](../planning/SDK_METHOD_INVENTORY.md) |
| **Feature Matrix** | [FEATURE_MATRIX.md](../planning/FEATURE_MATRIX.md) |
| **Open Decisions** | [OPEN_DECISIONS.md](../planning/OPEN_DECISIONS.md) |
| **Acceptance Criteria** | [ACCEPTANCE_CRITERIA.md](../planning/ACCEPTANCE_CRITERIA.md) |

---

## 4. Local Web Administration Panel Specification

- **Default Endpoint:** `http://127.0.0.1:<port>/admin` (or `https://127.0.0.1:<port>/admin` per `OD-03`). Loopback-only by default; remote admin disabled unless explicitly configured with TLS + IP allowlist + strong admin auth.
- **Authentication:** Local `admin_users.json` with Argon2id password hashes, account lockout, session cookies (`HttpOnly`, `SameSite=Strict`), and CSRF protection. Never uses hardcoded default passwords.
- **Credential Privacy:** Admin UI masks stored MT5 server passwords and never returns plaintext secrets to the browser or any API client.
- **Required 11 Sections:**
  1. **Dashboard** — Gateway health, license status, active servers, active WS clients, recent security alerts.
  2. **MT5 Server Configuration** — Add/edit/remove MT5 servers (`server_id`, host:port, manager login, DPAPI-encrypted password, pump flags, symbol watchlist).
  3. **Connection Status** — Live per-server state, connect/disconnect/reconnect controls, bytes read/sent, `LastError` diagnostics.
  4. **API Clients** — Create/disable/revoke/rotate API keys (one-time secret reveal), IP allowlists, rate limits.
  5. **Client Permissions** — Assign per-client `server_scopes`, `allowed_groups`, `denied_groups`, `allowed_logins`, `denied_logins`, capabilities, and PII access levels.
  6. **Subscription Configuration** — Configure server tick watchlists (`SelectedAdd`), event WAL retention, and queue caps.
  7. **License Activation & Status** — Upload/paste offline signed `.lic` payload, display verified customer/edition/server limits/expiry.
  8. **Application Settings** — Bind addresses, TLS cert upload/status, CORS, trusted proxies, logging levels.
  9. **Security Logs** — Searchable viewer over `logs/security/audit_*.jsonl` (auth failures, scope denials, admin edits).
  10. **Application Logs** — Tail/filter `logs/application/` and `logs/connection/`.
  11. **Backup & Recovery** — Export integrity-checked config ZIPs (secrets omitted or passphrase-encrypted), validate & restore backups.

---

## 5. Genuine V1.0 Read-Only Boundary & Risk Register

### 5.1 Strictly Excluded from V1.0
- Zero endpoints, WebSocket ops, MCP tools, admin UI actions, or worker RPC handlers may execute: market/pending orders, position close/partial close/SL/TP/modify, deposits/withdrawals/credits, user create/update/delete/password-change, or MT5 group/symbol/server mutations.

### 5.2 Key Technical & Delivery Risks
1. **Native DLL Multi-Instance Stability (`OD-14`):** Running multiple `ManagerAPI` instances in one process vs. worker subprocesses must be benchmarked on live servers before coding Phase 2.
2. **Untested Live Server Sink Payloads (`OD-15`):** `OrderSubscribe`, `DealSubscribe`, and `UserAccountSubscribe` callback parameters and pump-mode behaviors require a staging MT5 server test early in Phase 1.
3. **MetaQuotes Commercial Redistribution (`OD-09`):** Legal review of bundling `MT5APIManager64.dll` inside `MT5ManagerGateway_Portable.zip` is required before commercial release.
4. **High-Frequency Tick Backpressure (`OD-10`):** Unbounded tick queuing can exhaust memory; bounded queues + symbol coalescing + slow-consumer disconnects are mandatory.
5. **Commercial License Decisions (`OD-04`–`OD-07`):** Machine binding, activation counts, expiry behavior, and edition tiers must be decided by the project owner prior to Phase 6.

---

## 6. Sign-Off Gate

Implementation in `application/`, `config/`, `tests/`, and `scripts/` **must not begin** until the project owner:
1. Reviews and approves this specification suite.
2. Resolves or prioritizes `planning/OPEN_DECISIONS.md` (`OD-01` through `OD-15`).
3. Explicitly authorizes Phase 1 development.

