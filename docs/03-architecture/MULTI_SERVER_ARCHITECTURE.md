# Multi-Server Architecture — MT5 Manager Gateway

**Document Status:** Architecture Specification (Planning Phase)  
**Dependency:** `planning/SDK_METHOD_INVENTORY.md`, `planning/OPEN_DECISIONS.md` (OD-14, OD-15)

---

## 1. Multi-Server Isolation Goals

1. **Independent Server Configurations:** Each MT5 server (`server_id`, e.g., `prod_eu`, `demo_global`) maintains its own host/port list, manager login, DPAPI-protected password, pump modes, timeouts, and symbol watchlists.
2. **Unique SDK Data Directories:** Each `ManagerAPI(data_path)` instance MUST receive an exclusive filesystem path (`data/servers/<server_id>/mt5_api/`). Local verification confirmed `ManagerAPI(data_path)` creates and writes inside `<data_path>/logs/` immediately on construction.
3. **Fault Isolation:** A network outage, slow response, authentication failure, or native C++ DLL exception/crash on Server A must **not** stall, corrupt, or crash Server B.
4. **Independent Lifecycle & Recovery:** Administrators can connect, disconnect, restart, and inspect health metrics per server without interrupting other servers.

---

## 2. Concurrency & Native SDK Isolation Model (OD-14)

### 2.1 Why Process-Per-Server Isolation is Recommended
Although `MT5Manager.ManagerAPI(unique_data_path)` accepts an isolated `data_path`, native C++ extensions (`MT5APIManager64.dll`, 6.9 MB) can exhibit:
- Native memory corruption or unhandled SEH access violations under malformed packets or reconnect races (which would terminate the entire Python process if in-process).
- Global C++ / GIL contention when pumping high-frequency ticks across multiple servers simultaneously.
- Global `MT5Manager.LastError()` state ambiguity if multiple threads interleave calls on shared/concurrent instances without careful locking.

### 2.2 Recommended Topology: Dedicated Worker Subprocess Per MT5 Server
```mermaid
flowchart LR
    CORE["Gateway Core Process (FastAPI / WS / MCP / AuthZ)"]
    SUP["Worker Supervisor"]
    CORE <--> SUP
    SUP <-->|"Local IPC (Named Pipe / Auth Loopback)"| W1["Worker Process: server_a\nManagerAPI('data/servers/server_a/mt5_api')"]
    SUP <-->|"Local IPC (Named Pipe / Auth Loopback)"| W2["Worker Process: server_b\nManagerAPI('data/servers/server_b/mt5_api')"]
    W1 -->|"Isolated OS Process + Heap + Threads"| DLL1["MT5APIManager64.dll"]
    W2 -->|"Isolated OS Process + Heap + Threads"| DLL2["MT5APIManager64.dll"]
```

* **Supervisor Responsibilities (`Gateway Core`):**
  * Spawns one worker subprocess per enabled MT5 server (within license `max_servers` entitlement).
  * Passes decrypted manager credentials strictly via stdin/one-time authenticated IPC pipe at startup or reconnect—never via command-line arguments (`argv` is visible in Process Explorer/Task Manager) and never via environment variables if avoidable.
  * Monitors worker heartbeat; restarts crashed workers with bounded backoff.
  * Marks `server_id` status as `DEGRADED` / `DISCONNECTED` / `CRASH_RECOVERING` while leaving all other servers `CONNECTED`.
* **Worker Process Responsibilities:**
  * Owns **one** `MT5Manager.ManagerAPI(data_path)` instance.
  * Serializes direct synchronous `*Request` calls through a dedicated command thread (or thread-safe executor) so `MT5Manager.LastError()` is always read atomically immediately after the call on the same thread.
  * Registers V1.0 read-only sinks (`Subscribe`, `PositionSubscribe`, `OrderSubscribe`, `DealSubscribe`, `TickSubscribe`, `UserSubscribe`, `UserAccountSubscribe`, `GroupSubscribe`, `SymbolSubscribe`) **before** calling `Connect(...)` (matching the verified SDK blueprint pattern).
  * Enqueues lightweight copied event dictionaries inside native sink callbacks onto an in-worker `queue.Queue(maxsize=...)` and forwards batches over IPC to the Gateway Event Processor.

> **Open Decision (OD-14 / OD-15):** Before locking the IPC transport, benchmark single-process multi-instance vs. subprocess-per-server against live MT5 servers for query latency (especially NumPy bulk queries) and tick throughput.

---

## 3. Pumping Mode & Query Strategy

### 3.1 Pump Flags Selection Per Server
Verified `ManagerAPI.EnPumpModes` flags include:
- `PUMP_MODE_USERS`
- `PUMP_MODE_POSITIONS`
- `PUMP_MODE_ORDERS`
- `PUMP_MODE_GROUPS`
- `PUMP_MODE_SYMBOLS`
- `PUMP_MODE_TIME`
- *(Additional flags: `PUMP_MODE_ACTIVITY`, `PUMP_MODE_MAIL`, `PUMP_MODE_NEWS`, `PUMP_MODE_HOLIDAYS`, `PUMP_MODE_GATEWAYS`, `PUMP_MODE_REQUESTS`, `PUMP_MODE_PLUGINS`, `PUMP_MODE_CLIENTS`, `PUMP_MODE_SUBSCRIPTIONS`, `PUMP_MODE_FULL`)*

**Recommended Strategy:**
* Enable only the pump flags required by configured V1.0 capabilities for that server (e.g., `PUMP_MODE_USERS | PUMP_MODE_POSITIONS | PUMP_MODE_ORDERS | PUMP_MODE_GROUPS | PUMP_MODE_SYMBOLS | PUMP_MODE_TIME`) rather than `PUMP_MODE_FULL`, minimizing initial sync memory and reconnect time.
* Optionally allow a server profile (`pump_mode = 0` stateless query-only mode) for servers used strictly for on-demand REST queries without real-time streaming.
* **Authoritative Queries:** Use `*Request*` methods (or verify `*Get*` cache freshness when pumped) for REST and Reporting requests; never rely solely on `pump_mode = 0` with `*Get*` cache reads.

---

## 4. Connection Lifecycle & Safe Reconnect State Machine

```mermaid
stateDiagram-v2
    [*] --> DISABLED
    DISABLED --> CONNECTING: Admin Enable / Start
    CONNECTING --> CONNECTED: Connect() == True + OnConnect
    CONNECTING --> BACKOFF_WAIT: Connect() == False (log LastError)
    CONNECTED --> RECONNECTING: OnDisconnect / Heartbeat Timeout / Network Error
    RECONNECTING --> DISCONNECTING: Safe Unsubscribe & Disconnect()
    DISCONNECTING --> BACKOFF_WAIT
    BACKOFF_WAIT --> CONNECTING: Exponential Backoff + Jitter
    CONNECTED --> DISABLING: Admin Disable / Shutdown
    DISABLING --> DISABLED: Unsubscribe all sinks + Disconnect()
```

### Safe Reconnect Rules
1. **Always Unsubscribe Before Re-Subscribing:** Avoid duplicate callbacks (`mt5manager_python_sdk_mcp_server_blueprint.md` line 118: subscribing the same sink twice causes duplicate callbacks).
2. **Bounded Exponential Backoff with Jitter:** e.g., `2s -> 4s -> 8s -> 16s -> 32s -> max 60s` + random jitter, preventing auth-lockout storms on MT5 servers.
3. **Graceful Shutdown:** On gateway stop, cancel reconnect timers, call `*Unsubscribe(sink)` for all registered sinks, call `Disconnect()`, flush logs, and terminate worker cleanly within timeout.
4. **Connection Diagnostics Exposed (Read-Only):** `state`, `last_connected_at`, `last_error_code`, `last_error_message`, `reconnect_attempts`, `network_server` (`NetworkServer()`), `network_address` (`NetworkAddress()`), `bytes_read` (`NetworkBytesRead()`), `bytes_sent` (`NetworkBytesSent()`), `server_time` (`TimeServer()`).

---

## 5. Symbol Watchlist & Tick Subscription Control
* `TickSubscribe` only streams ticks for symbols added via `SelectedAdd` / `SelectedAddBatch` / `SelectedAddAll` (`mt5manager_python_sdk_mcp_server_blueprint.md` line 288).
* Server configuration specifies `tick_symbols_mode`: `"configured_list"` (recommended default) or `"all"`.
* External API clients can subscribe to ticks **only** for symbols already enabled on that server (or dynamically requested within an admin-approved cap) so one client cannot exhaust server bandwidth or call `SelectedDeleteAll` to break another client's stream.

