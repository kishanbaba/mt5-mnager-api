# MT5 Manager Gateway — Security Rules

## 1. Genuine V1.0 Read-Only Boundary
- V1.0 must **never** expose trading or financial write execution paths through REST, WebSocket, MCP, internal services, or the admin panel.
- Excluded operations include: market/pending order placement, position close/partial close/modify, SL/TP modification, deposits, withdrawals, credit adjustments, user creation/modification/password changes, and group/symbol configuration writes.
- Do not include "hidden" or disabled-only trading endpoints in V1.0 runtime builds.

## 2. Credential & Secret Protection
- MT5 Manager credentials (`login`, `password`, server connection secrets) must remain under local gateway administrator control only.
- Encrypt/protect secrets at rest using Windows OS-backed protection (DPAPI) with strict file ACLs.
- Never return, log, export, or expose MT5 credentials or API key plaintext via REST, WebSocket, MCP, error messages, logs, or unencrypted configuration exports.
- API keys must be generated with cryptographically secure randomness and stored only as salted/modern cryptographic hashes (e.g., Argon2id or HMAC-SHA256 with secret pepper — finalized per `OPEN_DECISIONS.md`).

## 3. Customer, Account, Group & Server Isolation
- Every API client is strictly scoped to explicitly assigned `server_id`s, `groups`, and/or `logins`.
- Never trust client-supplied `login`, `group`, or `server_id` parameters without server-side authorization validation.
- Re-validate client authorization **on every event delivery** (WebSocket and REST polling), not merely at subscription creation time.
- Revoked, expired, or deactivated clients must immediately lose access to REST, WebSocket streams, and MCP tools.

## 4. Network & Admin Panel Hardening
- Bind the local web administration panel to `127.0.0.1` by default. Remote administration must be disabled by default and require explicit HTTPS/TLS + strong admin auth + IP allowlist.
- Enforce HTTPS/TLS, IP allowlisting (as defense-in-depth, never a substitute for auth), rate limiting, request-size limits, and strict CORS policies.
- Audit-log all authentication attempts, authorization failures, admin configuration changes, client/permission mutations, and server lifecycle events without logging secrets.

