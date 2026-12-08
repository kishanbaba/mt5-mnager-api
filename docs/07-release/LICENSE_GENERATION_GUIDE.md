# Offline License Generation Guide (Owner-Only) — MT5 Manager Gateway V1.0

> [!CAUTION]
> This guide applies strictly to the product owner's offline signing environment.
> **Never** copy the Ed25519 private key or `scripts/license_issuer.py` into customer distributions (`MT5ManagerGateway_Portable_RC2.zip`) or commit private keys into version control.

---

## 1. Production Key Pair Architecture
- **Production Public Verification Key (Embedded in Gateway):**
  - Fingerprint (`SHA-256` prefix): `e9f8ed17738750fd`
  - Base64 Raw Ed25519 Public Key: `f3AmmudIbwcw2tgEPAljyCy6WAGX1oZCSFFGOaNyjYY=`
  - Embedded in `application/mt5_gateway/app_runtime.py` (`_PRODUCTION_ED25519_PUBKEY_B64`).
- **Production Private Signing Key (Offline Outside Repo):**
  - Stored externally in a hardware/NTFS-restricted owner key vault (`C:\Users\Administrator\.mt5_gateway_owner_keys\ed25519_production_private.pem`), excluded from the repository and portable ZIP.
- To rotate to a new signing keypair on an air-gapped HSM/workstation:
  ```bat
  python scripts\license_issuer.py keygen --out-dir D:\OwnerAirGappedVault\mt5gw_keys --passphrase "<STRONG_PASSPHRASE>"
  ```
  *(Note: `license_issuer.py` intentionally aborts if `--out-dir` resolves inside the git repository.)*

---

## 2. Issuing a Perpetual Customer License (`OD-04`..`OD-07`)
1. Collect the customer's Windows host `machine_guid` value(s) obtained from `diagnose_gateway.bat` (up to **2** activations per license per `OD-05`).
2. Issue a signed `.lic` payload (perpetual — `expires_at_utc: null`):
   ```bat
   python scripts\license_issuer.py sign ^
     --private-key C:\Users\Administrator\.mt5_gateway_owner_keys\ed25519_production_private.pem ^
     --license-id lic_cust_001 ^
     --customer "Customer Broker Ltd" ^
     --machine-guid "<HOST_1_MACHINE_GUID>" ^
     --max-activations 2 ^
     --max-servers 5 ^
     --edition enterprise ^
     --out D:\IssuedLicenses\lic_cust_001.lic
   ```
3. Verify the signed artifact offline before sending:
   ```bat
   python scripts\license_issuer.py verify --license-file D:\IssuedLicenses\lic_cust_001.lic
   ```

---

## 3. Manual Offline License Transfer (`OD-05`)
1. Instruct the customer to deactivate on their old machine via Admin Panel -> **License** -> **Deactivate for Offline Transfer** (`POST /admin/api/license/deactivate`) and send back `transfer_receipt.json` along with the new machine's `MachineGuid`.
2. Verify the receipt checksum and re-sign the updated `.lic` replacing the old slot:
   ```bat
   python scripts\license_issuer.py transfer ^
     --private-key C:\Users\Administrator\.mt5_gateway_owner_keys\ed25519_production_private.pem ^
     --prior-license D:\IssuedLicenses\lic_cust_001.lic ^
     --receipt-file D:\Transfers\transfer_receipt.json ^
     --new-machine-guid "<NEW_HOST_MACHINE_GUID>" ^
     --out D:\IssuedLicenses\lic_cust_001_v2.lic
   ```

---

## 4. Invalid, Corrupted, or Revoked Licenses (`OD-06`)
- Any signature tamper, JSON corruption, wrong `MachineGuid`, or entry inside `config\license_revocations.json` (`OfflineLicenseVerifier.revoke_license`) forces **read-only degraded mode**: `max_mt5_servers = 0`, `allow_new_connections = false`, and all new MT5 worker connections are blocked while cached monitoring/WAL recovery and Admin access stay available.

