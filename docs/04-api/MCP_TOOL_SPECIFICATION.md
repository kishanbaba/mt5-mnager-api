# MCP Server Specification (V1.0 Read-Only) — MT5 Manager Gateway

**SDK:** Official Python `mcp` SDK (to be added and pinned during implementation)  
**Security Boundary:** Uses the exact same Central Service Layer, `ClientPrincipal` authentication, and server/group/login `AuthorizationService` as REST and WebSocket.

---

## 1. Architecture & AI Agent Safety Rules

1. **Shared Service Layer:** MCP tool handlers are thin adapters calling `ServerReadService`, `AccountService`, `TradingReadService`, `MarketDataService`, `ReportingService`, and `EventService`.
2. **Genuine V1.0 Read-Only Guarantee:**
   - Zero write tools exist in V1.0 (`mt5_open_trade`, `mt5_close_position`, `mt5_balance_operation`, `mt5_create_user`, `mt5_update_user`, `mt5_change_user_password` are **strictly excluded**).
   - Every tool carries MCP `ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True)`.
3. **Transport Options (`OPEN_DECISIONS.md` OD-12):**
   - **Local `stdio`:** Launches authenticated under a bound local `client_id` / API key from secure local config/env for desktop AI agents.
   - **Remote `Streamable HTTP`:** Served over HTTPS with `Authorization: Bearer <api_key>`, IP allowlisting, and rate limiting.
4. **Prompt-Injection & Scope Safety:**
   - Tool descriptions explicitly state read-only scope, server/group/login scoping, live vs historical semantics, and that viewing trading data grants **no** trading authority.
   - An AI agent cannot escalate privileges by passing an arbitrary `server_id`, `group`, or `login` argument.

---

## 2. V1.0 MCP Tool Inventory (18 Read-Only Tools)

| # | Tool Name | Required Capability | Central Service | Underlying Verified SDK Method(s) |
|---|---|---|---|---|
| 1 | `mt5_health_check` | *(valid client)* | `ServerReadService` | Worker supervisor heartbeat |
| 2 | `mt5_list_servers` | `servers:read` | `ServerReadService` | Worker supervisor registry |
| 3 | `mt5_get_server_status` | `servers:read` | `ServerReadService` | `NetworkBytesRead`, `NetworkBytesSent`, `TimeServer`, `LastError` |
| 4 | `mt5_get_user` | `users:read` | `AccountService` | `UserRequest(login)` |
| 5 | `mt5_list_users_by_group` | `users:read` | `AccountService` | `UserRequestByGroup(group)` / `UserLogins(group)` |
| 6 | `mt5_get_account` | `accounts:read` | `AccountService` | `UserAccountRequest(login)` *(SDK verification required)* |
| 7 | `mt5_list_groups` | `groups:read` | `AccountService` | `GroupRequestArray(mask)` |
| 8 | `mt5_get_positions` | `positions:read` | `TradingReadService` | `PositionRequest(login)` / `PositionRequestByGroup(group)` |
| 9 | `mt5_get_orders` | `orders:read` | `TradingReadService` | `OrderRequestOpen(login)` / `OrderRequestByGroup(group)` |
| 10 | `mt5_get_order_history` | `orders:read` | `TradingReadService` | `HistoryRequestPage` / `HistoryRequestByGroup` |
| 11 | `mt5_get_user_deals` | `deals:read` | `TradingReadService` | `DealRequestPage(login, from_date, to_date, offset, total)` |
| 12 | `mt5_get_deals_by_group` | `deals:read` | `TradingReadService` | `DealRequestByGroup(group, from_date, to_date)` |
| 13 | `mt5_get_symbols` | `symbols:read` | `MarketDataService` | `SymbolRequestArray(mask, group)` |
| 14 | `mt5_get_tick` | `prices:read` | `MarketDataService` | `TickLast(symbol)` / `TickStat(symbol)` *(SDK verification required)* |
| 15 | `mt5_get_profit_loss` | `reports:read` | `ReportingService` | `DealRequest*` + `PositionRequest*` + `UserAccountRequest*` |
| 16 | `mt5_get_account_summary` | `reports:read` | `ReportingService` | `UserRequest` + `UserAccountRequest` + `PositionRequest` |
| 17 | `mt5_get_group_summary` | `reports:read` | `ReportingService` | `UserRequestByGroupNumPy` + `UserAccountRequestArray` + `PositionRequestByGroupNumPy` |
| 18 | `mt5_poll_events` | `events:read` | `EventService` | Gateway Event Recovery Store |

---

## 3. Detailed Tool Specifications

*(All tools enforce Pydantic parameter validation, redact MT5 credentials, and return structured MCP `CallToolResult` errors (`isError=true`) with safe error codes (`UNAUTHORIZED`, `FORBIDDEN_SCOPE`, `VALIDATION_ERROR`, `NOT_FOUND`, `SERVER_UNAVAILABLE`) on failure.)*

1. **`mt5_health_check`**
   - **Description:** Returns gateway read-only mode, license readiness, and count of authorized connected MT5 servers.
   - **Parameters:** None.
   - **Validation / Permissions:** Authenticated `ClientPrincipal`.
   - **Return Schema:** `{ "ready": bool, "mode": "read_only", "authorized_servers_connected": int, "authorized_servers_total": int }`.
   - **Service / SDK:** `ServerReadService` / supervisor health.
   - **Errors:** `UNAUTHORIZED`, `RATE_LIMITED`.

2. **`mt5_list_servers`**
   - **Description:** Lists MT5 server IDs and connection states authorized for the current API client (read-only).
   - **Parameters:** `status?: "connected" | "disconnected" | "reconnecting"`.
   - **Validation / Permissions:** `servers:read`, filtered to `client.server_scopes`.
   - **Return Schema:** `{ "servers": [{ "server_id", "display_name", "state", "read_only": true }] }`.
   - **Service / SDK:** `ServerReadService` / supervisor state.
   - **Errors:** `UNAUTHORIZED`, `FORBIDDEN_SCOPE`.

3. **`mt5_get_server_status`**
   - **Description:** Retrieves live connection diagnostics, server clock, and traffic counters for one authorized MT5 server.
   - **Parameters:** `server_id: str`.
   - **Validation / Permissions:** `server_id` regex; `servers:read` + server scope.
   - **Return Schema:** `{ "server_id", "state", "server_time_utc", "bytes_read", "bytes_sent", "reconnect_attempts", "last_error" }`.
   - **Service / SDK:** `ServerReadService` / `TimeServer()`, `NetworkBytesRead()`, `NetworkBytesSent()`, `LastError()`.
   - **Errors:** `FORBIDDEN_SCOPE`, `NOT_FOUND`, `SERVER_UNAVAILABLE`.

4. **`mt5_get_user`**
   - **Description:** Reads live user profile metadata (`MTUser`) for an authorized login on a specific MT5 server. Read-only; never exposes passwords or OTP secrets.
   - **Parameters:** `server_id: str`, `login: int`.
   - **Validation / Permissions:** `login >= 1`; `users:read` + resolved user group scope check.
   - **Return Schema:** `{ "login", "name", "group", "leverage", "balance", "credit", "rights", "country", "registration_utc" }`.
   - **Service / SDK:** `AccountService` / `UserRequest(login)`.
   - **Errors:** `FORBIDDEN_SCOPE`, `NOT_FOUND`, `SERVER_UNAVAILABLE`.

5. **`mt5_list_users_by_group`**
   - **Description:** Lists authorized user profiles matching a group mask on a server (paginated).
   - **Parameters:** `server_id: str`, `group: str`, `limit: int = 50`, `offset: int = 0`.
   - **Validation / Permissions:** `1 <= limit <= 200`; `users:read` + group scope intersection.
   - **Return Schema:** `{ "users": [...], "total": int, "has_more": bool }`.
   - **Service / SDK:** `AccountService` / `UserRequestByGroup(group)`.
   - **Errors:** `VALIDATION_ERROR`, `FORBIDDEN_SCOPE`, `SERVER_UNAVAILABLE`.

6. **`mt5_get_account`**
   - **Description:** Reads live balance, credit, equity, floating P&L, margin, free margin, and margin level (`MTAccount`) for one authorized login.
   - **Parameters:** `server_id: str`, `login: int`.
   - **Validation / Permissions:** `accounts:read` + login/group scope.
   - **Return Schema:** `{ "login", "balance", "credit", "equity", "floating_pnl", "margin", "margin_free", "margin_level", "margin_leverage" }`.
   - **Service / SDK:** `AccountService` / `UserAccountRequest(login)` *(SDK verification required)*.
   - **Errors:** `FORBIDDEN_SCOPE`, `NOT_FOUND`, `SERVER_UNAVAILABLE`.

7. **`mt5_list_groups`**
   - **Description:** Lists MT5 groups (`MTConGroup`) authorized for the client on a server.
   - **Parameters:** `server_id: str`, `mask: str = "*"`, `limit: int = 100`, `offset: int = 0`.
   - **Validation / Permissions:** `groups:read` + server-side group filter.
   - **Return Schema:** `{ "groups": [{ "group", "currency", "margin_call", "margin_stop_out", "demo_leverage" }] }`.
   - **Service / SDK:** `AccountService` / `GroupRequestArray(mask)`.
   - **Errors:** `FORBIDDEN_SCOPE`, `SERVER_UNAVAILABLE`.

8. **`mt5_get_positions`**
   - **Description:** Reads currently open positions (`MTPosition`) by login or group on a server. Read-only live snapshot; cannot modify or close positions.
   - **Parameters:** `server_id: str`, `login?: int`, `group?: str`, `symbol?: str`, `limit: int = 100`, `offset: int = 0`.
   - **Validation / Permissions:** Must supply `login` or `group` (or defaults to client scope); `positions:read` + scope check.
   - **Return Schema:** `{ "positions": [...], "total": int, "has_more": bool }`.
   - **Service / SDK:** `TradingReadService` / `PositionRequest`, `PositionRequestByGroup`, `PositionRequestByGroupSymbol`.
   - **Errors:** `VALIDATION_ERROR`, `FORBIDDEN_SCOPE`, `SERVER_UNAVAILABLE`.

9. **`mt5_get_orders`**
   - **Description:** Reads active/pending orders (`MTOrder`) by login or group. Read-only; cannot place or cancel orders.
   - **Parameters:** `server_id: str`, `login?: int`, `group?: str`, `symbol?: str`, `limit: int = 100`, `offset: int = 0`.
   - **Validation / Permissions:** `orders:read` + scope check.
   - **Return Schema:** `{ "orders": [...], "total": int, "has_more": bool }`.
   - **Service / SDK:** `TradingReadService` / `OrderRequestOpen`, `OrderRequestByGroup`, `OrderRequestByGroupSymbol`.
   - **Errors:** `VALIDATION_ERROR`, `FORBIDDEN_SCOPE`, `SERVER_UNAVAILABLE`.

10. **`mt5_get_order_history`**
    - **Description:** Queries historical orders (`MTOrder`) over an explicit UTC date range from authoritative MT5 server history.
    - **Parameters:** `server_id: str`, `from_utc: str`, `to_utc: str`, `login?: int`, `group?: str`, `limit: int = 100`, `offset: int = 0`.
    - **Validation / Permissions:** Valid date range (`<= 90 days`); `orders:read` + scope check.
    - **Return Schema:** `{ "orders": [...], "total": int, "has_more": bool }`.
    - **Service / SDK:** `TradingReadService` / `HistoryRequestPage`, `HistoryRequestByGroup`.
    - **Errors:** `VALIDATION_ERROR`, `FORBIDDEN_SCOPE`, `SERVER_UNAVAILABLE`.

11. **`mt5_get_user_deals`**
    - **Description:** Queries authoritative historical deals (`MTDeal` — trades, commissions, swaps, balance adjustments) for a single authorized login.
    - **Parameters:** `server_id: str`, `login: int`, `from_utc: str`, `to_utc: str`, `limit: int = 100`, `offset: int = 0`.
    - **Validation / Permissions:** Valid UTC range; `deals:read` + login/group scope.
    - **Return Schema:** `{ "deals": [...], "total": int, "has_more": bool }`.
    - **Service / SDK:** `TradingReadService` / `DealRequestPage(login, from_date, to_date, offset, total)`.
    - **Errors:** `VALIDATION_ERROR`, `FORBIDDEN_SCOPE`, `NOT_FOUND`, `SERVER_UNAVAILABLE`.

12. **`mt5_get_deals_by_group`**
    - **Description:** Queries authoritative historical deals across an authorized group over a UTC time window.
    - **Parameters:** `server_id: str`, `group: str`, `from_utc: str`, `to_utc: str`, `symbol?: str`, `limit: int = 100`, `offset: int = 0`.
    - **Validation / Permissions:** Valid UTC range; `deals:read` + group scope intersection.
    - **Return Schema:** `{ "deals": [...], "total": int, "has_more": bool }`.
    - **Service / SDK:** `TradingReadService` / `DealRequestByGroup`, `DealRequestByGroupSymbol`.
    - **Errors:** `VALIDATION_ERROR`, `FORBIDDEN_SCOPE`, `SERVER_UNAVAILABLE`.

13. **`mt5_get_symbols`**
    - **Description:** Lists symbol specifications (`MTConSymbol`) matching an optional mask.
    - **Parameters:** `server_id: str`, `mask: str = "*"`, `group?: str`, `limit: int = 100`, `offset: int = 0`.
    - **Validation / Permissions:** `symbols:read` + `allowed_symbols` filter.
    - **Return Schema:** `{ "symbols": [...], "total": int }`.
    - **Service / SDK:** `MarketDataService` / `SymbolRequestArray(mask, group)`.
    - **Errors:** `FORBIDDEN_SCOPE`, `SERVER_UNAVAILABLE`.

14. **`mt5_get_tick`**
    - **Description:** Reads latest market tick (`bid`, `ask`, `last`, `datetime_msc`) and optional daily stat for an authorized symbol.
    - **Parameters:** `server_id: str`, `symbol: str`, `include_stat: bool = False`.
    - **Validation / Permissions:** `prices:read` + `allowed_symbols`.
    - **Return Schema:** `{ "symbol", "bid", "ask", "last", "datetime_msc", "stat": {...}|null }`.
    - **Service / SDK:** `MarketDataService` / `TickLast(symbol)`, `TickStat(symbol)` *(SDK verification required)*.
    - **Errors:** `FORBIDDEN_SCOPE`, `NOT_FOUND`, `SERVER_UNAVAILABLE`.

15. **`mt5_get_profit_loss`**
    - **Description:** Computes authoritative realized P&L (from historical deals) and current floating P&L (from open positions/account) for a login or group over a UTC period.
    - **Parameters:** `server_id: str`, `from_utc: str`, `to_utc: str`, `login?: int`, `group?: str`, `symbol?: str`.
    - **Validation / Permissions:** `reports:read` + scope check.
    - **Return Schema:** `{ "realized_pnl", "commission", "fee", "swap_storage", "net_realized_pnl", "current_floating_pnl", "deal_count" }`.
    - **Service / SDK:** `ReportingService` / `DealRequest*` + `PositionRequest*`.
    - **Errors:** `VALIDATION_ERROR`, `FORBIDDEN_SCOPE`, `SERVER_UNAVAILABLE`.

16. **`mt5_get_account_summary`**
    - **Description:** Returns a consolidated live snapshot of balance, credit, equity, floating P&L, margin, free margin, margin level, and open positions count for one authorized login.
    - **Parameters:** `server_id: str`, `login: int`.
    - **Validation / Permissions:** `reports:read` + login/group scope.
    - **Return Schema:** `{ "login", "group", "currency", "balance", "credit", "equity", "floating_pnl", "margin", "free_margin", "margin_level", "open_positions_count" }`.
    - **Service / SDK:** `ReportingService` / `UserRequest` + `UserAccountRequest` + `PositionRequest`.
    - **Errors:** `FORBIDDEN_SCOPE`, `NOT_FOUND`, `SERVER_UNAVAILABLE`.

17. **`mt5_get_group_summary`**
    - **Description:** Returns aggregated equity, balance, margin, floating P&L, and net symbol exposure across an authorized group.
    - **Parameters:** `server_id: str`, `group: str`.
    - **Validation / Permissions:** `reports:read` + group scope intersection.
    - **Return Schema:** `{ "group", "account_count", "total_balance", "total_credit", "total_equity", "total_floating_pnl", "total_margin", "open_positions_count" }`.
    - **Service / SDK:** `ReportingService` / `UserRequestByGroupNumPy` + `UserAccountRequestArray` + `PositionRequestByGroupNumPy`.
    - **Errors:** `FORBIDDEN_SCOPE`, `SERVER_UNAVAILABLE`.

18. **`mt5_poll_events`**
    - **Description:** Polls retained non-tick gateway events (`position.*`, `order.*`, `deal.*`, `account.*`, `server.*`) after `after_seq` for one authorized server.
    - **Parameters:** `server_id: str`, `after_seq: int = 0`, `event_types?: list[str]`, `limit: int = 100`.
    - **Validation / Permissions:** `events:read` + per-event authorization filtering before return.
    - **Return Schema:** `{ "server_id", "events": [...], "next_seq": int, "gap_detected": bool }`.
    - **Service / SDK:** `EventService` / Gateway Event Recovery Store.
    - **Errors:** `VALIDATION_ERROR`, `FORBIDDEN_SCOPE`.

---

## 4. MCP Resources & Prompts (Read-Only)

- **Resources (Dynamic Read-Only Context):**
  - `mt5://servers` — Authorized servers & live connection states
  - `mt5://servers/{server_id}/groups` — Authorized group directory
  - `mt5://servers/{server_id}/symbols` — Symbol catalog
- **Prompts (Guided Read-Only Analysis Templates):**
  - `risk_account_review(server_id, login)` — Guides the AI agent to call `mt5_get_account_summary`, `mt5_get_positions`, and `mt5_get_user_deals` to summarize margin health and recent P&L without suggesting unauthorized execution.
  - `group_exposure_brief(server_id, group)` — Guides the AI agent to call `mt5_get_group_summary` and `mt5_get_positions` for risk-desk reporting.

