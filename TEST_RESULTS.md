# Test Results — MT5 Manager Gateway V1.0

**Environment:** Windows Server 2019 x64 (`Windows-2019Server-10.0.17763-SP0`, `64bit AMD64`), Python `3.14.4`, `mt5manager 5.0.5735`, `pytest 9.1.1`.

---

## 1. Automated Test Suite (`python -m pytest -v`)

| Test File | Test Case | Scope Verified | Status |
|---|---|---|---|
| `tests/test_storage.py` | `test_atomic_json_write_and_corruption_recovery` | SHA-256 atomic write, `.corrupt.*` quarantine, `.bak1` recovery | **PASS** |
| `tests/test_storage.py` | `test_dpapi_secret_vault_roundtrip` | Windows DPAPI `CryptProtectData` / `CryptUnprotectData`, ciphertext check | **PASS** |
| `tests/test_storage.py` | `test_audit_logger_scrubs_secrets` | Redaction of `password`, `Bearer`, `mt5gw_*` in JSONL logs | **PASS** |
| `tests/test_storage.py` | `test_event_wal_truncates_partial_crash_tail` | Truncation of incomplete JSONL tail after simulated crash | **PASS** |
| `tests/test_storage.py` | `test_event_wal_enforces_24h_ttl_and_max_events_cap` | 24h TTL expiry + 100k-style bounded event retention | **PASS** |
| `tests/test_storage.py` | `test_backup_export_and_restore_never_leaks_plaintext_secrets` | AES-256-GCM passphrase-wrapped backup export & restore | **PASS** |
| `tests/test_security.py` | `test_ip_spoof_ignored_from_untrusted_peer` | `X-Forwarded-For` ignored unless immediate peer in `trusted_proxies` | **PASS** |
| `tests/test_security.py` | `test_deny_precedence_and_pii_masking` | Explicit deny precedence, IP allowlist block, PII redaction rules | **PASS** |
| `tests/test_security.py` | `test_event_revalidation_blocks_unauthorized_events` | Cross-server & denied-group filtering on event delivery | **PASS** |
| `tests/test_security.py` | `test_admin_auth_lockout_and_csrf` | Argon2id, DPAPI TOTP MFA verification, lockout after failures, CSRF check | **PASS** |
| `tests/test_security.py` | `test_offline_ed25519_license_perpetual_machineguid_transfer_and_degraded` | Ed25519 signature, perpetual validity, `MachineGuid` binding, max 2 activations, offline transfer receipt, degraded mode (max 1 server) | **PASS** |
| `tests/test_api_and_isolation.py` | `test_v1_readonly_route_and_worker_audit` | Static check: all `/api/v1` routes `GET`-only; zero write ops in `ALLOWED_READ_ONLY_OPERATIONS` | **PASS** |
| `tests/test_api_and_isolation.py` | `test_rest_isolation_and_reporting_separation` | `mt5gw_live_` Bearer + `X-API-Key`, cross-client/server/ticket isolation, unlimited date range, sorting, Exposure/Summary/Book, dual-key rotation, revocation | **PASS** |
| `tests/test_api_and_isolation.py` | `test_websocket_security_and_experimental_gate` | WS auth, `UNVERIFIED_CHANNEL_DISABLED` gate, `READ_ONLY_MODE` write rejection, `after_seq` replay | **PASS** |
| `tests/test_api_and_isolation.py` | `test_mcp_read_only_tools_and_isolation` | All 21 MCP tools `read_only_hint=True`, `destructive_hint=False`, `FORBIDDEN_SCOPE` isolation | **PASS** |
| `tests/test_api_and_isolation.py` | `test_admin_panel_loopback_csrf_and_secret_masking` | HTTPS cookie + CSRF, masked server passwords, remote IP blocked (`403`) | **PASS** |
| `tests/test_api_and_isolation.py` | `test_tick_throttling_and_admin_tls_cert_generation` | In-memory tick coalescing within throttle window + localhost self-signed cert generation | **PASS** |
| `tests/test_live_worker_smoke.py` | `test_live_worker_subprocess_read_only_smoke` | End-to-end DPAPI secret + subprocess IPC + live `ManagerAPI.Connect` + `list_groups` + `list_symbols` against owner test MT5 server | **PASS** |

---

## 2. Portable Package Clean-Folder Isolation Test

- **Package Tested:** `dist/MT5ManagerGateway_Portable.zip` (`40,952,234` bytes)
- **Isolation Condition:** Extracted to clean temp directory; `PATH` stripped of system Python; `PYTHONNOUSERSITE=1`.
- **Observed Results:**
  - `diagnose_gateway.bat` (before customer SDK): exited `2`, reported `"mt5manager_installed": false`, `"degraded_mode": true`, zero import errors.
  - `install_mt5_sdk.bat`: installed `MT5Manager` from `vendor\mt5_sdk\MT5Manager`.
  - `diagnose_gateway.bat` (after customer SDK): exited `0`, reported `"mt5manager_installed": true`, `"mt5manager_loaded": true`.
  - Isolated `build_mcp_server().list_tools()`: returned `21` tools cleanly under embedded Python `3.14.4`.

---

## 3. Blocked / External Tests (Not Marked Passed)

1. **OD-15 Live Trade/Order/Deal/Margin-Call Event Firing:** `OrderAdd/Update/Delete`, `DealAdd/Update/Delete`, `UserAccountSubscribe` margin-call callbacks, and minimal `DealSubscribe` pump flag remain **BLOCKED** pending live test-client trading/margin events on the test server.
2. **Clean Windows 10 / 11 Desktop VM Test (`OD-08`):** Verified on Windows Server 2019 x64; separate clean Windows 10/11 Desktop VM test remains external.
3. **Dual Distinct MT5 Server Hosts (`OD-14`):** Multi-worker crash isolation verified with 2 subprocesses against 1 test host; 2nd distinct MT5 host test remains external.

