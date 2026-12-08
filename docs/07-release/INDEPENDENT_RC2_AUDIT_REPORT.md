# Independent Release Audit Report — MT5 Manager Gateway V1.0 (RC2 -> RC3)

**Audit Date:** 2026-12-08  
**Audit Environment:** `Windows-2019Server-10.0.17763-SP0` (64-bit AMD64), Python `3.14.4`, `mt5manager 5.0.5735`, `pytest 9.1.1`, `ruff 0.17.6`.  
**Artifacts Evaluated:**
- `dist\MT5ManagerGateway_Portable_RC1.zip` — Preserved unchanged (`5a0e915de831c918794e6939e303f768649fd63e7de8d3746c818dccee9de96e`)
- `dist\MT5ManagerGateway_Portable_RC2.zip` — Evaluated candidate, preserved unchanged (`184844c855ebdf7367ad3de8e0e211221b4680df726d2fdc8748505c1919c9f9`)
- `dist\MT5ManagerGateway_Portable_RC3.zip` — Remediated release candidate built after fixing 4 RC2 defects (`f853d6d9186ac1cade23b3e5080fca94fd36406b4b10ecdb3e557e3247d9451d`)

---

## 1. Defects Discovered During RC2 Independent Audit (Triggering RC3 Build)

| ID | Severity | Area | RC2 Defect Description | Minimum Fix Applied for RC3 | Retest Status |
|---|---|---|---|---|---|
| **AUD-01** | **CRITICAL** | Licensing (`security/licensing.py`, `scripts/license_issuer.py`) | `OfflineLicenseVerifier.activate()` removed `doc.payload.license_id` from `deactivated_license_ids`, enabling re-activation of a deactivated/transferred license on the old machine (`OD-05` bypass). Also `license_issuer.py sign` allowed duplicate `--machine-guid` args. | Removed `deact.remove(...)` so deactivated IDs remain permanently invalid on the old host; rejected duplicate `--machine-guid` values in `license_issuer.py`. | **PASS** (`test_owner_key_full_license_lifecycle_and_degraded_mode`) |
| **AUD-02** | **HIGH** | Windows NTFS ACLs & Symlinks (`core/paths.py`, `atomic_json.py`, `backup.py`) | `GatewayPaths.apply_ntfs_acls()` hardened `secure\`, `certificates\`, and `config\`, but left `backups\`, `logs\`, and `data\` inheriting `BUILTIN\Users` read ACEs. Critical config/backup I/O lacked explicit `.is_symlink()` guards. | Extended `apply_ntfs_acls()` to lock `backups\`, `logs\`, and `data\`; added `.is_symlink()` refusal guards in `atomic_write_bytes`, `AtomicJsonStore.read_model`, and `BackupManager.restore_backup`. | **PASS** (`test_windows_ntfs_acls_inheritance_and_atomic_write_permissions`, `verify_rc3.py`) |
| **AUD-03** | **HIGH** | Active WebSocket Revocation (`websocket_v1.py`, `event_pipeline.py`) | When permissions changed dynamically during an active WS connection to set `interfaces.websocket=False` or remove `events:read`, the active WS did not close immediately until key revocation. | Added `interfaces.websocket` & `events:read` re-checks on every WS control frame and in `EventPipeline.publish()` (closing `4403` / `_signal_close`). | **PASS** (`test_websocket_dynamic_scope_and_interface_revocation_during_active_conn`) |
| **AUD-04** | **MEDIUM** | Log Secret Scrubbing (`storage/audit_log.py`) | `SENSITIVE_KEY_RE` matched `password\|secret\|api_key\|token\|authorization\|otp`, omitting `passphrase` and `private_key` keys. | Extended `SENSITIVE_KEY_RE` to include `passphrase` and `private_key`. | **PASS** (`test_secret_leakage_scan_across_logs_errors_and_diagnostics`) |

---

## 2. Production Signing-Key Hygiene Audit

| Check | Outcome | Evidence |
|---|---|---|
| Owner private key outside repository & portable ZIP | **PASS** | Exists solely at `C:\Users\Administrator\.mt5_gateway_owner_keys\ed25519_production_private.pem` (`REPO_PEMS_OR_ISSUER` contains zero `.pem` files; `RC2_PEM_KEY_ISSUER = []`). |
| Restrictive owner directory NTFS ACLs | **PASS** | `icacls` verified: `WIN-HBTRFJ2BI3R\Administrator:(OI)(CI)(F)`, `NT AUTHORITY\SYSTEM:(OI)(CI)(F)`, `BUILTIN\Administrators:(OI)(CI)(F)`. |
| Zero private keys in git history, repo, or logs | **PASS** | `git log --all --stat -- "*.pem" "*.lic" "*protected_secrets*"` empty; `git grep "BEGIN PRIVATE KEY"` matched test assertion only. |
| Embedded public key matches owner public key & fingerprint | **PASS** | `PUBKEY_MATCH=True`, `FP=e9f8ed17738750fd` (`f3AmmudIbwcw2tgEPAljyCy6WAGX1oZCSFFGOaNyjYY=`). |
| Customer package cannot sign or generate licenses | **PASS** | `scripts/license_issuer.py` excluded from RC1/RC2/RC3 portable ZIPs; only Ed25519 verify key (`Ed25519PublicKey`) ships. |

