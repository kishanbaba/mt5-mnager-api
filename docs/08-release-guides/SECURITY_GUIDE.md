# Security Guide — MT5 Manager Gateway V1.0

1. **Genuine V1.0 Read-Only Boundary:** No trade execution, order modification, balance/credit mutation, or MT5 user/config write endpoints exist in REST (`GET` only), WebSocket, MCP, Admin Panel, or Worker IPC (`ALLOWED_READ_ONLY_OPERATIONS`).
2. **Credential & Secret Protection:** MT5 passwords and Admin TOTP secrets are encrypted with Windows DPAPI (`CryptProtectData`) inside `secure/protected_secrets.dat` and passed to worker subprocesses via `stdin` pipe only (never `argv` or `env`).
3. **API Key Security:** Tokens use `mt5gw_live_<id>_<secret>` format and are stored solely as Argon2id hashes (`config/clients.json`). Query-string WebSocket keys (`?api_key=`) are rejected (`4401`).
4. **Centralized Isolation:** `AuthorizationService` enforces `server_id -> allowed_groups / denied_groups / allowed_logins / denied_logins / allowed_symbols / capabilities` identically across REST, WebSocket (including per-event re-validation), WAL replay, and MCP.
5. **Network Hardening:** Local Admin Panel defaults to `https://127.0.0.1:8443` with `HttpOnly`, `SameSite=Strict`, `Secure` cookies and CSRF tokens. `X-Forwarded-For` is ignored unless the peer IP belongs to `trusted_proxies`.
6. **Audit Trail & Scrubbing:** `logs/security/audit_*.jsonl` records auth attempts, scope denials, and admin mutations while redacting passwords, bearer tokens, and `mt5gw_*` strings.

