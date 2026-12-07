# WebSocket Event Specification — MT5 Manager Gateway

**Endpoint:** `wss://<host>:<port>/ws/v1/events` (loopback `ws://127.0.0.1:<port>/ws/v1/events` permitted only on localhost)  
**Scope:** Real-time read-only event streaming (V1.0 permits **subscription control and heartbeat frames only** — zero trading or write commands).

---

## 1. Authentication & Connection Lifecycle

### 1.1 Handshake Authentication
1. **Primary (Recommended):** Client sends `Authorization: Bearer <api_key>` or `X-API-Key: <api_key>` in the HTTP Upgrade request headers.
2. **Fallback (Browser/Restricted WS Clients):** If headers are omitted, server accepts TCP/WS upgrade into an `UNAUTHENTICATED` state for at most **5 seconds** (`auth_timeout_s`). The client MUST send an `auth` frame (`{"op": "auth", "api_key": "..."}`) as its first message.
3. **Prohibited:** Passing `?api_key=...` in the URL query string is **rejected/disallowed** because query strings leak into access logs and proxy histories.

### 1.2 Connection States
```
[TCP/TLS Connect]
   ├── Header Auth Valid ──► [AUTHENTICATED] (send {"op": "auth_ok", ...})
   ├── Header Auth Invalid ─► Reject HTTP 401/403 before upgrade
   └── No Header ──────────► [PENDING_AUTH (5s timer)]
                                ├── Valid "auth" frame ──► [AUTHENTICATED]
                                └── Timeout / Invalid ───► Close 4401 ("unauthorized")
```

### 1.3 Close Codes
| Code | Meaning | Action |
|---|---|---|
| `1000` | Normal shutdown | Client closed cleanly |
| `4401` | Authentication failed / missing / expired / revoked | Do not auto-reconnect without fixing credentials |
| `4403` | IP blocked or capability `events:read` missing | Check client permissions |
| `4408` | Heartbeat timeout (`pong` missed) | Safe reconnect with `after_seq` |
| `4429` | Too many concurrent WS connections or slow consumer queue overflow | Reconnect with backoff (`after_seq`) |

---

## 2. Heartbeat & Keepalive
- Server sends `{"op": "ping", "ts_utc": "..."}` every `heartbeat_interval_s` (default `20s`), or client may send `{"op": "ping", "id": "..."}` and receive `{"op": "pong", ...}`.
- If a client fails to respond within `heartbeat_timeout_s` (default `45s`), the server closes the socket with `4408`.

---

## 3. Client Control Protocol (Subscriptions)

### 3.1 Create Subscription (`subscribe`)
Client request:
```json
{
  "op": "subscribe",
  "request_id": "sub_01",
  "server_id": "prod_eu",
  "channels": ["positions", "orders", "deals", "account_risk"],
  "scope": {
    "groups": ["real\\eur\\*"],
    "logins": [1001, 1002],
    "symbols": ["EURUSD", "XAUUSD"]
  },
  "after_seq": 1040
}
```
- **Server-Side Permission Validation (Mandatory):**
  - Verify `server_id` is in `client.server_scopes`.
  - Verify `channels` match client capabilities (`positions:read`, `orders:read`, `deals:read`, `prices:read`, `servers:read`, `users:read`, `accounts:read`).
  - Client-supplied `scope.groups`, `scope.logins`, and `scope.symbols` are **intersected** with the client's server-side `permissions.json` allowlists and deny lists. Requesting an unauthorized `server_id` or zero-intersection scope returns an `error` frame (`FORBIDDEN_SCOPE`) — never silent full access!
  - If `scope` is omitted, defaults to **all resources authorized for that client** on `server_id`.

Server acknowledgment:
```json
{
  "op": "subscribed",
  "request_id": "sub_01",
  "subscription_id": "s_9f8a2b",
  "server_id": "prod_eu",
  "channels": ["positions", "orders", "deals", "account_risk"],
  "effective_after_seq": 1040,
  "gap_detected": false
}
```

### 3.2 Remove Subscription (`unsubscribe`)
```json
{
  "op": "unsubscribe",
  "request_id": "unsub_01",
  "subscription_id": "s_9f8a2b"
}
```
Response: `{"op": "unsubscribed", "request_id": "unsub_01", "subscription_id": "s_9f8a2b"}`.

### 3.3 Rejected Commands (V1.0 Read-Only Enforcement)
Any unrecognized `op` or any trading/write command (`open_trade`, `close_position`, `modify_order`, `balance`, etc.) returns:
```json
{
  "op": "error",
  "request_id": "...",
  "code": "READ_ONLY_MODE",
  "message": "Operation not permitted in V1.0 read-only gateway."
}
```

---

## 4. Event Types & SDK Sink Mapping

| Channel | `event_type` | Verified SDK Sink Callback | Distinction / Notes |
|---|---|---|---|
| `server` | `server.connected`, `server.disconnected` | `Subscribe` (`OnConnect`, `OnDisconnect`) + worker state | Server-level scope |
| `positions` | `position.opened`, `position.updated`, `position.closed` | `PositionSubscribe` (`OnPositionAdd`, `OnPositionUpdate`, `OnPositionDelete`) | Partial closes appear as `position.updated` (reduced volume) paired with a `deal.executed` (`MTDeal`) |
| `orders` | `order.added`, `order.updated`, `order.removed` | `OrderSubscribe` (`OnOrderAdd`, `OnOrderUpdate`, `OnOrderDelete`) | Live pending/active order changes |
| `deals` | `deal.executed`, `deal.updated`, `deal.deleted`, `balance.adjusted` | `DealSubscribe` (`OnDealAdd`, `OnDealUpdate`, `OnDealDelete`) | Distinguishes trade deals vs balance/credit actions (`MTDeal.Action`) |
| `users` | `user.added`, `user.updated`, `user.deleted`, `user.login`, `user.logout` | `UserSubscribe` (`OnUserAdd`, `OnUserUpdate`, `OnUserDelete`, `OnUserLogin`, `OnUserLogout`) | Triggers group permission cache refresh on group change |
| `account_risk` | `account.margin_call_enter`, `account.margin_call_leave`, `account.stop_out_enter`, `account.stop_out_leave` | `UserAccountSubscribe` (`OnAccountMarginCallEnter`, `OnAccountMarginCallLeave`, `OnAccountStopOutEnter`, `OnAccountStopOutLeave`) | Callback parameters require live server verification (`OPEN_DECISIONS.md` OD-15) |
| `groups` | `group.added`, `group.updated`, `group.deleted` | `GroupSubscribe` (`OnGroupAdd`, `OnGroupUpdate`, `OnGroupDelete`) | Group-level events |
| `symbols` | `symbol.added`, `symbol.updated`, `symbol.deleted` | `SymbolSubscribe` (`OnSymbolAdd`, `OnSymbolUpdate`, `OnSymbolDelete`) | Symbol-level events |
| `ticks` | `price.tick`, `price.tick_stat` | `TickSubscribe` (`OnTick`, `OnTickStat`) | High-frequency; `seq = null` (or ephemeral), not persisted to WAL |

---

## 5. Event Delivery Envelope Schema

```json
{
  "op": "event",
  "event_id": "evt_01J...",
  "server_id": "prod_eu",
  "seq": 1041,
  "ts_utc": "2026-12-08T00:01:02.123456Z",
  "channel": "positions",
  "event_type": "position.updated",
  "subscription_id": "s_9f8a2b",
  "scope": {
    "login": 1065,
    "group": "real\\eur\\standard",
    "symbol": "EURUSD"
  },
  "data": {
    "position_ticket": 5510293,
    "login": 1065,
    "symbol": "EURUSD",
    "action": "BUY",
    "volume": 1.0,
    "price_open": 1.08420,
    "price_current": 1.08510,
    "profit": 90.00
  }
}
```

---

## 6. Per-Event Authorization Re-Validation (Zero Leakage Guarantee)

Before pushing **any** event onto a client's WebSocket send queue:
1. Check `client.status == "active"` and `now < client.expires_at`. If revoked/disabled/expired -> immediately terminate WebSocket with `4401`.
2. Re-fetch current `ClientPrincipal` permissions (versioned in-memory cache updated atomically on any `permissions.json` edit).
3. Resolve the event's `server_id`, `login`, `group`, and `symbol`:
   - If `user` changed group on MT5 (e.g., moved into an unauthorized group), the updated `group` is checked immediately; delivery stops at once.
   - If a deal/position/order lacks a `group` field on the native struct, look up `login -> group` from the gateway's synchronized user-group map (never fail-open; if unknown, deny/drop for scoped clients!).

---

## 7. Reliability, Reconnection, Duplicates & Backpressure

- **Delivery Guarantee:** **At-least-once** for non-tick events within retention; best-effort latest-state for high-frequency `price.tick`.
- **Reconnection & Recovery:** Client stores the highest `(server_id, seq)` processed and passes `after_seq` on reconnect. The server replays retained events from `data/event_recovery/<server_id>/` (re-validating current permissions on every replayed event!) before switching seamlessly to live tailing.
- **Gap Detection:** If `after_seq < earliest_available_seq`, server sends `gap_detected: true` (and an advisory `event_gap` notice) so the client knows to refresh authoritative state via REST (`GET /positions`, `GET /deals`).
- **Duplicate Handling:** Every non-tick event carries a globally unique `event_id` and monotonic per-server `seq`. Clients deduplicate by `(server_id, seq)` or `event_id` after reconnects.
- **Backpressure & Slow Consumers:**
  - Each WebSocket connection has a bounded outbound queue (e.g., `max_queue = 2000` messages).
  - For `ticks` channel: coalesce per `(server_id, symbol)` or drop oldest tick frames first if queue reaches 70% capacity.
  - If non-tick queue fills 100%, close the slow consumer socket with `4429` (`slow_consumer`) so one stalled client never blocks MT5 workers or other subscribers.

