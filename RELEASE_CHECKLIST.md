# V1.0 Release & Controlled Pilot Checklist — MT5 Manager Gateway (`RC3`)

| # | Release Gate / Acceptance Condition | Status | Verification Evidence |
|---|---|---|---|
| 1 | Strict V1.0 Read-Only Security Boundary | **PASS** | Zero write verbs, tools, WS ops, worker RPCs, or banned AST SDK calls (`38/38` pytest) |
| 2 | Production Ed25519 Key Isolation & Verification | **PASS** | Owner private key external with restricted ACLs; zero keys in repo/git/RC1/RC2/RC3; pubkey `e9f8ed17738750fd` matched |
| 3 | Complete License Lifecycle & Transfer (`OD-04`..`OD-07`) | **PASS** | Tested with owner key (ephemeral test `.lic`): perpetual, 2-activation max, deactivated ID replay block, tampered receipt block, `max_mt5_servers=0` degraded mode |
| 4 | Authorization, WebSocket Isolation, MCP & Admin Security | **PASS** | Cross-tenant/server/group/login/symbol isolation, dynamic WS `4403` revocation, WAL replay parity, TOTP/CSRF/headers |
| 5 | File-System NTFS ACLs, Backups & Operational Recovery | **PASS** | `.NET GetAccessControl` confirmed 6 dirs + `admin_key.pem` protected; disk-full `ENOSPC`, symlink refusal, `.bak2` recovery |
| 6 | Clean-Machine 20-Step Controlled Pilot (`RC3`) | **PASS (Server 2019)** | `verify_rc3.py` passed all 20 steps cleanly on isolated extracted `MT5ManagerGateway_Portable_RC3.zip` |
| 7 | Non-Elevated Local User Account Test | **NOT TESTED** | Host has only `Administrator` enabled; external pilot/VM under dedicated non-admin service account pending |
| 8 | Multi-OS Compatibility (`Win 10`, `Win 11`, `Server 2022/2025`) | **NOT TESTED** | Windows Server 2019 x64 **PASS**; external VMs require running `verify_compatibility.bat` |
| 9 | Dual Distinct Live MT5 Server Hosts (`OD-14`) | **NOT TESTED** | Live 1 host + mock dual workers **PASS**; `MT5_TEST_SERVER_2` not configured |
| 10 | Live Order/Deal/Margin Call Event Capture (`OD-15`) | **BLOCKED** | Experimental channels remain safely disabled (`enable_unverified_experimental_sinks=false`) |
| 11 | MetaQuotes Commercial DLL Redistribution Clearance (`OD-09`) | **PENDING (Legal Gate)** | No MetaQuotes DLLs bundled in RC1/RC2/RC3; customer-supplied `install_mt5_sdk.bat` workflow active |
| 12 | Owner Backup Verification & Pilot/GA Sign-Off | **PENDING (Owner Action)** | Complete `PRODUCTION_KEY_BACKUP_AND_RECOVERY.md` backup test before issuing pilot licenses; **Do NOT declare GA yet** |
