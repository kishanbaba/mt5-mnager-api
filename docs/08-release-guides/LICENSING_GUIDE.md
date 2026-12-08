# Customer Licensing Guide — MT5 Manager Gateway V1.0

## 1. Licensing Model Overview (`OD-04`..`OD-07`)
- **100% Offline Verification:** No outbound license server calls are ever performed. Signatures are verified locally using the embedded Ed25519 production public key (`e9f8ed17738750fd`).
- **Perpetual License:** Valid licenses never expire through ordinary passage of time (`perpetual: true`).
- **Machine Binding & Activations:** Licenses bind softly to up to **2** Windows `MachineGuid` values (`max_activations: 2`).

---

## 2. Obtaining & Activating Your License
1. Run `diagnose_gateway.bat` on the target Windows machine(s) and copy the displayed `machine_guid` value.
2. Provide your host `machine_guid`(s) to your vendor administrator to receive a signed `license.lic` JSON file.
3. Activate via either:
   - **CLI:** `application\python\python.exe -m mt5_gateway --home . verify-license --file license.lic`
   - **Wizard:** `setup_gateway.bat`
   - **Admin Panel:** **License** tab -> paste/submit the signed `license.lic` JSON (`POST /admin/api/license/activate`).

---

## 3. Read-Only Degraded Mode (`OD-06`)
If `config\license.lic` is missing, corrupted, expired, fails signature verification, mismatches `MachineGuid`, or is revoked:
- Gateway enters **read-only degraded mode** (`degraded_mode: true`, `max_mt5_servers: 0`, `allow_new_connections: false`).
- **No new MT5 server connections are permitted.**
- Health probes (`/api/v1/health`, `/api/v1/health/ready`), cached WAL event polling (`/api/v1/events/poll`), and `/admin` remain accessible so you can diagnose or activate a valid license.

---

## 4. Manual Offline License Transfer (`OD-05`)
To move a license activation slot to a replacement server:
1. On the old host, run **Deactivate for Offline Transfer** in the **License** Admin tab (`POST /admin/api/license/deactivate`).
2. Save the generated JSON receipt containing `license_id`, `machine_guid`, `deactivated_at_utc`, and `receipt_sha256`. The old host can no longer use the deactivated license.
3. Send the deactivation receipt and the new host's `machine_guid` to your vendor administrator to receive an updated `.lic` file.

