# REST API Specification (V1.0 Read-Only) — MT5 Manager Gateway

**Base Path:** `/api/v1`  
**Interactive Docs:** `/api/v1/openapi.json`, `/api/v1/docs` (Swagger UI — optional config toggle in production)  
**HTTP Methods Allowed in V1.0:** `GET` only across all `/api/v1/*` operational routes (genuine read-only boundary).

---

## 1. Common Conventions

### 1.1 Authentication
- Every endpoint except `/api/v1/health` requires API client authentication via `Authorization: Bearer <api_key>` or `X-API-Key: <api_key>`, plus IP allowlist and rate-limit checks (`SECURITY_ARCHITECTURE.md`).

### 1.2 Standard Success Response Envelope
```json
{
  "status": "ok",
  "request_id": "req_01J...",
  "timestamp_utc": "2026-12-08T00:00:00Z",
  "data": {},
  "pagination": {
    "limit": 100,
    "offset": 0,
    "returned": 25,
    "total": 250,
    "has_more": true
  }
}
```
*(Single-object endpoints omit `pagination` or set it to `null`.)*

### 1.3 Standard Error Response Envelope
```json
{
  "status": "error",
  "request_id": "req_01J...",
  "timestamp_utc": "2026-12-08T00:00:00Z",
  "error": {
    "code": "FORBIDDEN_SCOPE",
    "message": "Client is not authorized for the requested login or group.",
    "details": {},
    "mt5_retcode": null
  }
}
```
Standard HTTP error codes:
- `400 Bad Request` / `422 Unprocessable Entity` — validation failure, invalid date range, bad pagination.
- `401 Unauthorized` — missing/invalid/expired/revoked API key.
- `403 Forbidden` — IP blocked, missing capability, unauthorized `server_id`/`group`/`login`, or license restriction.
- `404 Not Found` — unknown `server_id`, `login`, `symbol`, or `ticket` (when authorized for server).
- `429 Too Many Requests` — client or IP rate limit exceeded.
- `502 Bad Gateway` / `503 Service Unavailable` — target MT5 server disconnected or SDK returned native failure (`mt5_retcode` populated safely without leaking credentials).

### 1.4 Common Validation & Pagination Rules
- `server_id`: `^[a-z0-9][a-z0-9_-]{1,31}$`
- `login`, `ticket`: positive 64-bit integer (`>= 1`)
- `group`: non-empty string (`<= 128` chars), no control characters
- `from_utc`, `to_utc`: ISO-8601 UTC timestamps (`to_utc >= from_utc`; max window cap per `OPEN_DECISIONS.md` OD-11, proposed 90 days)
- `limit`: integer `1..1000` (default `100`); `offset`: integer `>= 0` (default `0`)

---

## 2. Endpoint Inventory Summary (36 Read-Only Endpoints Across 13 Modules)

| Module | Endpoints | Underlying SDK Verification |
|---|---|---|
| **Health** | `GET /health`, `GET /health/ready` | Gateway-level (no live server needed) |
| **Client** | `GET /client/me` | Gateway-level |
| **Servers** | `GET /servers`, `GET /servers/{server_id}`, `GET /servers/{server_id}/status` | `NetworkServer`, `NetworkAddress`, `NetworkBytesRead`, `NetworkBytesSent`, `TimeServer`, `ManagerCurrent` |
| **Users** | `GET /servers/{server_id}/users`, `GET /servers/{server_id}/users/{login}`, `GET /servers/{server_id}/users/logins` | `UserRequest`, `UserRequestByGroup`, `UserRequestByGroupNumPy`, `UserLogins` |
| **Accounts** | `GET /servers/{server_id}/accounts`, `GET /servers/{server_id}/accounts/{login}` | `UserAccountRequest`, `UserAccountRequestArray`, `UserAccountRequestByLogins` (**SDK verification required** on fields vs `MTUser`) |
| **Groups** | `GET /servers/{server_id}/groups`, `GET /servers/{server_id}/groups/{group_name}` | `GroupRequestArray`, `GroupRequest`, `GroupGet`, `GroupNext`, `GroupTotal` |
| **Positions** | `GET /servers/{server_id}/positions`, `GET /servers/{server_id}/positions/{ticket}`, `GET /servers/{server_id}/accounts/{login}/positions` | `PositionRequest`, `PositionRequestByGroup`, `PositionRequestByLogins`, `PositionRequestByTickets` |
| **Orders** | `GET /servers/{server_id}/orders`, `GET /servers/{server_id}/orders/{ticket}`, `GET /servers/{server_id}/accounts/{login}/orders`, `GET /servers/{server_id}/orders/history` | `OrderRequest`, `OrderRequestOpen`, `OrderRequestByGroup`, `OrderRequestByTickets`, `HistoryRequest`, `HistoryRequestByGroup`, `HistoryRequestPage` |
| **Deals** | `GET /servers/{server_id}/deals`, `GET /servers/{server_id}/deals/{ticket}`, `GET /servers/{server_id}/accounts/{login}/deals` | `DealRequest`, `DealRequestPage`, `DealRequestByGroup`, `DealRequestByGroupSymbol`, `DealRequestByTickets` |
| **Symbols** | `GET /servers/{server_id}/symbols`, `GET /servers/{server_id}/symbols/{symbol}` | `SymbolRequestArray`, `SymbolRequest`, `SymbolGetArray`, `SymbolGet` |
| **Prices** | `GET /servers/{server_id}/prices/{symbol}`, `GET /servers/{server_id}/prices/{symbol}/stat`, `GET /servers/{server_id}/prices/bars`, `GET /servers/{server_id}/prices/ticks/history` | `TickLast`, `TickStat`, `ChartRequest`, `TickHistoryRequest` (**SDK verification required**) |
| **Reports** | `GET /servers/{server_id}/reports/account-summary`, `GET /servers/{server_id}/reports/group-summary`, `GET /servers/{server_id}/reports/pnl`, `GET /servers/{server_id}/reports/volume`, `GET /servers/{server_id}/reports/daily` | `UserAccountRequest*`, `PositionRequest*`, `DealRequest*`, `DailyRequest*` |
| **Events** | `GET /events/poll`, `GET /servers/{server_id}/events/poll` | Gateway Event Recovery Log |

---

## 3. Detailed Endpoint Specifications

### 3.1 Health & Client Self-Info

#### 1) `GET /api/v1/health`
- **Purpose:** Unauthenticated liveness probe returning gateway uptime and build version (no internal/server details).
- **Parameters / Request Schema:** None.
- **Response Schema:** `{ "gateway_status": "up", "version": "1.0.0", "mode": "read_only" }`
- **Auth / Permissions:** Public (rate-limited by IP); exposes zero server or customer info.
- **Validation / Errors:** `429` if abused.
- **Pagination / Filtering:** None.
- **SDK Operation:** None.

#### 2) `GET /api/v1/health/ready`
- **Purpose:** Authenticated readiness summary showing license validity and authorized servers' aggregate connection status.
- **Parameters / Request Schema:** None.
- **Response Schema:** `{ "ready": true, "license_valid": true, "authorized_servers_connected": 2, "authorized_servers_total": 2 }`
- **Auth / Permissions:** API key required; capability `servers:read` (filtered strictly to client's `server_scopes`).
- **Validation / Errors:** `401`, `403`, `429`.
- **Pagination / Filtering:** None.
- **SDK Operation:** Internal worker health heartbeat.

#### 3) `GET /api/v1/client/me`
- **Purpose:** Allows an API client to inspect its own assigned `client_id`, active status, authorized `server_id`s, and capability scopes (never returns key hashes or other clients).
- **Parameters / Request Schema:** None.
- **Response Schema:** `{ "client_id": "...", "capabilities": [...], "authorized_servers": ["prod_eu"], "expires_at": "..." }`
- **Auth / Permissions:** Valid API key.
- **Validation / Errors:** `401`, `429`.
- **Pagination / Filtering:** None.
- **SDK Operation:** None (reads `ClientPrincipal` + `permissions.json`).

---

### 3.2 Servers Module

#### 4) `GET /api/v1/servers`
- **Purpose:** List MT5 servers the client is authorized to access.
- **Parameters:** `status` (optional query: `connected|disconnected|reconnecting`).
- **Request Schema:** None.
- **Response Schema:** Array of `{ "server_id", "display_name", "state", "read_only": true, "last_connected_at" }` (never exposes host/IP/credentials to API clients).
- **Auth / Permissions:** API key + `servers:read`. Filters strictly to `client.server_scopes`.
- **Validation / Errors:** `400`, `401`, `403`.
- **Pagination / Filtering:** `status` filter; `limit`/`offset`.
- **SDK Operation:** Worker supervisor state.

#### 5) `GET /api/v1/servers/{server_id}`
- **Purpose:** Get metadata and connection summary for one authorized MT5 server.
- **Parameters:** Path `server_id`.
- **Request Schema:** None.
- **Response Schema:** `{ "server_id", "display_name", "state", "pump_modes", "server_time_utc", "last_error" }`.
- **Auth / Permissions:** API key + `servers:read` + `server_id in client.server_scopes`.
- **Validation / Errors:** `401`, `403`, `404`.
- **Pagination / Filtering:** None.
- **SDK Operation:** `ManagerAPI.TimeServer()`, `ManagerAPI.ManagerCurrent()`.

#### 6) `GET /api/v1/servers/{server_id}/status`
- **Purpose:** Detailed connection health & traffic counters for one authorized server.
- **Parameters:** Path `server_id`.
- **Request Schema:** None.
- **Response Schema:** `{ "server_id", "state", "bytes_read", "bytes_sent", "reconnect_attempts", "last_error_code", "last_error_message" }`.
- **Auth / Permissions:** API key + `servers:read` + server scope.
- **Validation / Errors:** `401`, `403`, `404`.
- **Pagination / Filtering:** None.
- **SDK Operation:** `ManagerAPI.NetworkBytesRead()`, `ManagerAPI.NetworkBytesSent()`, `ManagerAPI.LastError()`.

---

### 3.3 Users Module

#### 7) `GET /api/v1/servers/{server_id}/users`
- **Purpose:** List user profiles (`MTUser`) within authorized groups/logins.
- **Parameters:** Path `server_id`; Query `group` (optional wildcard mask), `logins` (comma-separated, max 200), `limit`, `offset`.
- **Request Schema:** None.
- **Response Schema:** Array of `{ "login", "name", "group", "leverage", "balance", "credit", "rights", "country", "email", "registration_utc", "last_access_utc" }` (PII fields subject to client's `pii_access` scope).
- **Auth / Permissions:** API key + `users:read` + server/group/login intersection (client-supplied `group` is intersected with `allowed_groups` and `denied_groups`).
- **Validation / Errors:** `400`, `401`, `403`, `502`/`503`.
- **Pagination / Filtering:** `group`, `logins`, `limit`, `offset`.
- **SDK Operation:** `ManagerAPI.UserRequestByGroup(group)` / `UserRequestByGroupNumPy(group, fields)` / `UserRequestByLogins(logins)`.

#### 8) `GET /api/v1/servers/{server_id}/users/{login}`
- **Purpose:** Retrieve single `MTUser` record by login.
- **Parameters:** Path `server_id`, `login`.
- **Request Schema:** None.
- **Response Schema:** Single user object (same schema as above; excludes `OTPSecret` and `PhonePassword`!).
- **Auth / Permissions:** API key + `users:read` + resolve user's `group` from MT5 and validate `(server_id, group, login)` scope before returning.
- **Validation / Errors:** `401`, `403`, `404`, `502`/`503`.
- **Pagination / Filtering:** None.
- **SDK Operation:** `ManagerAPI.UserRequest(login)` (or `UserGet(login)` when `PUMP_MODE_USERS` active — verify cache freshness).

#### 9) `GET /api/v1/servers/{server_id}/users/logins`
- **Purpose:** Fast list of authorized user login IDs for a group mask.
- **Parameters:** Path `server_id`; Query `group` (required or defaults to client's allowed groups), `limit`, `offset`.
- **Request Schema:** None.
- **Response Schema:** `{ "logins": [1001, 1002, ...] }`.
- **Auth / Permissions:** API key + `users:read` + group scope intersection.
- **Validation / Errors:** `400`, `401`, `403`, `502`/`503`.
- **Pagination / Filtering:** `group`, `limit`, `offset`.
- **SDK Operation:** `ManagerAPI.UserLogins(group)`.

---

### 3.4 Accounts Module (Live Financial Metrics)

#### 10) `GET /api/v1/servers/{server_id}/accounts`
- **Purpose:** Retrieve live trading account metrics (`MTAccount`) across authorized groups or login list.
- **Parameters:** Path `server_id`; Query `group`, `logins` (max 200), `limit`, `offset`.
- **Request Schema:** None.
- **Response Schema:** Array of `{ "login", "balance", "credit", "equity", "floating_pnl", "profit", "margin", "margin_free", "margin_level", "margin_leverage", "margin_initial", "margin_maintenance", "assets", "liabilities", "blocked_commission", "blocked_profit", "storage", "so_activation", "currency_digits" }`.
- **Auth / Permissions:** API key + `accounts:read` + server/group/login scope.
- **Validation / Errors:** `400`, `401`, `403`, `502`/`503`.
- **Pagination / Filtering:** `group`, `logins`, `limit`, `offset`.
- **SDK Operation:** `ManagerAPI.UserAccountRequestArray(group)` / `UserAccountRequestByLogins(logins)` (**SDK verification required**: confirm exact `MTAccount` fields populated vs `UserRequest`).

#### 11) `GET /api/v1/servers/{server_id}/accounts/{login}`
- **Purpose:** Retrieve live `MTAccount` metrics for one login.
- **Parameters:** Path `server_id`, `login`.
- **Request Schema:** None.
- **Response Schema:** Single `MTAccount` object (distinct financial fields, never conflated).
- **Auth / Permissions:** API key + `accounts:read` + resolve login's group + scope check.
- **Validation / Errors:** `401`, `403`, `404`, `502`/`503`.
- **Pagination / Filtering:** None.
- **SDK Operation:** `ManagerAPI.UserAccountRequest(login)`.

---

### 3.5 Groups Module

#### 12) `GET /api/v1/servers/{server_id}/groups`
- **Purpose:** List MT5 groups (`MTConGroup`) visible to the API client.
- **Parameters:** Path `server_id`; Query `mask` (default `"*"`), `limit`, `offset`.
- **Request Schema:** None.
- **Response Schema:** Array of `{ "group", "currency", "currency_digits", "margin_call", "margin_stop_out", "margin_mode", "demo_leverage", "permissions_flags" }` (excludes internal `ReportsSMTPPass`!).
- **Auth / Permissions:** API key + `groups:read` + filter returned groups strictly against `allowed_groups` / `denied_groups`.
- **Validation / Errors:** `400`, `401`, `403`, `502`/`503`.
- **Pagination / Filtering:** `mask`, `limit`, `offset`.
- **SDK Operation:** `ManagerAPI.GroupRequestArray(mask)`.

#### 13) `GET /api/v1/servers/{server_id}/groups/{group_name}`
- **Purpose:** Retrieve configuration of one authorized group (URL-encoded group path).
- **Parameters:** Path `server_id`, `group_name`.
- **Request Schema:** None.
- **Response Schema:** Single group schema (SMTP credentials redacted/omitted).
- **Auth / Permissions:** API key + `groups:read` + group scope check.
- **Validation / Errors:** `401`, `403`, `404`, `502`/`503`.
- **Pagination / Filtering:** None.
- **SDK Operation:** `ManagerAPI.GroupRequest(group_name)`.

---

### 3.6 Positions Module

#### 14) `GET /api/v1/servers/{server_id}/positions`
- **Purpose:** List currently open positions (`MTPosition`) across authorized groups/logins.
- **Parameters:** Path `server_id`; Query `group`, `logins`, `symbol`, `limit`, `offset`.
- **Request Schema:** None.
- **Response Schema:** Array of `{ "position_ticket", "login", "symbol", "action", "volume", "volume_ext", "price_open", "price_current", "price_sl", "price_tp", "profit", "storage", "contract_size", "digits", "reason", "comment", "time_create_msc", "time_update_msc" }`.
- **Auth / Permissions:** API key + `positions:read` + server/group/login scope.
- **Validation / Errors:** `400`, `401`, `403`, `502`/`503`.
- **Pagination / Filtering:** `group`, `logins`, `symbol`, `limit`, `offset`.
- **SDK Operation:** `PositionRequestByGroup`, `PositionRequestByGroupSymbol`, `PositionRequestByLogins`, `PositionRequestByLoginsSymbol` (or NumPy variants).

#### 15) `GET /api/v1/servers/{server_id}/positions/{ticket}`
- **Purpose:** Retrieve one open position by position ticket.
- **Parameters:** Path `server_id`, `ticket`.
- **Request Schema:** None.
- **Response Schema:** Single position object.
- **Auth / Permissions:** API key + `positions:read`; fetch position, resolve `position.Login` -> user group -> validate scope before returning.
- **Validation / Errors:** `401`, `403`, `404`, `502`/`503`.
- **Pagination / Filtering:** None.
- **SDK Operation:** `PositionRequestByTickets([ticket])` (or `PositionGetByTicket(ticket)` when pumped).

#### 16) `GET /api/v1/servers/{server_id}/accounts/{login}/positions`
- **Purpose:** List all open positions for a specific login.
- **Parameters:** Path `server_id`, `login`; Query `symbol`, `limit`, `offset`.
- **Request Schema:** None.
- **Response Schema:** Array of position objects.
- **Auth / Permissions:** API key + `positions:read` + login/group scope check.
- **Validation / Errors:** `400`, `401`, `403`, `404`, `502`/`503`.
- **Pagination / Filtering:** `symbol`, `limit`, `offset`.
- **SDK Operation:** `ManagerAPI.PositionRequest(login)`.

---

### 3.7 Orders Module

#### 17) `GET /api/v1/servers/{server_id}/orders`
- **Purpose:** List open/pending orders (`MTOrder`) across authorized groups/logins.
- **Parameters:** Path `server_id`; Query `group`, `logins`, `symbol`, `limit`, `offset`.
- **Request Schema:** None.
- **Response Schema:** Array of `{ "order_ticket", "login", "symbol", "type", "state", "volume_initial", "volume_current", "price_order", "price_current", "price_sl", "price_tp", "price_trigger", "time_setup_msc", "time_expiration", "position_id", "comment" }`.
- **Auth / Permissions:** API key + `orders:read` + server/group/login scope.
- **Validation / Errors:** `400`, `401`, `403`, `502`/`503`.
- **Pagination / Filtering:** `group`, `logins`, `symbol`, `limit`, `offset`.
- **SDK Operation:** `OrderRequestByGroup`, `OrderRequestByGroupSymbol`, `OrderRequestByLogins`, `OrderRequestByLoginsSymbol`.

#### 18) `GET /api/v1/servers/{server_id}/orders/{ticket}`
- **Purpose:** Retrieve single open or historical order by ticket.
- **Parameters:** Path `server_id`, `ticket`.
- **Request Schema:** None.
- **Response Schema:** Single `MTOrder` object.
- **Auth / Permissions:** API key + `orders:read` + post-fetch `order.Login` scope verification.
- **Validation / Errors:** `401`, `403`, `404`, `502`/`503`.
- **Pagination / Filtering:** None.
- **SDK Operation:** `OrderRequest(ticket)` / `HistoryRequestByTickets([ticket])` (**SDK verification required** on open vs historical order lookup).

#### 19) `GET /api/v1/servers/{server_id}/accounts/{login}/orders`
- **Purpose:** List active open orders for one login.
- **Parameters:** Path `server_id`, `login`; Query `limit`, `offset`.
- **Request Schema:** None.
- **Response Schema:** Array of `MTOrder` objects.
- **Auth / Permissions:** API key + `orders:read` + login/group scope check.
- **Validation / Errors:** `401`, `403`, `404`, `502`/`503`.
- **Pagination / Filtering:** `limit`, `offset`.
- **SDK Operation:** `ManagerAPI.OrderRequestOpen(login)`.

#### 20) `GET /api/v1/servers/{server_id}/orders/history`
- **Purpose:** Query historical orders (`MTOrder`) over a UTC date range.
- **Parameters:** Path `server_id`; Query `from_utc` (required), `to_utc` (required), `login`, `group`, `symbol`, `limit`, `offset`.
- **Request Schema:** None.
- **Response Schema:** Array of historical `MTOrder` objects.
- **Auth / Permissions:** API key + `orders:read` + scope validation.
- **Validation / Errors:** `400` (missing/invalid date range), `401`, `403`, `502`/`503`.
- **Pagination / Filtering:** `from_utc`, `to_utc`, `login`, `group`, `symbol`, `limit`, `offset`.
- **SDK Operation:** `HistoryRequestPage` (single login), `HistoryRequestByGroup`, `HistoryRequestByGroupSymbol`, `HistoryRequestByLogins`.

---

### 3.8 Deals Module (Authoritative Historical Executions & Balance Records)

#### 21) `GET /api/v1/servers/{server_id}/deals`
- **Purpose:** Query historical deals (`MTDeal`) by group, logins, and/or symbol over a UTC time window.
- **Parameters:** Path `server_id`; Query `from_utc` (required), `to_utc` (required), `group`, `logins`, `symbol`, `action` (optional filter, e.g. trade vs balance), `limit`, `offset`.
- **Request Schema:** None.
- **Response Schema:** Array of `{ "deal_ticket", "order_ticket", "position_id", "login", "symbol", "action", "entry", "volume", "volume_ext", "price", "profit", "profit_raw", "commission", "fee", "storage", "reason", "comment", "time_msc" }`.
- **Auth / Permissions:** API key + `deals:read` + server/group/login scope.
- **Validation / Errors:** `400`, `401`, `403`, `502`/`503`.
- **Pagination / Filtering:** `from_utc`, `to_utc`, `group`, `logins`, `symbol`, `action`, `limit`, `offset`.
- **SDK Operation:** `DealRequestByGroup`, `DealRequestByGroupSymbol`, `DealRequestByLogins`, `DealRequestByLoginsSymbol`.

#### 22) `GET /api/v1/servers/{server_id}/deals/{ticket}`
- **Purpose:** Retrieve single historical deal by ticket.
- **Parameters:** Path `server_id`, `ticket`.
- **Request Schema:** None.
- **Response Schema:** Single `MTDeal` object.
- **Auth / Permissions:** API key + `deals:read` + post-fetch `deal.Login` scope verification.
- **Validation / Errors:** `401`, `403`, `404`, `502`/`503`.
- **Pagination / Filtering:** None.
- **SDK Operation:** `ManagerAPI.DealRequest(ticket)`.

#### 23) `GET /api/v1/servers/{server_id}/accounts/{login}/deals`
- **Purpose:** Query historical deals for one login using native SDK pagination where supported.
- **Parameters:** Path `server_id`, `login`; Query `from_utc` (required), `to_utc` (required), `action`, `limit`, `offset`.
- **Request Schema:** None.
- **Response Schema:** Array of `MTDeal` objects.
- **Auth / Permissions:** API key + `deals:read` + login/group scope.
- **Validation / Errors:** `400`, `401`, `403`, `404`, `502`/`503`.
- **Pagination / Filtering:** `from_utc`, `to_utc`, `action`, `limit`, `offset`.
- **SDK Operation:** `ManagerAPI.DealRequestPage(login, from_date, to_date, offset, total)` (**SDK verification required** for exact offset/total behavior).

---

### 3.9 Symbols Module

#### 24) `GET /api/v1/servers/{server_id}/symbols`
- **Purpose:** List symbol specifications (`MTConSymbol`) for authorized server.
- **Parameters:** Path `server_id`; Query `mask` (default `"*"`), `group` (optional group-specific overrides), `limit`, `offset`.
- **Request Schema:** None.
- **Response Schema:** Array of `{ "symbol", "path", "description", "digits", "point", "contract_size", "currency_base", "currency_profit", "currency_margin", "spread", "volume_min", "volume_max", "volume_step", "trade_mode", "calc_mode" }`.
- **Auth / Permissions:** API key + `symbols:read` + `allowed_symbols` filter.
- **Validation / Errors:** `400`, `401`, `403`, `502`/`503`.
- **Pagination / Filtering:** `mask`, `group`, `limit`, `offset`.
- **SDK Operation:** `ManagerAPI.SymbolRequestArray(mask, group)`.

#### 25) `GET /api/v1/servers/{server_id}/symbols/{symbol}`
- **Purpose:** Retrieve full specification for one symbol.
- **Parameters:** Path `server_id`, `symbol`; Query `group` (optional).
- **Request Schema:** None.
- **Response Schema:** Single `MTConSymbol` schema including quote/trade sessions.
- **Auth / Permissions:** API key + `symbols:read` + symbol/group scope check.
- **Validation / Errors:** `401`, `403`, `404`, `502`/`503`.
- **Pagination / Filtering:** None.
- **SDK Operation:** `ManagerAPI.SymbolRequest(symbol)` / `SymbolRequest(symbol, group)`.

---

### 3.10 Prices Module

#### 26) `GET /api/v1/servers/{server_id}/prices/{symbol}`
- **Purpose:** Retrieve latest tick snapshot (`MTTickShort` / cached `TickSubscribe` quote).
- **Parameters:** Path `server_id`, `symbol`; Query `group` (optional).
- **Request Schema:** None.
- **Response Schema:** `{ "symbol", "bid", "ask", "last", "volume", "datetime_msc", "flags" }`.
- **Auth / Permissions:** API key + `prices:read` + `allowed_symbols` check.
- **Validation / Errors:** `401`, `403`, `404`, `502`/`503`.
- **Pagination / Filtering:** None.
- **SDK Operation:** `ManagerAPI.TickLast(symbol)` / `TickLast(symbol, group)` (requires `PUMP_MODE_SYMBOLS` + `SelectedAdd`; **SDK verification required**).

#### 27) `GET /api/v1/servers/{server_id}/prices/{symbol}/stat`
- **Purpose:** Retrieve daily price & session statistics (`MTTickStat`).
- **Parameters:** Path `server_id`, `symbol`.
- **Request Schema:** None.
- **Response Schema:** `{ "symbol", "bid_high", "bid_low", "ask_high", "ask_low", "last_high", "last_low", "price_open", "price_close", "trade_volume", "datetime_msc" }`.
- **Auth / Permissions:** API key + `prices:read` + `allowed_symbols` check.
- **Validation / Errors:** `401`, `403`, `404`, `502`/`503`.
- **Pagination / Filtering:** None.
- **SDK Operation:** `ManagerAPI.TickStat(symbol)` (**SDK verification required**).

#### 28) `GET /api/v1/servers/{server_id}/prices/bars`
- **Purpose:** Retrieve historical OHLC chart bars (`MTChartBar`).
- **Parameters:** Path `server_id`; Query `symbol` (required), `from_utc` (required), `to_utc` (required), `limit`, `offset`.
- **Request Schema:** None.
- **Response Schema:** Array of `{ "datetime", "open", "high", "low", "close", "tick_volume", "volume", "spread" }`.
- **Auth / Permissions:** API key + `prices:read` + `allowed_symbols`.
- **Validation / Errors:** `400`, `401`, `403`, `502`/`503`.
- **Pagination / Filtering:** Date range + `limit`/`offset`.
- **SDK Operation:** `ManagerAPI.ChartRequest(symbol, from_date, to_date)` (**SDK verification required**: verify bar timeframe — MT5 manager API typically returns M1 bars).

#### 29) `GET /api/v1/servers/{server_id}/prices/ticks/history`
- **Purpose:** Retrieve historical ticks (`MTTick`) for a symbol within a capped time range.
- **Parameters:** Path `server_id`; Query `symbol` (required), `from_utc` (required), `to_utc` (required, short cap e.g. 24h), `limit`, `offset`.
- **Request Schema:** None.
- **Response Schema:** Array of `{ "symbol", "bid", "ask", "last", "volume", "bank", "flags", "datetime_msc" }`.
- **Auth / Permissions:** API key + `prices:read` + `allowed_symbols`.
- **Validation / Errors:** `400`, `401`, `403`, `502`/`503`.
- **Pagination / Filtering:** Short date range + `limit`/`offset`.
- **SDK Operation:** `ManagerAPI.TickHistoryRequest(symbol, from_date, to_date)` (**SDK verification required**).

---

### 3.11 Reports Module (Authoritative Financial & Trading Summaries)

All reporting endpoints strictly separate `balance`, `credit`, `equity`, `floating_pnl`, `realized_pnl`, `margin`, `free_margin`, `margin_level`, `commission`, `swap_storage`, and `volume`.

#### 30) `GET /api/v1/servers/{server_id}/reports/account-summary`
- **Purpose:** Combined authoritative balance, equity, margin, floating P&L, and open-position count for a single login.
- **Parameters:** Path `server_id`; Query `login` (required).
- **Request Schema:** None.
- **Response Schema:** `{ "login", "group", "currency", "balance", "credit", "equity", "floating_pnl", "margin", "free_margin", "margin_level", "open_positions_count", "total_open_volume" }`.
- **Auth / Permissions:** API key + `reports:read` + login/group scope.
- **Validation / Errors:** `400`, `401`, `403`, `404`, `502`/`503`.
- **Pagination / Filtering:** None.
- **SDK Operation:** `UserRequest(login)` + `UserAccountRequest(login)` + `PositionRequest(login)`.

#### 31) `GET /api/v1/servers/{server_id}/reports/group-summary`
- **Purpose:** Aggregated equity, balance, credit, floating P&L, margin, and exposure summary for authorized group(s).
- **Parameters:** Path `server_id`; Query `group` (required, intersected with client `allowed_groups`).
- **Request Schema:** None.
- **Response Schema:** `{ "group", "account_count", "total_balance", "total_credit", "total_equity", "total_floating_pnl", "total_margin", "total_free_margin", "open_positions_count", "by_symbol_exposure": [...] }`.
- **Auth / Permissions:** API key + `reports:read` + group scope.
- **Validation / Errors:** `400`, `401`, `403`, `502`/`503`.
- **Pagination / Filtering:** `group`.
- **SDK Operation:** `UserRequestByGroupNumPy` + `UserAccountRequestArray` + `PositionRequestByGroupNumPy` (**SDK verification required**).

#### 32) `GET /api/v1/servers/{server_id}/reports/pnl`
- **Purpose:** Authoritative realized P&L (from closed/executed `MTDeal`s) and current floating P&L (from `MTAccount`/`MTPosition`) over a UTC date range.
- **Parameters:** Path `server_id`; Query `from_utc` (required), `to_utc` (required), `login`, `group`, `symbol`.
- **Request Schema:** None.
- **Response Schema:** `{ "period_from_utc", "period_to_utc", "realized_pnl", "commission", "fee", "swap_storage", "net_realized_pnl", "balance_deposits", "balance_withdrawals", "credit_delta", "current_floating_pnl", "deal_count" }`.
- **Auth / Permissions:** API key + `reports:read` + server/group/login scope.
- **Validation / Errors:** `400`, `401`, `403`, `502`/`503`.
- **Pagination / Filtering:** `from_utc`, `to_utc`, `login`, `group`, `symbol`.
- **SDK Operation:** `DealRequest*` / `DealRequestByGroupNumPy` + `PositionRequest*` + `UserAccountRequest*`.

#### 33) `GET /api/v1/servers/{server_id}/reports/volume`
- **Purpose:** Trading volume breakdown (lots, extended volume, notional/turnover where available, deal counts) grouped by symbol or account.
- **Parameters:** Path `server_id`; Query `from_utc` (required), `to_utc` (required), `group`, `login`, `symbol`, `group_by` (`symbol|login`, default `symbol`).
- **Request Schema:** None.
- **Response Schema:** `{ "total_volume", "total_volume_ext", "total_deals", "breakdown": [ { "key", "buy_volume", "sell_volume", "total_volume", "deal_count" } ] }`.
- **Auth / Permissions:** API key + `reports:read` + server/group/login scope.
- **Validation / Errors:** `400`, `401`, `403`, `502`/`503`.
- **Pagination / Filtering:** `group_by`, `limit`, `offset`.
- **SDK Operation:** `DealRequestByGroupNumPy` / `DealRequestNumPy`.

#### 34) `GET /api/v1/servers/{server_id}/reports/daily`
- **Purpose:** Retrieve end-of-day account snapshots (`MTDaily`) from MT5 server history.
- **Parameters:** Path `server_id`; Query `from_utc` (required), `to_utc` (required), `login`, `group`, `light` (bool, default `false`), `limit`, `offset`.
- **Request Schema:** None.
- **Response Schema:** Array of `{ "datetime", "login", "group", "currency", "balance", "balance_prev_day", "credit", "equity_prev_day", "profit", "profit_equity", "margin", "margin_free", "margin_level", "daily_balance", "daily_profit", "daily_storage", "daily_comm_instant" }`.
- **Auth / Permissions:** API key + `reports:read` + server/group/login scope.
- **Validation / Errors:** `400`, `401`, `403`, `502`/`503`.
- **Pagination / Filtering:** `from_utc`, `to_utc`, `login`, `group`, `limit`, `offset`.
- **SDK Operation:** `DailyRequest*` / `DailyRequestLight*` (**SDK verification required**; note `_core.pyi` param name quirk on `DailyRequestByGroup(login, ...)` where `login` is actually the group string—verify at runtime!).

---

### 3.12 Events Module (REST Polling)

#### 35) `GET /api/v1/events/poll`
- **Purpose:** Poll normalized non-tick events across all servers authorized for the client using per-server sequence cursors.
- **Parameters:** Query `cursors` (JSON/compact map `server_a:1042,server_b:88`), `event_types` (optional CSV), `limit` (default `100`, max `500`).
- **Request Schema:** None.
- **Response Schema:** `{ "events": [ ... ], "next_cursors": { "server_a": 1060 }, "gap_detected": false }`.
- **Auth / Permissions:** API key + `events:read`; filters every returned event through `AuthorizationService` before serialization.
- **Validation / Errors:** `400`, `401`, `403`.
- **Pagination / Filtering:** Cursor-based (`after_seq`), `event_types`, `limit`.
- **SDK Operation:** Gateway Event Recovery Store (fed by verified `*Subscribe` sinks).

#### 36) `GET /api/v1/servers/{server_id}/events/poll`
- **Purpose:** Poll normalized non-tick events for one authorized MT5 server starting after `after_seq`.
- **Parameters:** Path `server_id`; Query `after_seq` (int `>= 0`, default `0` = latest window start), `event_types`, `login`, `group`, `limit` (`1..500`).
- **Request Schema:** None.
- **Response Schema:** `{ "server_id", "events": [...], "next_seq": 1060, "earliest_available_seq": 500, "gap_detected": false }`.
- **Auth / Permissions:** API key + `events:read` + server/group/login scope re-validated per event.
- **Validation / Errors:** `400`, `401`, `403`, `404`.
- **Pagination / Filtering:** `after_seq`, `event_types`, `login`, `group`, `limit`.
- **SDK Operation:** Gateway Event Recovery Store.
