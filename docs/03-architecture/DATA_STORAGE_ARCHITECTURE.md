# Data Storage Architecture — MT5 Manager Gateway

**Document Status:** Storage Architecture Specification (Planning Phase)  
**Non-Negotiable Rule:** Local file-based storage only. **No external database** (no PostgreSQL, MySQL, MongoDB, Redis, etc.).

---

## 1. Portable Directory Layout

```text
MT5ManagerGateway/
├── application/                    # Packaged Python runtime + gateway executable/wheels
├── config/                         # JSON configs + schema_version (no plaintext MT5 secrets)
│   ├── application.json            # Ports, TLS, CORS, logging, event retention, proxy rules
│   ├── servers.json                # MT5 server definitions (references secret_id, no passwords)
│   ├── clients.json                # API client registry (hashed keys, status, rate limits, IPs)
│   ├── permissions.json            # Client -> Server/Group/Login/Capability matrix
│   ├── admin_users.json            # Local web admin users (Argon2id hashes)
│   └── license.lic                 # Signed offline license file (or activated license payload)
├── secure/
│   └── protected_secrets.dat       # DPAPI-encrypted secret vault (MT5 passwords, key pepper)
├── data/
│   ├── servers/
│   │   ├── <server_id_1>/
│   │   │   └── mt5_api/            # Dedicated ManagerAPI(data_path) folder + native SDK cache/logs
│   │   └── <server_id_2>/
│   │       └── mt5_api/
│   └── event_recovery/
│       └── <server_id>/            # Segmented JSONL/NDJSON non-tick event WAL + sequence cursor
├── logs/
│   ├── application/                # Gateway runtime logs (rotating)
│   ├── security/                   # Security audit JSONL logs (rotating)
│   └── connection/                 # Per-server connection & worker logs (rotating)
├── certificates/                   # TLS cert/key files for HTTPS / WSS / MCP HTTP
├── backups/                        # Timestamped encrypted/integrity-checked config backups (.zip)
└── documentation/                  # User guide, OpenAPI export, license activation & notices
```

---

## 2. Modular Storage Abstraction

All persistence sits behind clean repository interfaces (`ConfigStore`, `SecretStore`, `EventRecoveryStore`, `BackupManager`, `AuditLogStore`) so business services never read/write raw file paths directly.

---

## 3. Protected Secret Storage (Windows DPAPI)

* **`secure/protected_secrets.dat`:**
  * Stores a JSON map of `{secret_id -> {plaintext_b64_or_utf8, updated_at}}` serialized in memory, encrypted using Windows `CryptProtectData` (DPAPI) via `ctypes` (`crypt32.dll`), and written atomically to disk.
  * **DPAPI Scope Consideration:**
    * `CRYPTPROTECT_LOCAL_MACHINE` allows any process running as the configured Windows Service account or local admin on the same Windows host to decrypt (useful when running interactively as admin and later as a Windows Service under `LocalSystem` or dedicated service account).
    * **Tradeoff:** If run under `CurrentUser` scope, switching between interactive user and `LocalSystem` Windows Service breaks decryption. Therefore, document **explicitly** whether DPAPI uses `LocalMachine` with strict NTFS ACLs (Administrators + Service Account only) or `CurrentUser` with matching service account.
  * **NTFS File ACLs:** On startup/creation, apply strict Windows DACL (`icacls` / Win32 security API) restricting `secure/` and `config/` to the gateway runtime user and local Administrators.

---

## 4. Atomic Writes, File Locking & Corruption Recovery

### 4.1 Atomic Write Protocol (`config/*.json`, `secure/*.dat`)
1. Acquire an exclusive OS file lock (`.lock` sidecar via `msvcrt.locking` / Win32 `LockFileEx`) + in-process `threading.RLock`.
2. Validate the new payload against its **Pydantic v2 schema** and `schema_version` **before** touching disk.
3. Compute SHA-256 checksum and write into a temporary staging file in the **same directory** (`<filename>.tmp.<pid>.<uuid>`).
4. Call `file.flush()` and `os.fsync(file.fileno())` to force OS buffer flush.
5. Preserve a rolling known-good snapshot (`<filename>.bak1`, `<filename>.bak2`) before replacing.
6. Replace target atomically via `os.replace(tmp_path, target_path)`.

### 4.2 Corruption Detection & Recovery
* Each config file carries a top-level envelope:
  ```json
  {
    "schema_version": 1,
    "updated_at_utc": "2026-12-08T00:00:00Z",
    "sha256": "<hex-digest-of-canonical-payload>",
    "payload": { ... }
  }
  ```
* On startup/reload:
  * If primary JSON fails UTF-8/JSON parsing, SHA-256 verification, or Pydantic schema validation:
    1. Log a `CRITICAL` security/storage alert.
    2. Quarantine the corrupt file as `<filename>.corrupt.<timestamp>`.
    3. Attempt automatic fallback to `.bak1` (and validate checksum + schema). If `.bak1` is valid, restore and alert admin in Dashboard; if no valid backup exists, fail closed (refuse to start with empty permissive permissions!).

### 4.3 Versioned Configuration Migrations
* Every config file declares `schema_version: int`.
* On startup, if `file.schema_version < CURRENT_SCHEMA_VERSION`, the `MigrationRunner`:
  1. Creates a pre-migration zip backup in `backups/pre_migration_<ver>_<ts>.zip`.
  2. Applies pure deterministic step migrations (`v1 -> v2 -> ...`).
  3. Validates the migrated object with Pydantic and writes atomically.

---

## 5. Event Recovery Log Design

* **Purpose:** Short-term replay buffer for reconnecting WebSocket clients and REST polling (`/api/v1/events/poll?after_seq=...`), **NOT** a historical trading database.
* **Scope:** Persists non-tick domain events (`position.*`, `order.*`, `deal.*`, `user.*`, `account.*`, `group.*`, `symbol.*`, `server.*`) as segmented append-only JSONL files under `data/event_recovery/<server_id>/seg_<first_seq>.jsonl`.
* **High-Frequency Ticks:** `price.tick` and `market.book` events are **not** written to disk WAL by default (in-memory latest-price cache + live WebSocket fan-out only) to avoid disk I/O saturation (`OPEN_DECISIONS.md` OD-10).
* **Rotation & Retention:** Segments roll at configurable size (e.g., 10 MB) and expire after configured retention (e.g., 24 hours or N segments). Incomplete trailing lines after a power loss are safely truncated on startup.

---

## 6. Backup & Restore

* **Backup Bundle (`backups/backup_<timestamp>.zip`):**
  * Includes `config/*.json`, `certificates/` (optional toggle), `license.lic`, manifest with SHA-256 hashes, and `schema_version`.
  * **Security Rule:** Exports via Admin UI/CLI must **never** write plaintext MT5 passwords. Either omit `protected_secrets.dat` (re-enter secrets on new machine) OR require a strong admin-entered passphrase to wrap secrets with AES-256-GCM + Argon2id inside the backup archive.
* **Restore:** Validates manifest checksums and Pydantic schemas in a staging folder, takes an automatic pre-restore backup of current state, applies atomically, and triggers controlled service reload.

