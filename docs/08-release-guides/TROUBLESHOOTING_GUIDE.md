# Troubleshooting Guide — MT5 Manager Gateway V1.0

| Symptom | Root Cause | Resolution |
|---|---|---|
| `diagnose_gateway.bat` reports `mt5manager_installed: false` or `MT5_SDK_MISSING` | Customer-provided MetaQuotes `MT5Manager` package has not been installed into `application\site-packages` (`OD-09`). | Place `mt5manager-5.0.5735-cp314-cp314-win_amd64.whl` (or `MT5Manager/`) into `vendor\mt5_sdk\` and run `install_mt5_sdk.bat`. |
| `MT5APIManager64.dll` fails to load on a clean Windows VM | Missing Microsoft Visual C++ Redistributable 2015–2022 (x64) (`vc_redist.x64.exe`). | Install the official x64 VC++ Redistributable and re-run `diagnose_gateway.bat`. |
| `ServerUnavailableError` / Worker reconnect loop | Invalid MT5 host/credentials, network block, or worker crash. | Check `logs/connection/conn_*.jsonl` and `data/servers/<id>/mt5_api/logs/`. Verify credentials via Admin Panel. |
| Empty positions/orders vs `404` | In `MT5Manager`, empty single-login `PositionRequest`/`OrderRequestOpen` returns `MT_RET_ERR_NOTFOUND (13)`. | The gateway verifies user existence via `UserRequest` and returns `[]` cleanly for valid users with 0 open positions/orders. |
| `UNVERIFIED_CHANNEL_DISABLED` on WebSocket subscribe | Subscribed to `positions`, `orders`, `deals`, `users`, or `account_risk` while `enable_unverified_experimental_sinks` is `false` (`OD-15`). | Use verified channels (`server`, `ticks`, `book`) or REST polling/direct queries until live OD-15 callback capture is completed. |
| License shows `degraded_mode: true` | No valid `config/license.lic`, tampered signature, or `MachineGuid` mismatch. | Activate a valid Ed25519-signed perpetual license for the host `MachineGuid` shown in `diagnose_gateway.bat` / Admin Panel. |
| Config file corruption on startup | Power loss during write. | `AtomicJsonStore` automatically quarantines `.corrupt.<ts>` and restores `.bak1` / `.bak2`. Check `logs/security/`. |

