# External Windows Compatibility Matrix — MT5 Manager Gateway V1.0 (`RC3`)

**Audit Date:** 2026-12-08  
**Compatibility Harness:** `scripts\verify_compatibility.ps1` + bundled `verify_compatibility.bat`

| Platform | Verification Status | Evidence & Executed Checks | Notes |
|---|---|---|---|
| **Windows Server 2019 x64** (`Windows-2019Server-10.0.17763-SP0`) | **PASS (Tested)** | Portable extraction (`RC3`), embedded Python `3.14.4` startup, `MT5APIManager64.dll` load (`mt5manager 5.0.5735`), `vcruntime140.dll`/`vcruntime140_1.dll`/`msvcp140.dll`, DPAPI, NTFS ACL inspection, TLS cert generation, REST `/health`, Admin UI `/admin`, MCP (`21` tools), SDK install (`install_mt5_sdk.bat`), full gateway lifecycle & 20-step clean pilot (`verify_rc3.py`). | Only OS present in current test host environment. |
| **Windows 10 x64** | **NOT TESTED** | External clean VM unavailable in current host environment. | Run `verify_compatibility.bat` on clean Win 10 x64 VM before GA. |
| **Windows 11 x64** | **NOT TESTED** | External clean VM unavailable in current host environment. | Run `verify_compatibility.bat` on clean Win 11 x64 VM before GA. |
| **Windows Server 2022 x64** | **NOT TESTED** | External clean VM unavailable in current host environment. | Run `verify_compatibility.bat` on clean Server 2022 VM before GA. |
| **Windows Server 2025 x64** | **NOT TESTED** | External clean VM unavailable in current host environment. | Run `verify_compatibility.bat` on clean Server 2025 VM before GA. |

## VC++ Redistributable Prerequisite
- Embedded Python `3.14.4-embed-amd64` bundles `vcruntime140.dll` and `vcruntime140_1.dll`, and `numpy.libs` bundles `msvcp140-*.dll`.
- Customer machines should still install **Microsoft Visual C++ Redistributable 2015–2022 (x64)** (`vc_redist.x64.exe`) prior to production rollout.

