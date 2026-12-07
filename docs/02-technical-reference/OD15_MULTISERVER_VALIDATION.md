# OD-15 Multi-Server Worker Process Validation

**Test ID:** `OD15-F1`  
**Date / Time (UTC):** `2026-12-07T20:12:05Z`  
**SDK / Python / Env:** `mt5manager 5.0.5735` / Python `3.14.4` / Windows Server 2019 x64 (`64bit AMD64`)

---

## 1. Test Procedure (Controlled Two-Process Isolation Test)
1. Create two distinct temporary `data_path` directories (`d1 != d2`).
2. Spawn two independent Python `multiprocessing.Process` workers (`worker_1` and `worker_2`), each instantiating its own `MT5Manager.ManagerAPI(data_path)`.
3. Connect both workers concurrently in `pump_mode=0` (`MT5_TEST_SERVER_2` was not configured in `.env`, so both workers connected independently to the test MT5 server).
4. Execute concurrent read-only queries (`GroupRequestArray("*")`, `SymbolRequestArray("*", "")`) on both workers.
5. Simulate an abrupt native/process crash on `worker_1` (`os._exit(137)` without calling `Disconnect()`).
6. Verify `worker_2` stays alive, executes another read-only query, calls `Disconnect()` cleanly, and exits with code `0`.

## 2. Expected vs. Actual Result
- **Expected Result:** Separate `ManagerAPI` instances operate cleanly in separate OS processes with unique `data_path`s; abrupt termination of `worker_1` does not crash, block, or disconnect `worker_2`.
- **Actual Result:**
  - `worker_1` (`PID 95876`) connected (`ok=True`), initialized `['bases', 'logs']` in `d1`, queried 3 groups & 233 symbols.
  - `worker_2` (`PID 24264`) connected (`ok=True`), initialized `['bases', 'logs']` in `d2`, queried 3 groups & 233 symbols.
  - `worker_1` abruptly terminated with exit code `137`.
  - `worker_2` remained alive (`is_alive=True`), successfully queried 3 groups & 233 symbols after `worker_1` died, called `Disconnect()` (`ok=True`), and exited cleanly (`exitcode=0`).
- **Status:** **PASS**

## 3. Unresolved Questions / Limitations
- Only **1** distinct test MT5 server host was configured (`MT5_TEST_SERVER_2` was unset). While process isolation, unique `data_path`s, and crash isolation are proven, connecting to **2 distinct physical/virtual MT5 servers simultaneously** (and under high-frequency `PUMP_MODE_FULL` streaming) should be re-verified once a second test server is available.

