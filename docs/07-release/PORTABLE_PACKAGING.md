# Portable Packaging Specification — MT5 Manager Gateway

**Package Name:** `MT5ManagerGateway_Portable.zip`  
**Target Platform:** Windows x64 (`win_amd64`) — Desktop & Windows Server (exact minimum versions per `OPEN_DECISIONS.md` OD-08)  
**Distribution Policy:** Portable ZIP only for V1.0 (no MSI/EXE traditional installer).

---

## 1. Native SDK & Runtime Dependencies (Verified)

From local inspection of `mt5manager 5.0.5735` (`cp314-cp314-win_amd64`):
- **Native DLL / Extension Files Required:**
  - `MT5Manager/_core.cp314-win_amd64.pyd` (3.17 MB) — imports `ADVAPI32.dll`, `KERNEL32.dll`, `python314.dll`
  - `MT5Manager/MT5APIManager64.dll` (6.90 MB) — imports `ADVAPI32.dll`, `CRYPT32.dll`, `IPHLPAPI.DLL`, `KERNEL32.dll`, `OLEAUT32.dll`, `SHELL32.dll`, `USER32.dll`, `WS2_32.dll`, `ole32.dll`
  - `MT5Manager/__init__.py` — invokes `InitializeManagerAPIPath(module_path=module_dir, work_path=script_dir)`
  - *(Note: `_core.cp314-win_amd64.pdb` [8.33 MB] and `_core.pyi` [1.09 MB] may be stripped from release builds after verifying stacktrace/packaging needs.)*
- **Python Dependencies:** `numpy>=1.7` (required by `mt5manager`), `fastapi`, `uvicorn`, `pydantic`, `pydantic-settings`, `cryptography`, `argon2-cffi`, `mcp` (pinned via `requirements.lock` / hashes).

---

## 2. Packaging Strategy Options (`OPEN_DECISIONS.md` OD-13)

| Option | Mechanism | Pros | Cons |
|---|---|---|---|
| **Option A (Recommended)** | **Windows Embeddable Python 3.14 x64 + site-packages + thin native/PowerShell launcher** | Zero PyInstaller temp-dir unpacking; deterministic `MT5APIManager64.dll` path resolution; lower AV false-positive rate; fast startup; clean worker subprocess spawning (`python.exe -m ...`) | Exposes `.pyc`/source unless compiled to `.pyc` or Cythonized |
| **Option B** | **PyInstaller `--onedir`** | Single `.exe` entrypoint | Must configure `--add-binary` for `MT5APIManager64.dll`; multiprocessing/subprocess worker spawning requires `freeze_support()` and careful `sys.executable` handling |
| **Option C** | **Nuitka Standalone** | Native C compilation of Python code | Longer build times; requires verifying `MT5Manager` + `numpy` + `pydantic` compatibility on Python 3.14 |

---

## 3. Contents of `MT5ManagerGateway_Portable.zip`

```text
MT5ManagerGateway/
├── MT5ManagerGateway.exe / start_gateway.bat / stop_gateway.bat
├── service_helper.ps1 (or NSSM/WinSW optional Windows service helper)
├── application/                    # Runtime + pinned packages + MT5Manager native DLL/PYD + Admin UI assets
├── config/                         # Default sanitized template JSONs (no secrets, no pre-activated license)
├── secure/                         # Empty (created/protected on first run)
├── data/                           # Empty (per-server mt5_api dirs & event_recovery created at runtime)
├── logs/                           # Empty
├── certificates/                   # Empty or first-run generated local TLS cert
├── backups/                        # Empty
└── documentation/                  # README, Admin & Activation Guide, OpenAPI spec, THIRD_PARTY_NOTICES.md, SBOM
```

---

## 4. Lifecycle, Upgrade & Clean-Machine Validation

1. **Startup & Shutdown:**
   - `start_gateway.bat` / launcher resolves `GATEWAY_HOME` from its own directory (never relies on user's current working directory), verifies `.lock` PID file to prevent double launch, starts Gateway Core + Server Workers, and logs the local Admin Panel URL (`http(s)://127.0.0.1:<port>/admin`).
   - `stop_gateway.bat` signals graceful shutdown (unsubscribe sinks, `Disconnect()` all MT5 sessions, flush WAL/logs).
2. **Optional Windows Service Helper:**
   - Helper script allows optional registration as a Windows Service; clearly documents DPAPI `LocalMachine` + service-account NTFS ACL requirements (`DATA_STORAGE_ARCHITECTURE.md`).
3. **In-Place Upgrade Strategy:**
   - Customer runs backup export (or automated backup), stops gateway, replaces `application/` and `documentation/` from the new ZIP while preserving `config/`, `secure/`, `data/`, `certificates/`, and `backups/`. Startup automatically runs `MigrationRunner` on `schema_version`.
4. **Clean-Machine Validation Checklist:**
   - Test on fresh Windows 10/11 x64 and Windows Server 2019/2022 x64 VMs with **no pre-installed Python, Visual Studio, or external databases**.
   - Verify `MT5Manager` native DLL loads cleanly (check whether Microsoft Visual C++ Redistributable 2015-2022 x64 is required on bare Windows Server).
5. **Legal & Third-Party Compliance (`OD-09`):**
   - Although `mt5manager 5.0.5735` wheel metadata lists `MIT`, `MT5APIManager64.dll` is MetaQuotes proprietary software; **verify MetaQuotes broker/commercial redistribution terms before commercial shipping**.
   - Bundle `THIRD_PARTY_NOTICES.md` and CycloneDX/SPDX SBOM inside `documentation/`.

