# Administration Guide — MT5 Manager Gateway V1.0

## 1. Accessing the Local Admin Panel
- Open `https://127.0.0.1:8443/admin` in a local browser on the gateway host.
- Remote admin access is **disabled by default**. To enable remote administration, set `admin_allow_remote: true`, populate `admin_ip_allowlist`, and provide a trusted TLS certificate in `config/application.json`.
- Sign in with your bootstrapped administrator username, password (Argon2id), and 6-digit TOTP code (if enabled).

## 2. Configuring MT5 Manager Servers
- Navigate to **MT5 Servers** and provide:
  - `server_id` (`^[a-z0-9][a-z0-9_-]{1,31}$`)
  - `address` (`host:port`), `manager_login`, and manager password (encrypted immediately via Windows DPAPI into `secure/protected_secrets.dat`).
  - `pump_mode` (`0` for direct stateless `*Request` queries; include `PUMP_MODE_SYMBOLS` to enable live `TickSubscribe`).
- Passwords are always masked (`********`) and never returned by APIs or logs.

## 3. Managing API Clients & Scopes
- Create API clients under **API Clients** (`mt5gw_live_<id>_<secret>` plaintext key displayed **once**).
- Rotate keys via `/admin/api/clients/{client_id}/rotate` (supports dual active keys during grace window).
- Configure per-server scopes under **Permissions**:
  - `allowed_groups`, `denied_groups`, `allowed_logins`, `denied_logins`, `allowed_symbols`, `capabilities`, `interfaces` (`rest`, `websocket`, `mcp`).
  - Explicit deny rules always override allow rules.

## 4. Offline Perpetual Licensing & Transfer
- **Perpetual License:** Valid Ed25519-signed licenses have no ordinary expiration date, bind softly to the host Windows `MachineGuid`, and allow up to **2 activations**.
- **Degraded Mode:** If no valid license is activated, the gateway operates in **read-only degraded mode** capped at **1 MT5 server**.
- **Offline Transfer:** Under **License**, click **Deactivate for Offline Transfer** (`POST /admin/api/license/deactivate`) to remove the local license and generate a SHA-256 checksummed deactivation receipt.

## 5. Backups & Diagnostics
- Use **Backup & Diagnostics** to export SHA-256 verified config ZIP archives under `backups/`. Secrets are omitted by default unless wrapped with an explicit >=12-character AES-256-GCM passphrase.
- Run `diagnose_gateway.bat` at any time to inspect Python runtime, `MT5Manager` DLL loading, DPAPI vault, `MachineGuid`, and license state.

