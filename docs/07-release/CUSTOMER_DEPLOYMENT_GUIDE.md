# Customer Deployment Guide — MT5 Manager Gateway V1.0 RC2

Follow this 10-step controlled deployment workflow to deploy `MT5ManagerGateway_Portable_RC2.zip`.

| Step | Action | Command / UI Location | Clear Error Handling & Remediation |
|---|---|---|---|
| **1. Extract Portable ZIP** | Verify SHA-256 against `SHA256SUMS.txt` and extract `MT5ManagerGateway_Portable_RC2.zip` to e.g. `C:\MT5ManagerGateway` | PowerShell `Get-FileHash` + `Expand-Archive` | Checksum mismatch -> Abort & re-download artifact. |
| **2. Run Diagnostics** | Run `diagnose_gateway.bat` | `diagnose_gateway.bat` | Exit `2` (`mt5manager_installed: false`) is expected before Step 3; copy `machine_guid` for licensing. |
| **3. Install Customer MT5 SDK (`OD-09`)** | Place authorized MetaQuotes `mt5manager-5.0.5735-cp314-cp314-win_amd64.whl` (or `MT5Manager\`) into `vendor\mt5_sdk\`, then install | `install_mt5_sdk.bat` then `diagnose_gateway.bat` | `[ERROR] No MT5Manager package found` -> Verify folder path `vendor\mt5_sdk\MT5Manager\__init__.py`; DLL load error -> install VC++ Redistributable 2015–2022 x64 and run `verify_compatibility.bat`. |
| **4. Create Local Admin Credentials** | Bootstrap local admin + TOTP (`>=12` chars) | `setup_gateway.bat` or `bootstrap_admin.bat admin` | `< 12` chars -> Rejected cleanly (`Admin password must be at least 12 characters`). |
| **5. Activate Offline License** | Activate signed `license.lic` bound to host `MachineGuid` | `setup_gateway.bat` or `verify-license --file <path>` | Signature/binding error (`LICENSE_INVALID`) -> Gateway remains in **read-only degraded mode (`0` new MT5 connections)** until valid `.lic` is installed. |
| **6. Configure MT5 Servers** | Add server `server_id`, `host:port`, `manager_login`, password (DPAPI encrypted) | `setup_gateway.bat` or Admin Panel (`https://127.0.0.1:8443/admin`) -> **MT5 Servers** | Invalid `server_id` format or degraded license -> Clear HTTP `422` / `403 LICENSE_INVALID` returned; password never stored plaintext. |
| **7. Configure API Clients** | Create client token (`mt5gw_live_<id>_<secret>`) & IP allowlist | `setup_gateway.bat` or Admin Panel -> **API Clients** | Save displayed token once; invalid CIDR/client ID rejected immediately (`422`). |
| **8. Configure Authorization Scopes** | Assign `server_scopes`, `allowed_groups`, `denied_groups`, `allowed_logins`, `denied_logins`, `allowed_symbols`, capabilities | Admin Panel -> **Permissions** | Empty allowlists fail closed (`403 FORBIDDEN_SCOPE`); explicit deny rules override allow rules. |
| **9. Verify Connectivity** | Test direct read-only `ManagerAPI` login cleanly | `application\python\python.exe -m mt5_gateway --home . verify-connectivity --server-id <id>` | Non-zero exit prints exact `MT5Manager.LastError()` code/message (`MT_RET_ERR_NETWORK`, bad credentials, or missing DPAPI secret). |
| **10. Start Gateway & Verify APIs** | Launch gateway and verify `/api/v1/health` & `/api/v1/health/ready` | `start_gateway.bat` | Verify `"license_valid": true`, `"authorized_servers_connected": >= 1`; use `stop_gateway.bat` for graceful shutdown. |

