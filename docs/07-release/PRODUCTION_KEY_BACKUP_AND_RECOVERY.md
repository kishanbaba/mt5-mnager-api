# Production Signing Key Backup & Recovery Procedure (Owner-Only)

**Scope:** Covers the Ed25519 production private signing key stored externally at `C:\Users\Administrator\.mt5_gateway_owner_keys\ed25519_production_private.pem` (`PUBKEY_FP = e9f8ed17738750fd`).  
**Prohibited:** Never store or commit private keys inside the repository, portable ZIP packages, logs, cloud clipboards, or customer artifacts.

---

## 1. Creating an Encrypted Offline Backup
1. On the owner signing workstation, export an encrypted backup copy onto dedicated removable offline media (e.g. hardware-encrypted USB drive or air-gapped Vault):
   - Wrap the PEM using AES-256 / PKCS#8 passphrase encryption (minimum 20-character random passphrase) or store inside an encrypted VeraCrypt / BitLocker volume alongside `ed25519_production_public.pem` and `ed25519_production_public.b64`.
   - Record only the **public-key SHA-256 fingerprint** (`e9f8ed17738750fd`) and backup medium ID in the owner asset register; store the decryption passphrase in a separate sealed physical envelope / enterprise password vault.
2. Example PowerShell integrity check (public fingerprint check only — never print private key):
   ```powershell
   Get-Content C:\Users\Administrator\.mt5_gateway_owner_keys\ed25519_production_public.b64
   Get-FileHash C:\Users\Administrator\.mt5_gateway_owner_keys\ed25519_production_public.pem -Algorithm SHA256
   ```

---

## 2. Backup Storage & Access Restriction
- Maintain **two** geographically separated offline copies (e.g., primary hardware-encrypted vault + secondary safe-deposit copy).
- NTFS permissions on working owner directory must remain strictly restricted (`icacls /inheritance:r` granting Full Control solely to Owner SID, `BUILTIN\Administrators`, and `NT AUTHORITY\SYSTEM`).

---

## 3. Verifying Recovery Without Exposing the Private Key
1. On an isolated recovery workstation, decrypt the backup into a locked temporary folder (`C:\RecoveryCheck`).
2. Issue an ephemeral test license to `%TEMP%\recovery_probe.lic` with `--customer "RECOVERY_PROBE"` using `scripts\license_issuer.py sign`.
3. Verify `--license-file %TEMP%\recovery_probe.lic` with `scripts\license_issuer.py verify` against the embedded production public key (`e9f8ed17738750fd`).
4. Securely delete `%TEMP%\recovery_probe.lic` and `C:\RecoveryCheck` immediately after verification returns `valid_signature: true`.

---

## 4. Loss or Compromise Response
- **If Lost (No Compromise):** Existing perpetual licenses continue working (`OfflineLicenseVerifier` requires only the embedded public key), **but no new licenses or transfers can be issued**. Owner must run `scripts\license_issuer.py keygen`, embed the new public key in a new minor gateway release, and re-sign customer licenses during upgrade.
- **If Suspected Compromised:** Immediately generate a replacement keypair (`keygen`), embed the new public verification key in an emergency security release (`RC4` / patch release), notify customers to upgrade and replace `config\license.lic`, and retire all licenses signed by the compromised key.

