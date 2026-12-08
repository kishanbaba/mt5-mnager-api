# Upgrade, Backup, Migration & Recovery Guide — MT5 Manager Gateway V1.0

## 1. Pre-Upgrade Backup
Before upgrading or editing configuration:
1. Open `https://127.0.0.1:8443/admin` -> **Backup & Recovery** -> click **Export Config Backup**.
2. Optionally wrap `secure\protected_secrets.dat` inside the archive by entering a >=12-character passphrase (PBKDF2-SHA256 + AES-256-GCM). Never store or send plaintext MT5 secrets.
3. Confirm a timestamped `backups\backup_*.zip` archive is created with `manifest.json` SHA-256 checksums.

---

## 2. In-Place Portable Upgrade Procedure
1. Stop the running gateway via `stop_gateway.bat` (`CTRL+C`).
2. Extract the new release ZIP to a temporary staging directory.
3. Copy and replace ONLY:
   - `application\` (remember to re-run `install_mt5_sdk.bat` or preserve `application\site-packages\MT5Manager\`)
   - `documentation\`
   - Root launcher scripts (`*.bat`, `verify_compatibility.ps1`)
4. **Preserve completely:** `config\`, `secure\`, `data\`, `certificates\`, `backups\`, `vendor\mt5_sdk\`.
5. Start the gateway (`start_gateway.bat`) and verify via `diagnose_gateway.bat` and `GET /api/v1/health/ready`.

---

## 3. Automatic Schema Migrations & Crash Recovery
- **Config Schema Migrations (`migrations.py`):** Every JSON config file stores `schema_version`. When an upgrade increments `CURRENT_CONFIG_SCHEMA_VERSION`, startup automatically creates a `backups\pre_migration_*.zip` snapshot, executes deterministic migrations, validates against Pydantic v2 schemas, and rewrites with SHA-256 envelopes.
- **Corrupted Config Recovery (`atomic_json.py`):** If power loss corrupts a JSON file or checksum, startup quarantines it as `*.corrupt.<timestamp>`, automatically promotes valid `.bak1` -> `.bak2`, and fails closed if no valid backup exists.
- **WAL Crash Tail Recovery (`event_wal.py`):** Incomplete trailing lines in `data\event_recovery\<server_id>\seg_*.jsonl` are truncated cleanly at startup while preserving prior intact events within the `100,000` event / `24h` retention window.
- **Backup Restore:** Restore via Admin Panel **Backup & Recovery** (`POST /admin/api/backup/restore`), which verifies manifest SHA-256 digests, Zip Slip archive allowlists, and Pydantic schemas in staging and captures a `pre_restore` backup before swapping files atomically.

