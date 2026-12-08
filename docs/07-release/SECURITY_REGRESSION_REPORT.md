# Security Regression Report — MT5 Manager Gateway V1.0 (`RC3`)

**Date:** 2026-12-08  
**Command Executed:** `ruff check application tests scripts; pip check; python -m compileall -q application tests scripts; python -m pytest -v`  
**Automated Result:** **38/38 pytest tests PASSED in 55.02s** (`ruff=0`, `pip check=0`, `compileall=0`).

---

## 1. Interface & Authorization Regression Coverage

| Security Domain | Controls Tested | Result | Verification Evidence |
|---|---|---|---|
| **REST Read-Only & Auth/AuthZ** | Missing key `401`, invalid/revoked key `401`, rotation grace dual-key, wrong server/group/login/symbol `403`, deny precedence over allow, `pii_access` (`full` default per OD-11 / explicit `none`/`masked`), IP allowlists, right-to-left XFF trusted-proxy check, rate limit `429`, pagination `1..1000`, `POST/PUT/PATCH/DELETE` rejection | **PASS** | `test_rest_comprehensive.py`, `test_security.py`, `test_api_and_isolation.py`, `test_security_and_readonly_audit.py` |
| **WebSocket Security & Isolation** | Query-string `?api_key=` close `4401`, unauthorized `server`/`group`/`login`/`symbol` `FORBIDDEN_SCOPE`, experimental `OD-15` channels `UNVERIFIED_CHANNEL_DISABLED`, active permission/interface revocation (`4403`/`4401`), WAL `after_seq` replay parity with subscription filters, slow-consumer `4429`, `max_ws_connections` `4429`, write ops `READ_ONLY_MODE` | **PASS** | `test_websocket_security_and_experimental_gate`, `test_websocket_attacks_scope_replay_and_connection_caps`, `test_websocket_dynamic_scope_and_interface_revocation_during_active_conn` |
| **MCP `stdio` Isolation** | `stdio` transport only; 21 tools with `readOnlyHint=True`/`destructiveHint=False`; unknown/write tools raise `ToolError`; identical central service authZ (`FORBIDDEN_SCOPE`) | **PASS** | `test_mcp_read_only_tools_and_isolation`, `test_mcp_zero_write_tools_and_unknown_tool_blocked` |
| **Admin Panel Security** | Argon2id (`>=12` chars), TOTP MFA, 5-attempt lockout, per-IP login rate limit, `HttpOnly`/`SameSite=Strict`/`Path=/admin`/`Secure` cookies, CSRF token enforcement, localhost-only default bind (`403` remote), CSP/security headers, masked MT5 secrets | **PASS** | `test_admin_auth_lockout_and_csrf`, `test_admin_panel_loopback_csrf_and_secret_masking`, `test_backup_zip_slip_and_admin_security_headers` |
| **Internal Interfaces & Zero Write Surface** | `CentralGatewayService` public methods & `ALLOWED_READ_ONLY_OPERATIONS` audit; `MT5ReadOnlyAdapter.dispatch` rejects `DealerSend`/`UserPasswordChange`; AST scan finds zero banned write/eval/exec/pickle calls; one-time `ipc_token` consumption | **PASS** | `test_strict_readonly_boundary_across_all_layers`, `test_multi_worker_crash_restart_isolation_and_ipc_security`, AST check |
| **Secret Leakage Audit** | JSONL `audit`/`app`/`conn` logs, diagnostics JSON, backup ZIPs, API error responses scanned for MT5 passwords, API tokens, TOTP secrets, admin passwords, backup passphrases, private keys, and DPAPI plaintext | **PASS** | `test_secret_leakage_scan_across_logs_errors_and_diagnostics`, `test_audit_logger_scrubs_secrets`, `test_backup_export_and_restore_never_leaks_plaintext_secrets` |

---

## 2. File-System & Windows Security Audit

| Control | Outcome | Details & Limitations |
|---|---|---|
| Hardened NTFS ACLs on `secure\`, `certificates\`, `config\`, `backups\`, `logs\`, `data\`, `admin_key.pem` | **PASS** | `.NET GetAccessControl()` & `icacls` confirmed `AreAccessRulesProtected=True` (inheritance disabled) and zero `BUILTIN\Users`, `Everyone`, or `Authenticated Users` ACEs; child files inherit owner/admin/SYSTEM-only ACEs cleanly (`test_windows_ntfs_acls_inheritance_and_atomic_write_permissions`, `verify_rc3.py`). |
| Symlink / Reparse-point refusal | **PASS (Mocked)** | `atomic_write_bytes`, `AtomicJsonStore.read_model`, and `BackupManager.restore_backup` reject `.is_symlink()` targets cleanly (verified via `monkeypatch` on `Path.is_symlink`). |
| Backup Zip Slip & traversal guard | **PASS** | Crafted `../../outside_pwned.txt` inside ZIP & manifest rejected (`ValidationError`); `../` filenames rejected (`test_backup_zip_slip_and_admin_security_headers`). |
| Non-elevated customer local user execution test | **NOT TESTED** | Host `Get-LocalUser` confirmed only `Administrator` is enabled; executing under a separate non-admin local service account remains **NOT TESTED** externally. |

