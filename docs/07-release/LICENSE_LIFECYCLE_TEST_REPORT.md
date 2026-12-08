# License Lifecycle Test Report — MT5 Manager Gateway V1.0 (`RC3`)

**Date:** 2026-12-08  
**Test Suite:** `tests/test_master_task4_independent_audit.py::test_owner_key_full_license_lifecycle_and_degraded_mode`, `tests/test_production_licensing_and_deployment.py`, `tests/test_security.py`, `tests/test_security_and_readonly_audit.py`  
**Note:** Ephemeral test licenses ONLY (`"QA Ephemeral Test"`, deleted on teardown). Zero real customer licenses were generated or retained.

| Lifecycle Scenario | Command / Verification Path | Expected Behavior | Actual Result | Status |
|---|---|---|---|---|
| Owner-key perpetual signing & embedded verification | `license_issuer.py sign` with owner private key -> `license_issuer.py verify` + `OfflineLicenseVerifier.activate()` | `perpetual=True`, `expires_at_utc=None`, `valid=True` | `perpetual=True`, `valid=True`, signature verified against `e9f8ed17738750fd` | **PASS** |
| Modified license payload rejection | `test_offline_ed25519_license_perpetual_machineguid_transfer_and_degraded` | `LicenseError` raised | `LicenseError` raised (`signature verification failed`) | **PASS** |
| Invalid signature / unrelated keypair rejection | `test_owner_key_full_license_lifecycle_and_degraded_mode` | `LicenseError` raised | `LicenseError` raised | **PASS** |
| Malformed / corrupted `license.lic` handling | `test_offline_license_issuer_perpetual_transfer_corrupt_and_revoked` | `degraded_mode=True`, `max_mt5_servers=0` | `valid=False`, `degraded_mode=True`, `max_mt5_servers=0` | **PASS** |
| Perpetual 10-year validity (no ordinary expiration) | `expires_at_utc=None` + `issued_at_utc` 5+ years back | Never expires through passage of time | `valid=True` | **PASS** |
| Max 2 activation enforcement & duplicate GUID block | `--machine-guid a b c` and duplicate `--machine-guid x x` | Issuer CLI exits non-zero | Both rejected cleanly (`returncode != 0`) | **PASS** |
| Idempotent duplicate activation (no prior transfer) | Re-run `activate(raw_lic)` twice on valid host | Idempotent acceptance | Returns verified `LicensePayload` | **PASS** |
| Offline deactivation & transfer receipt | `deactivate_for_transfer()` -> `license_issuer.py transfer` | Generates SHA-256 receipt; transfers slot to `new-host-guid`; **deactivated license ID blocked from re-activation on old host** | Re-activation raised `LicenseError`; transfer succeeded for `new-host-guid` (fixed **AUD-01**) | **PASS** |
| Tampered transfer receipt rejection | Modify `machine_guid` inside `transfer_receipt.json` | Receipt SHA-256 check fails | `license_issuer.py transfer` rejected cleanly (`returncode != 0`) | **PASS** |
| Invalid / revoked / wrong-machine degraded mode | `revoke_license()`, wrong `MachineGuid`, missing license | Enters read-only degraded mode (`max_mt5_servers=0`, `0` new MT5 connections; health/WAL poll work read-only) | `degraded_mode=True`, `allow_new_connections=False`, `assert_valid_for_servers(1)` raises `LicenseError`, `/health` & `/events/poll` return `200`, live `/users/1001` returns `403` | **PASS** |

