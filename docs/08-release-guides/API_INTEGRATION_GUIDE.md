# API & WebSocket Integration Guide — MT5 Manager Gateway V1.0

## 1. Authentication & Security Rules
- Supply `Authorization: Bearer mt5gw_live_<id>_<secret>` or `X-API-Key: mt5gw_live_<id>_<secret>` on all operational requests.
- Only `/api/v1/health` is unauthenticated (`200 OK`).
- REST V1.0 is strictly read-only (`GET` only across all `39` `/api/v1/*` endpoints). Any `POST`/`PUT`/`PATCH`/`DELETE` returns `404`/`405`.
- Pagination defaults to `limit=100` (maximum `limit=1000`, `500` on event polling) and `offset=0`. Historical date queries accept unlimited UTC ISO-8601 windows unless `max_history_window_days` is explicitly configured in `application.json`.

---

## 2. REST Endpoint Groups (`/api/v1/`)
- **Health & Self:** `GET /health`, `GET /health/ready`, `GET /client/me`
- **Servers:** `GET /servers`, `GET /servers/{server_id}`, `GET /servers/{server_id}/status`
- **Users & Accounts:** `GET /servers/{server_id}/users`, `/users/logins`, `/users/{login}`, `/accounts`, `/accounts/{login}`
- **Groups:** `GET /servers/{server_id}/groups`, `/groups/{group_name}`
- **Positions & Orders:** `/positions`, `/positions/{ticket}`, `/accounts/{login}/positions`, `/orders`, `/orders/{ticket}`, `/orders/history`, `/accounts/{login}/orders`
- **Deals:** `/servers/{server_id}/deals`, `/deals/{ticket}`, `/accounts/{login}/deals`
- **Symbols & Prices:** `/symbols`, `/symbols/{symbol}`, `/prices/{symbol}`, `/prices/{symbol}/stat`, `/prices/{symbol}/book`, `/prices/bars`, `/prices/ticks/history`
- **Reports:** `/reports/account-summary`, `/reports/group-summary`, `/reports/pnl`, `/reports/volume`, `/reports/daily`, `/reports/exposure`, `/reports/summary`
- **Events Polling:** `GET /events/poll`, `GET /servers/{server_id}/events/poll`

---

## 3. Standard Envelopes & Error Codes
- **Success:** `{"status": "ok", "request_id": "req_...", "timestamp_utc": "...", "data": ..., "pagination": {...}|null}`
- **Error:** `{"status": "error", "request_id": "req_...", "timestamp_utc": "...", "error": {"code": "...", "message": "...", "details": {}, "mt5_retcode": null}}`
  - `401 UNAUTHORIZED` — Missing, malformed, expired, disabled, or revoked key.
  - `403 FORBIDDEN_SCOPE` / `LICENSE_INVALID` — IP outside allowlist, missing capability, unauthorized `server_id`/`group`/`login`/`symbol`, or degraded license mode.
  - `404 NOT_FOUND` — Unknown server, user, ticket, or symbol.
  - `422 VALIDATION_ERROR` / `400` — Invalid `server_id`, bad date range (`to_utc < from_utc`), invalid `sort_by`, bad pagination.
  - `429 RATE_LIMITED` — IP or client rate limit exceeded.
  - `502 MT5_SDK_ERROR` / `503 SERVER_UNAVAILABLE` — MT5 server disconnected or native SDK error.

---

## 4. WebSocket Real-Time Stream (`/ws/v1/events`)
1. **Authentication:** Pass `Authorization: Bearer ...` or `X-API-Key: ...` in upgrade headers (or send `{"op": "auth", "api_key": "..."}` within 5 seconds). **Never pass `?api_key=` or `?token=` in the URL** (closed immediately with `4401`).
2. **Subscribe Control Frame:**
   ```json
   {
     "op": "subscribe",
     "request_id": "sub_1",
     "server_id": "srv_1",
     "channels": ["server", "ticks", "book"],
     "scope": {"groups": ["real\\eur\\*"], "logins": [1001], "symbols": ["EURUSD"]},
     "after_seq": 0
   }
   ```
   - Verified V1.0 channels (`server`, `ticks`, `book`) are active by default. Experimental `OD-15` channels (`positions`, `orders`, `deals`, `users`, `account_risk`, `groups`, `symbols`) return `UNVERIFIED_CHANNEL_DISABLED` while `enable_unverified_experimental_sinks=false`.
   - Write operations (`open_trade`, etc.) return `READ_ONLY_MODE`.
   - Unauthorized `scope` filters return `FORBIDDEN_SCOPE`.
3. **Close Codes:** `4401` Unauthorized/revoked, `4408` Heartbeat timeout, `4429` Max WS connections exceeded or slow-consumer queue overflow.

