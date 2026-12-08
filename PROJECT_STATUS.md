# MT5 Manager Gateway — Project Status

**Current Stage:** V1.0 Release Candidate 2 (`RC2`) — Final Release Readiness & Commercial Delivery Preparation Complete  
**Coding Authorization:** Authorized by Owner (Master Execution Order, Master Task 2, Master Task 3)  
**Scope Boundary:** Strictly **Read-Only V1.0** (No trading or financial write operations; V2.0 deferred)

## Production & Commercial Readiness Summary
- **Production License Infrastructure:** External production Ed25519 signing keypair generated outside repo & ZIP (`e9f8ed17738750fd`), production public verification key embedded in `app_runtime.py`, offline owner `scripts/license_issuer.py` utility built, perpetual / 2-activation `MachineGuid` / manual offline transfer / `OD-06` zero-new-connection degraded mode verified. **Zero customer licenses issued.**
- **Customer First-Run & Operational Guides:** Guided `setup_gateway.bat` (`mt5-gateway setup`), `verify-license`, `verify-connectivity`, `verify_compatibility.bat`, Windows NTFS DACL hardening (`icacls`), and complete operational/upgrade/API/MCP/licensing documentation bundled in RC2.
- **Artifacts:**
  - Release Candidate 2: `dist\MT5ManagerGateway_Portable_RC2.zip` (`40,970,797` bytes, SHA-256 `184844c855ebdf7367ad3de8e0e211221b4680df726d2fdc8748505c1919c9f9`)
  - Rollback Candidate 1 (unchanged): `dist\MT5ManagerGateway_Portable_RC1.zip` (`40,956,232` bytes, SHA-256 `5a0e915de831c918794e6939e303f768649fd63e7de8d3746c818dccee9de96e`)
  - Checksums: `dist\SHA256SUMS.txt`
- **External / Pre-GA Gates Remaining (Do Not Declare GA Until Resolved):**
  1. Owner legal confirmation for `OD-09` (`MT5APIManager64.dll` customer-supplied workflow vs written redistribution permission).
  2. Clean VM runs of `verify_compatibility.bat` on Windows 10 x64, Windows 11 x64, Windows Server 2022, and Windows Server 2025 (**NOT TESTED** externally).
  3. Dual distinct live MT5 host benchmark (`OD-14`) and optional `OD-15` live trade/margin event capture.

## Audit & Readiness Documentation
- [FINAL_RELEASE_READINESS_REPORT.md](docs/07-release/FINAL_RELEASE_READINESS_REPORT.md)
- [LICENSE_GENERATION_GUIDE.md](docs/07-release/LICENSE_GENERATION_GUIDE.md)
- [CUSTOMER_DEPLOYMENT_GUIDE.md](docs/07-release/CUSTOMER_DEPLOYMENT_GUIDE.md)
- [SECURITY_AUDIT_REPORT.md](docs/07-release/SECURITY_AUDIT_REPORT.md)
- [FINAL_TEST_REPORT.md](docs/07-release/FINAL_TEST_REPORT.md)
- [REQUIREMENT_TRACEABILITY.md](docs/07-release/REQUIREMENT_TRACEABILITY.md)
