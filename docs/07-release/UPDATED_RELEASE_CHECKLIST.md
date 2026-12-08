# Updated Release Checklist — MT5 Manager Gateway V1.0 RC1

| # | Release Gate / Acceptance Item | Status | Evidence |
|---|---|---|---|
| 1 | Strict V1.0 Read-Only Security Boundary | **PASS** | `test_strict_readonly_boundary_across_all_layers`, AST `AST_BANNED_HITS=[]`, all 39 REST `GET`-only |
| 2 | Core Services, REST (39 endpoints) & MCP (`stdio`, 21 tools) | **PASS** | `test_rest_comprehensive.py`, `test_api_and_isolation.py`, isolated portable MCP check |
| 3 | Security Audit (25-point checklist) | **PASS** | `docs/07-release/SECURITY_AUDIT_REPORT.md`; all High/Medium findings fixed & retested |
| 4 | Critical Decision Compliance (`OD-02`, `OD-06`, `OD-11`, `OD-12`, `OD-13`) | **PASS** | 0-connection degraded mode, unmasked default PII, deny-first RBAC verified |
| 5 | Worker Isolation, Crash Recovery & IPC Security (`OD-14`) | **PASS (1 host + mock dual)** | `test_worker_and_storage_resilience.py` & `test_live_worker_smoke.py`; 2nd physical host external |
| 6 | File Storage, DPAPI Vault, WAL & Backup Zip Slip Guard | **PASS** | `test_storage.py` + `test_backup_zip_slip_and_admin_security_headers` + `.bak2` recovery |
| 7 | Code Quality (`ruff`, `pip check`, `compileall`, `pytest`) | **PASS** | `ruff=0`, `pip=0`, `compile=0`, `pytest=29/29 passed` |
| 8 | Portable RC1 Build & Clean Extraction Test | **PASS (Server 2019)** | `dist\MT5ManagerGateway_Portable_RC1.zip` verified (`SHA256SUMS.txt`); clean isolation test passed |
| 9 | Production Ed25519 Release Keypair Replacement | **OPEN (Owner Action)** | Replace `_DEFAULT_PLACEHOLDER_PUBKEY` in `application/mt5_gateway/app_runtime.py` |
| 10 | Legal Permission for MetaQuotes DLL (`OD-09`) | **OPEN (External Legal)** | Customer-supplied `install_mt5_sdk.bat` active; DLL omitted from RC1 ZIP |
| 11 | Multi-OS Windows VM Matrix (`Win 10`, `Win 11`, `Server 2022/2025`) | **NOT TESTED (External)** | Tested on Windows Server 2019 x64 only |
| 12 | Dual Distinct Live MT5 Server Benchmark (`OD-14`) & Live Order/Deal Capture (`OD-15`) | **NOT TESTED / BLOCKED** | Unverified OD-15 callbacks remain disabled (`enable_unverified_experimental_sinks=false`) |

