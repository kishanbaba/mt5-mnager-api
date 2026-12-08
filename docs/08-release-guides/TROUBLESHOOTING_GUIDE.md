# Troubleshooting Guide — MT5 Manager Gateway V1.0

| Symptom | Root Cause | Resolution |
|---|---|---|
| `diagnose_gateway.bat` exits `2` (`mt5manager_installed: false` / `MT5_SDK_MISSING`) | Customer-provided MetaQuotes `MT5Manager` package has not been installed into `application\site-packages` (`OD-09`). | Place `mt5manager-5.0.5735-cp314-cp314-win_amd64.whl` (or extracted `MT5Manager\`) into `vendor\mt5_sdk\` and run `install_mt5_sdk.bat`. |
| `MT5APIManager64.dll` fails to load on a clean Windows host | Missing Microsoft Visual C++ Redistributable 2015–2022 (x64) (`vc_redist.x64.exe`). | Install official x64 VC++ Redistributable and run `verify_compatibility.bat`. |
| License shows `degraded_mode: true` and `max_mt5_servers: 0` | Missing, invalid, corrupted, wrong-`MachineGuid`, or revoked `config\license.lic` (`OD-06`). | Obtain valid Ed25519 perpetual license for host `MachineGuid` and activate via `verify-license --file ...` or `/admin`. |
| `setup` fails with password error | Admin password shorter than 12 characters. | Provide a strong passphrase (`>= 12` chars) and save the TOTP secret. |
| `verify-connectivity` or worker reports `MT_RET_ERR_NETWORK` / `SERVER_UNAVAILABLE` | Wrong MT5 host/port, firewall block, invalid manager login/password, or degraded mode. | Check `logs\connection\conn_*.jsonl` and `data\servers\<id>\mt5_api\logs\`; verify license and credentials in `/admin`. |
| `UNVERIFIED_CHANNEL_DISABLED` on WebSocket subscribe | Subscribed to `positions`, `orders`, `deals`, `users`, or `account_risk` while `enable_unverified_experimental_sinks=false` (`OD-15`). | Use verified channels (`server`, `ticks`, `book`) or REST polling/direct queries. |
| Empty positions/orders vs `404` | Single-login `PositionRequest`/`OrderRequestOpen` returns `MT_RET_ERR_NOTFOUND (13)` on valid zero-position accounts. | Gateway verifies login existence via `UserRequest` and returns `[]` cleanly. |
| Backup restore fails with `ValidationError` | Checksum mismatch, tampered archive, wrong decryption passphrase, or disallowed zip path (Zip Slip protection). | Verify archive integrity and passphrase; restore a valid `backups\backup_*.zip`. |
| `403` on Admin Panel | Accessing `/admin` from non-loopback IP while `admin_allow_remote: false` or spoofed untrusted `X-Forwarded-For`. | Browse locally from `https://127.0.0.1:8443/admin` or configure `trusted_proxies` / `admin_allow_remote` explicitly. |
