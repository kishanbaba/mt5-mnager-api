# Final Controlled-Pilot Readiness Report — MT5 Manager Gateway V1.0

**Audit Completion Date:** 2026-12-08  
**Evaluated Release Candidate:** `dist\MT5ManagerGateway_Portable_RC3.zip` (`40,970,957` bytes)  
**Preserved Historical Artifacts (`dist\SHA256SUMS.txt`):**
- `MT5ManagerGateway_Portable_RC1.zip` (`5a0e915de831c918794e6939e303f768649fd63e7de8d3746c818dccee9de96e`) — preserved unchanged
- `MT5ManagerGateway_Portable_RC2.zip` (`184844c855ebdf7367ad3de8e0e211221b4680df726d2fdc8748505c1919c9f9`) — preserved unchanged
- **`MT5ManagerGateway_Portable_RC3.zip` (`f853d6d9186ac1cade23b3e5080fca94fd36406b4b10ecdb3e557e3247d9451d`)** — **recommended candidate for controlled pilot**

---

## 1. Final Release Decision (4 Independent Statuses)

| Gate Dimension | Independent Status | Summary Basis |
|---|---|---|
| **1. Technical Completeness** | **PASS (V1.0 Read-Only Complete)** | All V1.0 features implemented cleanly: 39 `GET`-only REST endpoints, `/ws/v1/events` + 100k/24h WAL, 21 read-only MCP `stdio` tools, 11-section HTTPS Admin Panel, isolated multi-server subprocess workers (`ManagerAPI`), DPAPI vault, offline Ed25519 perpetual licensing (`OD-06` `0`-connection degraded mode), guided `setup`, and `verify_compatibility.ps1`. Unverified `OD-15` event callbacks safely disabled behind feature gates. |
| **2. Security Validation** | **PASS (With 4 RC2 Defects Remediated in RC3)** | External owner signing key (`e9f8ed17738750fd`) verified completely outside repo & ZIP; fixed `AUD-01` (deactivated license ID replay block), `AUD-02` (`backups/`/`logs/`/`data/` NTFS ACLs + symlink guards), `AUD-03` (active WS interface revocation `4403`), and `AUD-04` (`passphrase`/`private_key` audit scrubbing). **`38/38` pytest checks + `ruff=0` + `pip check=0` + `compileall=0` + AST banned-symbol scan clean.** |
| **3. External Compatibility & Live MT5 Validation** | **PARTIAL** | **PASS** on Windows Server 2019 x64 + live owner test MT5 server (`ManagerAPI` connect, reconnect, groups, symbols, users, accounts, positions, orders, deals, exposure, summary). **NOT TESTED** on Windows 10 x64, Windows 11 x64, Server 2022/2025 VMs, non-admin local user service account, or 2nd distinct live MT5 host. **BLOCKED** on live trade/margin-call `OD-15` callbacks. |
| **4. Legal & Commercial Readiness** | **PENDING (Controlled Pilot Only — NOT GA)** | Zero MetaQuotes binaries ship in RC3 (`install_mt5_sdk.bat` customer-supplied workflow active). `OD-09` legal clearance (written MetaQuotes DLL redistribution permission or explicit owner sign-off on customer-supplied SDK shipping) remains pending; zero real customer licenses issued. |

---

## 2. Explicit Scope Separation Checklist

- **What is Verified (`PASS`):** `38/38` automated tests; live single-host `ManagerAPI` worker subprocess; full owner-key license lifecycle (ephemeral test license sign/verify/tamper/revoke/transfer/degraded mode); REST 39 endpoints; WS auth/replay/revocation/backpressure; MCP 21 `stdio` tools; Admin TOTP/CSRF/headers; NTFS DACLs on 6 sensitive dirs + `admin_key.pem`; Zip Slip guard; clean RC3 20-step extraction test.
- **What is Only Code-Reviewed / Simulated:** Disk-full `ENOSPC` interrupted write & `.is_symlink()` refusal (tested via `monkeypatch`); upgrade preservation of existing data folders (`UPGRADE_AND_MIGRATION_GUIDE.md` procedure); optional Windows Service wrapper (`NSSM`/`WinSW`) deployment.
- **What Remains Untested (`NOT TESTED`):** Clean VM runs on Windows 10 x64, Windows 11 x64, Windows Server 2022, Windows Server 2025; non-elevated standard Windows local user runtime test (host has only `Administrator` enabled); simultaneous live connection to 2 distinct physical/virtual MT5 servers (`MT5_TEST_SERVER_2`).
- **What Requires MetaQuotes Written Permission:** Bundling `MT5APIManager64.dll` directly inside customer distribution ZIPs (`OD-09`).
- **What Requires Owner Approval:** (1) Selecting permanent `OD-09` distribution policy vs obtaining MetaQuotes permission; (2) Authorizing pilot/commercial license issuance via external key `C:\Users\Administrator\.mt5_gateway_owner_keys\ed25519_production_private.pem`; (3) Signing off GA after external VM + dual-host checks.
- **What Prevents Controlled Pilot:** **None technically** — RC3 is safe for a controlled pilot on **Windows Server 2019 x64 (or pilot VM running `verify_compatibility.bat`) using customer-supplied `MT5Manager` (`OD-09`) and verified read-only polling/streams**, provided pilot conditions are followed.
- **What Prevents General Availability (GA):** (1) Clean VM testing on Windows 10 x64, Windows 11 x64, Server 2022, Server 2025; (2) Dual distinct live MT5 server host verification (`OD-14`); (3) Written MetaQuotes `OD-09` resolution; (4) Owner key backup verification & commercial sign-off.

---

## 3. Formal Recommendation

> **RECOMMENDATION: `PILOT READY WITH CONDITIONS`**
>
> Release **`dist\MT5ManagerGateway_Portable_RC3.zip`** strictly for **Controlled Pilot Deployment** under these mandatory conditions:
> 1. Pilot customers use their own MetaQuotes-authorized `MT5Manager` package installed via `install_mt5_sdk.bat` (`OD-09` — no DLL redistribution by vendor until written clearance).
> 2. Pilot customer runs `verify_compatibility.bat` and `diagnose_gateway.bat` on the target Windows host before provisioning pilot API traffic (especially if running Windows 10/11 or Server 2022/2025).
> 3. Real-time trading/order/deal WebSocket sinks remain disabled (`enable_unverified_experimental_sinks=false`) until live `OD-15` staging traffic validates callback signatures; use REST polling / direct REST queries for order & deal reporting.
> 4. Owner creates an encrypted offline backup of `C:\Users\Administrator\.mt5_gateway_owner_keys\ed25519_production_private.pem` (`PRODUCTION_KEY_BACKUP_AND_RECOVERY.md`) before issuing any pilot license.

