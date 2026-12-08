# Controlled Pilot Installation & Recovery Checklist (`RC3`)

**Target Candidate:** `dist\MT5ManagerGateway_Portable_RC3.zip` (`SHA-256: f853d6d9186ac1cade23b3e5080fca94fd36406b4b10ecdb3e557e3247d9451d`)  
**Clean Isolation Run Date:** 2026-12-08 (`Windows-2019Server-10.0.17763-SP0`, `PATH=C:\Windows\System32;C:\Windows`, `PYTHONNOUSERSITE=1`)  
**Note:** Ephemeral test license ONLY (`lic_pilot_ephemeral` inside temp folder deleted on teardown). Zero real credentials stored or emitted.

---

## 1. 20-Step Clean-Machine Pilot Execution Record (`verify_rc3.py`)

| Step | Check | Command / Path | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| 1 | Extract RC3 ZIP | `zipfile.ZipFile('dist/MT5ManagerGateway_Portable_RC3.zip').extractall(tmp)` | Clean portable folder tree created | Extracted 2,775+ files cleanly (`40,970,957` bytes archive) | **PASS** |
| 2 | Run diagnostics (pre-SDK) | `diagnose_gateway.bat` | Exits `2`, `degraded_mode=true`, `max_mt5_servers=0`, NTFS ACLs hardened | Exited `2`; `degraded_mode=True`, `max_mt5_servers=0`; all 6 dirs (`secure`, `certificates`, `config`, `backups`, `logs`, `data`) had zero `Users`/`Everyone` ACEs | **PASS** |
| 3 | Install customer-supplied MT5 SDK | `install_mt5_sdk.bat` | Installs `MT5Manager` from `vendor\mt5_sdk\MT5Manager` into `application\site-packages` | Exit `0` | **PASS** |
| 4 | Verify `MT5Manager` loading | `diagnose_gateway.bat` | Exits `0`, `mt5manager_loaded=true` | Exit `0`, `mt5manager_loaded=True` | **PASS** |
| 5–7 | Guided setup (`admin`, TOTP, API client) | `python.exe -m mt5_gateway setup --non-interactive --admin-user admin --client-id pilot_cli` | Exit `0`, prints TOTP secret & `mt5gw_live_pilot_cli_` token | Exit `0`, `TOTP_SAVED=True`, opaque token printed | **PASS** |
| 8–9 | Configure MT5 server + fine-grained client/scopes | `upsert_server` (`test_live_mt5_host_read_only_checklist_and_reconnect`) + `set_client_permissions` (`verify_rc3.py`) | DPAPI password stored encrypted; `srv_pilot` scoped, `real\vip` denied | Passed cleanly | **PASS** |
| 10 | Activate test license (`verify-license`) | `python.exe -m mt5_gateway verify-license --file <ephemeral_test.lic>` | Exits `0`, Ed25519 signature verified, `perpetual=True` | Exited `0`, `valid=True` | **PASS** |
| 11–12 | Start ASGI runtime & REST health check | `create_fastapi_app` lifespan + `GET /api/v1/health` & `/health/ready` | `200 OK` | `200 OK` | **PASS** |
| 13 | Verify Admin UI & TLS cert | `ensure_local_admin_tls_cert` + `GET /admin` | `admin_cert.pem` & restricted `admin_key.pem`, `200 OK` | `cert_p` & `key_p` created, `GET /admin` `200 OK` | **PASS** |
| 14 | Verify MCP `stdio` tools | `build_mcp_server().list_tools()` | `21` read-only tools returned | Returned `21` tools cleanly | **PASS** |
| 15 | Verify WebSocket auth & stream | `websocket_connect("/ws/v1/events")` | Receives `{"op": "auth_ok"}` | `auth_ok` received | **PASS** |
| 16 | Verify cross-server authorization denial | `GET /api/v1/servers/srv_forbidden/events/poll` | `403 FORBIDDEN_SCOPE` | Returned `403` | **PASS** |
| 17–18 | Stop/restart runtime & verify persistence | Reload fresh `build_gateway_runtime()` | Valid license & configs persist | `rt2.license_verifier.get_status()['valid'] is True` | **PASS** |
| 19 | Verify backup export & restore | `export_backup('admin')` -> `restore_backup('admin', bname)` | Integrity verified & restored | `'config/clients.json'` restored cleanly | **PASS** |
| 20 | Verify degraded-mode transition | `deactivate_for_transfer()` | `degraded_mode=True`, `max_mt5_servers=0` | `degraded_mode=True`, `max_mt5_servers=0`, deactivated ID blocked from reactivation | **PASS** |

---

## 2. Operational Recovery Audit Matrix (Section 9)

| Operational Scenario | Verification Status | Evidence / Limitation |
|---|---|---|
| Clean startup & shutdown (`serve` / `stop_gateway.bat` / lifespan) | **PASS** | `start`/`stop` tested across `TestClient` lifespan & `WorkerSupervisor` |
| Worker crash recovery (`os._exit(137)`) | **PASS** | `test_multi_worker_crash_restart_isolation_and_ipc_security` (sibling `srv_b` uninterrupted while `srv_a` auto-restarted) |
| MT5 disconnection & reconnection (`reconnect_server`) | **PASS** | `test_live_mt5_host_read_only_checklist_and_reconnect` reconnected cleanly against owner `.env` server |
| Configuration backup & restore + secret preservation | **PASS** | `test_backup_export_and_restore_never_leaks_plaintext_secrets` (AES-256-GCM DPAPI vault roundtrip) + `verify_rc3.py` |
| License & secret preservation during upgrade | **PASS (Code-Reviewed + Reload Verified)** | `build_portable_zip.ps1` / `UPGRADE_AND_MIGRATION_GUIDE.md` preserve `config\`, `secure\`, `data\`, `certificates\`, `backups\`; fresh runtime reload preserves license & secrets (`verify_rc3.py`) |
| Audit-log rotation (`max_bytes`) | **PASS** | `test_operational_disk_full_symlink_rotation_and_port_conflict` |
| Event journal crash-tail recovery & retention | **PASS** | `test_event_wal_truncates_partial_crash_tail`, `test_event_wal_enforces_24h_ttl_and_max_events_cap`, `test_storage_bak2_fallback_and_wal_segment_pruning` |
| Corrupted config recovery (`.bak1` -> `.bak2`) | **PASS** | Fails closed if no valid backup; never restores permissive empty defaults |
| Interrupted atomic writes / disk-full (`ENOSPC`) | **PASS (Simulated)** | Simulated via `os.replace` raising `ENOSPC`; original intact + `.tmp.*` removed |
| Port conflict behavior | **PASS** | Exclusive bind raises `OSError` cleanly without touching configs/secrets |
| Windows Service wrapper deployment | **NOT TESTED** | Gateway runs interactively via `start_gateway.bat`; Windows Service (`NSSM`/`WinSW` + `LocalMachine` DPAPI) documented but not tested natively |

