# Security Audit Report — MT5 Manager Gateway V1.0 RC1

**Audit Scope:** Full 25-point code, protocol, cryptography, authorization, storage, and packaging review against `MT5 Manager Gateway` (`application/mt5_gateway/`).  
**Environment:** Windows Server 2019 x64 (`Python 3.14.4`), `pytest 9.1.1`, `ruff 0.17.6`, `pip check`.  
**Outcome:** All Critical and High findings discovered during the audit were **FIXED and RETESTED cleanly**.

---

## 1. 25-Point Security Review Matrix

| # | Audit Control | Findings & Evidence | Severity | Status After Hardening |
|---|---|---|---|---|
| 1 | API key generation & storage | `secrets.token_urlsafe(32)` (`256-bit`), `mt5gw_live_<id>_<secret>`, Argon2id hash only | Low | **PASS** |
| 2 | Argon2id parameters | `PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)` (`64 MiB` memory-hard) | Info | **PASS** |
| 3 | Key rotation & grace periods | Secondary key hash + expiry UTC verified cleanly; instant revocation clears cache | Info | **PASS** |
| 4 | IP allowlist enforcement | CIDR match on `ipaddress.ip_network(..., strict=False)` before API client rate limit | Info | **PASS** |
| 5 | Trusted proxy configuration | **Defect Found:** `resolve_client_ip` took leftmost XFF hop (`[0]`), enabling spoofed `X-Forwarded-For: 127.0.0.1, <real_ip>` behind a trusted proxy. **Fix:** Walk right-to-left skipping `trusted_proxies`. | **High** | **FIXED & VERIFIED** |
| 6 | Authentication bypass possibilities | **Defect Found:** Missing `request.client` defaulted to `"127.0.0.1"`. **Fix:** Fail-closed to `"0.0.0.0"`. | **Medium** | **FIXED & VERIFIED** |
| 7 | Authorization bypass possibilities | **Defect Found:** Explicit `?group=` / `?logins=` / `?symbol=` parameter tampering was silently filtered instead of rejected with `403`; positions/orders/deals lacked symbol allowlist enforcement. **Fix:** Explicit scope & symbol enforcement (`central.py`). | **High** | **FIXED & VERIFIED** |
| 8 | WebSocket authentication | Query-string `?api_key=` / `?token=` closed `4401`; header auth + 5s auth frame enforced | Info | **PASS** |
| 9 | WebSocket cross-account leakage | **Defects Found:** Exact group match broke wildcards; WAL `after_seq` replay skipped subscription `scope` filter; unauthorized `groups`/`logins` accepted silently on `subscribe`; no `max_ws_connections` cap (`4429`). **Fix:** All 4 fixed in `websocket_v1.py` & `event_pipeline.py`. | **High** | **FIXED & VERIFIED** |
| 10 | MCP tool authorization | Shares `Authenticator` + `CentralGatewayService`; all 21 tools annotated `readOnlyHint=True`, `destructiveHint=False` | Info | **PASS** |
| 11 | MCP process isolation | Local `stdio` transport only; zero network HTTP MCP surface exposed | Info | **PASS** |
| 12 | Admin login & TOTP | Argon2id password (>=12 chars), no default password, RFC 6238 DPAPI TOTP, 5-attempt lockout, added per-IP login limiter | **Medium** | **HARDENED & VERIFIED** |
| 13 | CSRF protection | Constant-time `X-CSRF-Token` check via `secrets.compare_digest` on all mutating `/admin/api/*` endpoints | Info | **PASS** |
| 14 | Session expiration & cookies | **Hardened:** Added `Path=/admin`, `Max-Age=3600`, and bounded `_sessions` dict (`max=64`) alongside `HttpOnly`, `SameSite=Strict`, `Secure` | **Medium** | **HARDENED & VERIFIED** |
| 15 | TLS configuration | **Hardened:** Explicit `ssl.PROTOCOL_TLS_SERVER` and modern AEAD/ECDHE `ssl_ciphers` in Uvicorn config; loopback SAN self-signed cert 2048-bit RSA | **Medium** | **HARDENED & VERIFIED** |
| 16 | File permissions & vault scope | Windows DPAPI `CurrentUser` by default (configurable `LocalMachine` for services); OS `.lock` sidecars with `0o600` | Info | **PASS** |
| 17 | DPAPI secret protection | `CryptProtectData` / `CryptUnprotectData` (`CRYPTPROTECT_UI_FORBIDDEN`); plaintext never written to disk configs or backups | Info | **PASS** |
| 18 | Log secret leakage | `scrub_value` redacts `password`, `secret`, `api_key`, `token`, `authorization`, `otp`, `Bearer ...`, `mt5gw_*` in JSONL logs; `UserProfile` excludes `OTPSecret`/`PhonePassword` | Info | **PASS** |
| 19 | IPC auth & message validation | **Hardened:** One-time `ipc_auth_token` consumed (`mw.ipc_token = ""`) immediately after worker `hello` so token replay fails; malformed JSON IPC lines return structured `INVALID_IPC_FRAME` | **High** | **FIXED & VERIFIED** |
| 20 | Worker crash handling | Bounded exponential backoff + jitter reconnect; isolated crash does not affect sibling workers; pending futures fail cleanly with `503` | Info | **PASS** |
| 21 | Path traversal / arbitrary files | **Defect Found:** `BackupManager.restore_backup` lacked archive member whitelist / `..` resolution guard (`manifest.json` Zip Slip vector); `AdminService.list_recent_events` created WAL dirs for arbitrary `server_id`. **Fix:** Strict archive path allowlist + `SERVER_ID_RE` checks across REST/WS/Admin. | **High** | **FIXED & VERIFIED** |
| 22 | Configuration injection | Strict Pydantic v2 models (`ServerDefinition`, `ApplicationConfig`, `ClientPermissionPolicy`), `SERVER_ID_RE`, SHA-256 config envelopes | Info | **PASS** |
| 23 | Denial-of-service exposure | **Defect Found:** Invalid `Content-Length: abc` threw unhandled `ValueError` (`500`); `_last_tick_emit` unbounded dict. **Fix:** `400 VALIDATION_ERROR` on bad `Content-Length`, bounded caches, `64 MB` IPC cap, `2000` WS queue + `4429` slow-consumer eviction, WAL `100k`/`24h` bounds. | **Medium** | **FIXED & VERIFIED** |
| 24 | Rate limiting | Per-IP burst shield (`1200/min`, burst `120`) + per-client token bucket + admin login rate limit + WS connection cap | Info | **PASS** |
| 25 | Dependency vulnerabilities | Pinned runtime manifest (36 wheels); `pip check` passed with 0 broken dependencies; note no live NVD/OSV network scanner bundled (offline advisory check tracked) | Low / Info | **VERIFIED (Offline `pip check`)** |

---

## 2. Critical Decision Compliance Corrections

1. **OD-06 (Degraded Mode):** Removed unapproved `degraded_max_servers = 1` allowance. Invalid, missing, corrupted, wrong-machine, or revoked licenses set `max_mt5_servers = 0`, `allow_new_connections = False`, and block all new MT5 worker subprocess connections (`supervisor.py` & `licensing.py`) while keeping read-only monitoring and cached WAL recovery active.
2. **OD-11 (PII Visibility):** Confirmed default `ServerScopePolicy.pii_access = "full"` returns complete customer fields across REST/MCP/WS without automatic redaction unless restricted by an explicit client authorization policy.
3. **Strict V1.0 Read-Only Verification:** Static AST scan across all Python files under `application/` returned **`AST_BANNED_HITS = []`** (zero banned MT5 trade/write SDK symbols, `eval`, `exec`, or `pickle`); REST routes strictly `GET`-only (`39` routes); MCP tools strictly `read_only_hint=True` / `destructive_hint=False` (`21` tools); WebSocket rejects all unrecognized/write ops with `READ_ONLY_MODE`.

---

## 3. Retest Evidence

All fixes were verified by automated adversarial regression tests in [test_security_and_readonly_audit.py](file:///c:/Users/Administrator/Desktop/ManagerAPI/mt5-mnager-api/tests/test_security_and_readonly_audit.py), [test_rest_comprehensive.py](file:///c:/Users/Administrator/Desktop/ManagerAPI/mt5-mnager-api/tests/test_rest_comprehensive.py), and [test_worker_and_storage_resilience.py](file:///c:/Users/Administrator/Desktop/ManagerAPI/mt5-mnager-api/tests/test_worker_and_storage_resilience.py) (`29/29 pytest tests PASS`, `ruff check` 0 errors, `pip check` 0 errors).

