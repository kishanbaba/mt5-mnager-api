# Installation, Startup & Shutdown Guide — MT5 Manager Gateway V1.0

## 1. Platform Support & Prerequisites
- **Tested Environment:** Windows Server 2019 x64 (`Windows-2019Server-10.0.17763-SP0`, Python `3.14.4`, `mt5manager 5.0.5735`) — **PASS**.
- **Target Desktop / Server VMs (Run `verify_compatibility.bat` before production):**
  - Windows 10 x64 — *NOT TESTED externally*
  - Windows 11 x64 — *NOT TESTED externally*
  - Windows Server 2022 / 2025 x64 — *NOT TESTED externally*
- **Bundled Python Runtime:** Embedded Python `3.14.4` (Windows amd64) is included under `application\python\`. System Python is not required (`PYTHONNOUSERSITE=1` isolates embedded packages).
- **Native Runtime Dependency:** Embedded Python includes `vcruntime140.dll` and `vcruntime140_1.dll`. Customer hosts must also have **Microsoft Visual C++ Redistributable 2015–2022 (x64)** (`vc_redist.x64.exe`) installed for MetaQuotes `MT5APIManager64.dll` and C-extension CRT compatibility.
- **External Database:** Zero external databases required.

---

## 2. Clean Extraction & Customer SDK Setup (`OD-09`)
Because MetaQuotes written commercial redistribution permission for `MT5APIManager64.dll` is not bundled inside the portable package:

1. Extract `MT5ManagerGateway_Portable_RC2.zip` to a dedicated folder such as `C:\MT5ManagerGateway`.
2. Run initial diagnostics:
   ```bat
   diagnose_gateway.bat
   ```
   Before installing the SDK, exit code `2` with `"mt5manager_installed": false` is expected. Record the displayed `machine_guid` if requesting an offline license.
3. Place your authorized MetaQuotes `MT5Manager` package (`mt5manager-5.0.5735-cp314-cp314-win_amd64.whl` or extracted `MT5Manager/` folder containing `__init__.py`, `_core.cp314-win_amd64.pyd`, and `MT5APIManager64.dll`) into `vendor\mt5_sdk\`.
4. Run the offline SDK installer:
   ```bat
   install_mt5_sdk.bat
   ```
5. Re-run `diagnose_gateway.bat` and confirm exit code `0` (`"mt5manager_installed": true`, `"mt5manager_loaded": true`), plus run `verify_compatibility.bat` to validate host compatibility (`DPAPI`, `TLS`, `REST`, `MCP`).

---

## 3. First-Run Configuration (`setup_gateway.bat`)
Run the guided setup wizard:
```bat
setup_gateway.bat
```
Or configure step-by-step:
1. **Bootstrap Administrator (`bootstrap_admin.bat admin`):** Password must be at least `12` characters; save the RFC 6238 TOTP secret / `otpauth://` URI.
2. **Activate Offline License (`mt5-gateway verify-license --file <path>`):** Applies Ed25519 signature + Windows `MachineGuid` verification. Without a valid license, the gateway enters **read-only degraded mode** with `0` new MT5 connections permitted (`OD-06`).
3. **Configure MT5 Servers, API Clients & Scopes:** Either via `setup_gateway.bat` prompts or inside the local HTTPS Admin Panel (`https://127.0.0.1:8443/admin`). Use `application\python\python.exe -m mt5_gateway --home . verify-connectivity --server-id <id>` to test read-only `ManagerAPI` connectivity.

---

## 4. Operational Startup, Shutdown & Monitoring
- **Start:**
  ```bat
  start_gateway.bat
  ```
  - **REST & WebSocket API:** `http://127.0.0.1:8000` (configure HTTPS TLS cert in `config\application.json` for non-loopback hosts).
  - **Local Admin Panel:** `https://127.0.0.1:8443/admin` (auto-generates self-signed localhost TLS cert in `certificates\` with restricted NTFS ACLs).
- **Shutdown:**
  Run `stop_gateway.bat` (or press `CTRL+C` in the console window). All worker subprocesses execute `*Unsubscribe(...)`, call `ManagerAPI.Disconnect()`, flush WAL segments, and exit cleanly.
- **Health & Monitoring Probes:**
  - Unauthenticated liveness probe: `GET /api/v1/health` -> `{"status":"ok","data":{"gateway_status":"up","mode":"read_only"}}`
  - Authenticated readiness probe: `GET /api/v1/health/ready` (`servers:read` required) -> reports `ready`, `license_valid`, `degraded_mode`, `authorized_servers_connected`, `authorized_servers_total`.
  - Log tailing & worker counters: **Dashboard**, **Connection Status**, **Security Logs**, and **App Logs** tabs in `/admin`, plus JSONL files under `logs\application\`, `logs\security\`, and `logs\connection\`.
