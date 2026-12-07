# Security Architecture — MT5 Manager Gateway

**Document Status:** Security Architecture Specification (Planning Phase)  
**Compliance Target:** Commercial-grade broker/fintech deployment, zero V1.0 write surface, strict multi-tenant & multi-server data isolation.

---

## 1. Threat Model & Trust Boundaries

| Asset / Boundary | Threat | Mitigation |
|---|---|---|
| **MT5 Manager Credentials** | Credential theft via API, logs, config export, process cmdline, or disk read | Stored encrypted via Windows DPAPI (`CryptProtectData`); passed via stdin/IPC only; scrubbed from all logs/responses/exports. |
| **API Client Keys** | Brute force, DB/file leak, replay over plaintext | High-entropy random keys (256-bit); stored only as Argon2id/HMAC hashes; TLS required for non-loopback traffic. |
| **Cross-Customer Data** | Client A requests Client B's `login`, `group`, `ticket`, or subscribes to Client B's WS events | Server-side central `AuthorizationService` validates every request and re-validates every event before delivery. |
| **V1.0 Read-Only Boundary** | Trading or financial mutation via hidden endpoints, WS commands, or MCP prompt injection | Zero write routes/tools/worker RPC handlers compiled/registered in V1.0; strict schema validation. |
| **Admin Panel** | Unauthorized remote access to `/admin` | Bound to `127.0.0.1` by default; explicit opt-in + TLS + strong auth + IP allowlist required for remote admin. |

---

## 2. API Client Authentication & Key Management

### 2.1 Token Format (Proposed Default — OD-01)
- Proposed format: `mt5gw_v1_<client_short_id>_<32_byte_urlsafe_secret>`
- Accepted headers: `Authorization: Bearer <token>` (primary) or `X-API-Key: <token>`.
- Plaintext secret is displayed **exactly once** at client creation/rotation in the local Admin Panel, then discarded.
- Storage in `config/clients.json`:
  - `client_id`, `name`, `status` (`active` | `disabled` | `revoked`), `created_at`, `expires_at`
  - `key_prefix` (for lookup & audit logs, e.g., `mt5gw_v1_c04a`), `key_hash` (Argon2id or HMAC-SHA256 with DPAPI-protected server pepper; Argon2id verified in-process via `argon2-cffi` with short-TTL in-memory LRU verification cache keyed by constant-time digest so high-QPS REST doesn't bottleneck on KDF)
  - `secondary_key_hash` + `secondary_expires_at` (optional grace-period rotation window)
  - `ip_allowlist` (CIDR list, e.g., `["10.0.0.0/24", "127.0.0.1/32"]`)
  - `rate_limit` (`requests_per_minute`, `burst`, `max_ws_connections`)

### 2.2 Constant-Time & Fail-Closed Behavior
* Missing, malformed, expired, disabled, or revoked keys immediately fail closed with HTTP `401 Unauthorized` (or WebSocket close code `4401`).
* IP allowlist check runs **before** or alongside key validation; IP allowlisting alone NEVER grants access without a valid API key.

---

## 3. Authorization & Customer Data Isolation Model (OD-02)

Every authenticated `ClientPrincipal` carries server-side resolved permissions from `config/permissions.json`:

```json
{
  "client_id": "cli_risk_desk_01",
  "interfaces": {
    "rest": true,
    "websocket": true,
    "mcp": true
  },
  "capabilities": [
    "servers:read",
    "users:read",
    "accounts:read",
    "groups:read",
    "positions:read",
    "orders:read",
    "deals:read",
    "symbols:read",
    "prices:read",
    "reports:read",
    "events:read"
  ],
  "server_scopes": {
    "prod_eu": {
      "allowed_groups": ["real\\eur\\*", "real\\vip\\*"],
      "denied_groups": ["real\\vip\\internal"],
      "allowed_logins": [],
      "denied_logins": [100001],
      "allowed_symbols": ["*"],
      "pii_access": "full"
    }
  }
}
```

### 3.1 Scope Resolution Rules (Deny-First, Fail-Closed)
1. **Server Check:** `server_id` must exist in `client.server_scopes`. Otherwise -> `403 Forbidden`.
2. **Capability Check:** Requested operation's capability (e.g., `deals:read`) must exist in `client.capabilities`.
3. **Login / Group Check (for account-scoped resources):**
   - Resolve target user's authoritative `group` from the MT5 server/cache (never trust client-supplied group alone!).
   - If `login in denied_logins` -> **DENY**.
   - If `group` matches `denied_groups` (using case-insensitive MT5 wildcard matching) -> **DENY**.
   - Client is authorized iff (`login in allowed_logins`) OR (`group` matches `allowed_groups`). Empty allowlists deny everything.
4. **Ticket / Order / Deal Authorization:**
   - When querying by `ticket` (`DealRequest(ticket)`, `OrderRequest(ticket)`, `PositionGetByTicket(ticket)`), the Central Service fetches the record, extracts `record.Login`, resolves that login's `group`, and verifies scope **before returning any field**. Unauthorized tickets return `403` or `404` consistently (recommend `403` when server is authorized or `404` to avoid ticket enumeration — finalize in REST spec).
5. **Real-Time Event Re-Validation:**
   - Permissions are cached in memory with version tags; whenever `permissions.json` or `clients.json` changes, or when `GroupSubscribe`/`UserSubscribe` notifies of a user's group change, active WebSocket connections immediately re-evaluate every outbound event against the updated scope.

---

## 4. V1.0 Read-Only Security Boundary

* **No Write Capabilities Exist in V1.0:** Even an internal configuration file cannot grant `trade:write` or `balance:write` in V1.0 because no V1.0 service, route, MCP tool, or worker command implements write logic.
* **Admin Panel Separation:** The Admin Panel (`127.0.0.1` by default) manages gateway configuration (servers, clients, permissions, license) — it does **not** expose MT5 trading terminals, balance deposits, or user creation on MT5 servers.

---

## 5. Network, Transport & Input Security

1. **TLS / HTTPS:** Mandatory for any non-loopback REST/WebSocket/MCP-HTTP binding. Local self-signed or enterprise PKI cert stored under `certificates/` with TLS 1.2+ minimum (TLS 1.3 preferred).
2. **Trusted Proxy Handling:** Only parse `X-Forwarded-For` / `X-Real-IP` when the immediate TCP peer is in an explicitly configured `trusted_proxies` CIDR list; otherwise use the raw socket peer IP for IP allowlisting and rate limiting.
3. **Request Limits:** Max JSON body size (e.g., 1 MB), strict query-string parameter bounds, Pydantic strict type validation, and date-range window caps (`max_days`).
4. **CORS:** Disabled by default for API routes; configurable explicit origin allowlist only when needed.
5. **Rate Limiting:** Per-client token bucket + per-IP unauthenticated burst limiter to mitigate brute force and heavy historical-query DoS against MT5 servers.
6. **Secret Scrubbing:** Custom logging filter redacts `password`, `api_key`, `Authorization`, `X-API-Key`, and `MT5Manager` connection passwords from all logs and error responses.

---

## 6. Local Administration Panel Security (OD-03)

* **Default Bind:** `127.0.0.1:<port>` (e.g., `8443` or `8080`). Remote binding (`0.0.0.0` or LAN IP) requires explicit `admin.allow_remote = true` + valid TLS cert + explicit `admin.ip_allowlist`.
* **Authentication:** Local gateway administrator account(s) stored in `config/admin_users.json` (Argon2id password hash, lockout after N failed attempts, optional TOTP MFA, HttpOnly + SameSite=Strict + Secure session cookie + CSRF token).
* **Bootstrap Flow:** First-run generates or prompts for initial admin password; never ships with hardcoded default credentials like `admin/admin`.
* **Credential View Policy:** Admin Panel displays masked server connection metadata (`server`, `login`, `*******`), allows updating password securely, and **never** echoes plaintext passwords back to the browser or to ordinary API clients.

---

## 7. Security Audit Trail

All security-relevant events write to append-only rotating JSONL audit logs (`logs/security/audit_YYYYMMDD.jsonl`):
- `auth.success`, `auth.failure`, `auth.rate_limited`, `auth.ip_blocked`
- `authz.denied` (includes `client_id`, `interface`, `action`, `server_id`, target `login`/`group`, reason)
- `admin.login`, `admin.server_created`, `admin.server_updated`, `admin.client_created`, `admin.client_revoked`, `admin.permissions_updated`, `admin.backup_exported`, `admin.backup_restored`
- `license.activated`, `license.validation_failed`
- `server.connected`, `server.disconnected`, `server.auth_failed`

