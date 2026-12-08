# MT5 Manager Gateway — Project Status

**Current Stage:** Master Task 5 Complete (`RC4` Built with Admin System Inspector & Safe Diagnostics; **PILOT READY WITH CONDITIONS**, NOT GA)  
**Coding Authorization:** Authorized by Owner (Master Execution Order, Master Tasks 2, 3, 4 & 5)  
**Scope Boundary:** Strictly **Read-Only V1.0** (No trading or financial write operations; V2.0 deferred)

## Verified Release Candidates & Checksums (`dist\SHA256SUMS.txt`)
- **`RC4` (Current Pilot Candidate with System Inspector):** `dist\MT5ManagerGateway_Portable_RC4.zip` (`40,995,133` bytes, SHA-256 `5c9ee19bd52058efd7a2e27a1765e2ab14a993fa995cd1a7fab52bb9ab6049f4`)
- **`RC3` (Preserved Unchanged):** `dist\MT5ManagerGateway_Portable_RC3.zip` (`40,970,957` bytes, SHA-256 `f853d6d9186ac1cade23b3e5080fca94fd36406b4b10ecdb3e557e3247d9451d`)
- **`RC2` (Preserved Unchanged):** `dist\MT5ManagerGateway_Portable_RC2.zip` (`40,970,797` bytes, SHA-256 `184844c855ebdf7367ad3de8e0e211221b4680df726d2fdc8748505c1919c9f9`)
- **`RC1` (Preserved Unchanged):** `dist\MT5ManagerGateway_Portable_RC1.zip` (`40,956,232` bytes, SHA-256 `5a0e915de831c918794e6939e303f768649fd63e7de8d3746c818dccee9de96e`)

## Independent Audit Status Summary
- **Technical & Security Verification:** **`40/40` pytest tests PASS** (including `tests/test_system_inspector.py`), `ruff=0`, `pip check=0`, `compileall=0`, AST scan clean. Fixed 4 defects found during RC2 independent audit (`AUD-01`..`AUD-04`). See [SYSTEM_INSPECTOR_GUIDE.md](docs/08-release-guides/SYSTEM_INSPECTOR_GUIDE.md).
- **Live & External Coverage:** Live owner test server read-only `ManagerAPI` ops & reconnect verified (`PASS`); Windows Server 2019 x64 isolated 20-step pilot verified (`PASS`). Windows 10/11/2022/2025 VMs, non-admin service account, and 2nd distinct MT5 host remain **NOT TESTED**; `OD-15` trade/margin callbacks remain **BLOCKED** & gated off.
- **Legal Gate (`OD-09`):** Remains pending written MetaQuotes permission or explicit owner sign-off on customer-supplied SDK distribution model.

## Independent Audit Evidence Suite (`docs/07-release/`)
- [FINAL_PILOT_READINESS_REPORT.md](docs/07-release/FINAL_PILOT_READINESS_REPORT.md)
- [INDEPENDENT_RC2_AUDIT_REPORT.md](docs/07-release/INDEPENDENT_RC2_AUDIT_REPORT.md)
- [CONTROLLED_PILOT_CHECKLIST.md](docs/07-release/CONTROLLED_PILOT_CHECKLIST.md)
- [PRODUCTION_KEY_BACKUP_AND_RECOVERY.md](docs/07-release/PRODUCTION_KEY_BACKUP_AND_RECOVERY.md)
- [LICENSE_LIFECYCLE_TEST_REPORT.md](docs/07-release/LICENSE_LIFECYCLE_TEST_REPORT.md)
- [SECURITY_REGRESSION_REPORT.md](docs/07-release/SECURITY_REGRESSION_REPORT.md)
- [WINDOWS_COMPATIBILITY_MATRIX.md](docs/07-release/WINDOWS_COMPATIBILITY_MATRIX.md)
- [MT5_LIVE_VALIDATION_REPORT.md](docs/07-release/MT5_LIVE_VALIDATION_REPORT.md)
