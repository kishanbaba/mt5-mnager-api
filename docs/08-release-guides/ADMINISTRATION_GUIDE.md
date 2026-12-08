# Administration Guide — MT5 Manager Gateway V1.0

## 1. Local Administration Panel (`https://127.0.0.1:8443/admin`)
- Bound strictly to `127.0.0.1:8443` with TLS enabled by default (`admin_allow_remote: false`).
- Sign in with your bootstrapped administrator username, Argon2id password, and 6-digit TOTP code (5 failed logins trigger a 15-minute lockout + per-IP rate limit).
- All mutating Admin requests require CSRF headers (`X-CSRF-Token`) and `Path=/admin; HttpOnly; SameSite=Strict; Secure` session cookies.
- Exposes all **11 management sections**: Dashboard, MT5 Servers, Connection Status, API Clients, Permissions, Subscriptions & Events, License, Settings, Security Logs, App Logs, and Backup & Recovery.

---

## 2. Managing MT5 Manager Servers (`OD-09` & `OD-14`)
- Add or update servers under **MT5 Servers** (`server_id`, `address` `host:port`, `manager_login`, DPAPI-encrypted password, `pump_mode`, `tick_symbols`).
- Stored MT5 Manager passwords are encrypted with Windows DPAPI into `secure\protected_secrets.dat`, never appear in logs or exports unless passphrase-wrapped, and always display as `********`.
- Each enabled server runs in a dedicated OS worker subprocess with an isolated `data\servers\<server_id>\mt5_api\` directory and one-time-token loopback IPC.
- Use `POST /admin/api/servers/{server_id}/reconnect` (or CLI `verify-connectivity`) to restart/test a single server worker without affecting sibling servers.

---

## 3. API Clients & Deny-First Scopes (`OD-01`, `OD-02`, `OD-11`)
- Create clients under **API Clients**; the `mt5gw_live_<id>_<secret>` raw secret is displayed **once** and stored as an Argon2id hash.
- Rotate keys (`POST /admin/api/clients/{client_id}/rotate`) with a configurable dual-key grace period (`grace_hours`). Revoke immediately by setting status to `revoked`.
- Configure **Permissions** (`server_scopes`):
  - `allowed_groups`, `denied_groups`, `allowed_logins`, `denied_logins`, `allowed_symbols`, `capabilities`, `interfaces` (`rest`, `websocket`, `mcp`), `pii_access` (`full` default, `masked`, or `none`).
  - Explicit deny rules always override allow rules (`OD-02`). Default `pii_access="full"` provides unmasked client-authorized records (`OD-11`).

---

## 4. Offline Perpetual Licensing & Strict Degraded Mode (`OD-04`..`OD-07`)
- **Perpetual Validity:** Verified Ed25519-signed licenses never expire through ordinary passage of time (`perpetual: true`).
- **Degraded Mode (`OD-06`):** If a license is missing, invalid, corrupted, wrong-machine, or revoked, the gateway enters **read-only degraded mode**:
  - `max_mt5_servers = 0` and `allow_new_connections = false` — **zero** new MT5 server connections are permitted.
  - Existing health probes (`/api/v1/health`, `/api/v1/health/ready`), cached monitoring, recovery WAL polling (`/api/v1/events/poll`), and the local Admin Panel remain available read-only so you can diagnose or activate a valid license.
- **Offline Transfer (`OD-05`):** Click **Deactivate for Offline Transfer** (`POST /admin/api/license/deactivate`) to remove `config\license.lic`, mark the license deactivated on this host, and obtain a SHA-256 deactivation receipt for vendor re-issuance.

---

## 5. Backups, Log Rotation & Recovery
- **Backup Export:** Click **Export Config Backup** (`POST /admin/api/backup/export`). Secrets are omitted by default; enabling `include_secrets` requires an explicit >=12-character passphrase wrapping `protected_secrets.dat` via PBKDF2-SHA256 + AES-256-GCM.
- **Restore:** Validates `manifest.json` SHA-256 checksums, strict archive member allowlist (Zip Slip protection), and Pydantic config schemas in staging, takes an automatic `pre_restore` backup, then restores atomically.
- **Log Rotation:** JSONL logs (`logs\application\`, `logs\security\audit_*.jsonl`, `logs\connection\conn_*.jsonl`) rotate automatically at `10 MB` per file. Non-tick event WAL rotates at `10 MB` segments up to `100,000` events / `24h` retention (`data\event_recovery\`).
- **Crash/Corruption Recovery:** `AtomicJsonStore` quarantines corrupted configs as `.corrupt.<ts>` and restores `.bak1` -> `.bak2` automatically; `EventRecoveryWal` truncates partial crash-tail lines on startup.
