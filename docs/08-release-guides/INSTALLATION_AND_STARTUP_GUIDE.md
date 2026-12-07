# Installation & Startup Guide — MT5 Manager Gateway V1.0

## 1. Supported Platforms & Prerequisites
- **Operating System:** Windows 10 x64 (minimum), Windows 11 x64 (target), Windows Server 2019/2022 x64 (validated on Windows Server 2019 x64).
- **Runtime:** Embedded Python `3.14.4` (Windows amd64) is bundled inside `application/python/`. No system Python installation is required.
- **Native Runtime Dependency:** Install **Microsoft Visual C++ Redistributable 2015–2022 (x64)** (`vc_redist.x64.exe`) if not already present on clean Windows machines.
- **External Database:** None required (local file-based storage only).

---

## 2. Customer-Provided MetaQuotes `MT5Manager` SDK Step (`OD-09`)
Because MetaQuotes commercial redistribution permission for `MT5APIManager64.dll` is not bundled in the portable archive, you must supply the official MetaQuotes `MT5Manager` package (`==5.0.5735`, Windows amd64 Python 3.14 wheel) from your authorized MetaQuotes distribution or local Python installation:

1. Extract `MT5ManagerGateway_Portable.zip` to a folder such as `C:\MT5ManagerGateway`.
2. Place the MetaQuotes `MT5Manager` wheel (`mt5manager-5.0.5735-cp314-cp314-win_amd64.whl`) or extracted `MT5Manager/` folder into `vendor\mt5_sdk\`.
3. Run `install_mt5_sdk.bat` from the gateway root (copies/installs `MT5Manager` into `application\site-packages\MT5Manager` without needing internet access if already present).
4. Verify installation using `diagnose_gateway.bat` (`mt5-gateway doctor`).

---

## 3. First-Time Initialization & Startup
1. **Bootstrap Administrator Account (with TOTP recommended):**
   ```bat
   bootstrap_admin.bat admin
   ```
   Save the printed TOTP secret / `otpauth://` URI in your authenticator app.
2. **Start the Gateway:**
   ```bat
   start_gateway.bat
   ```
   - **REST & WebSocket API:** `http://127.0.0.1:8000` (configure TLS + bind host in `config/application.json` before non-loopback deployment).
   - **Local Administration Panel:** `https://127.0.0.1:8443/admin` (self-signed localhost TLS cert auto-generated in `certificates/` on first launch).
3. **Stop Cleanly:**
   Run `stop_gateway.bat` (or press `CTRL+C` in the console window) to terminate workers cleanly and disconnect MT5 sessions.

