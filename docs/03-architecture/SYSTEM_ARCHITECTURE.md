# System Architecture — MT5 Manager Gateway

**Document Status:** Architecture Specification (Planning Phase)  
**Target Release:** V1.0 — Read-Only Monitoring & Integration Gateway (with V2.0 extensibility)  
**Target Platform:** Windows x64 (Portable ZIP Distribution)

---

## 1. Architectural Separation of Concerns

| Category | Basis in This Document |
|---|---|
| **Confirmed Product Decisions** | Python, official `MT5Manager`, multi-server, REST + WebSocket + REST polling + MCP, local web admin panel, file-only storage (no external DB), offline license verification, portable ZIP (`MT5ManagerGateway_Portable.zip`), V1.0 strictly read-only. |
| **Verified SDK Findings** | `mt5manager 5.0.5735` (`cp314-win_amd64`), `ManagerAPI(data_path)` & `AdminAPI(data_path)`, no exceptions on API errors (`False` + `LastError()`), sink callbacks run on native network thread, NumPy/CSV bulk methods available. |
| **Architecture Recommendations** | FastAPI + Pydantic v2 + Uvicorn ASGI core, dedicated worker subprocesses per MT5 server (`OPEN_DECISIONS.md` OD-14), central service & authorization facade, bounded event pipeline with disk-backed non-tick recovery log. |
| **Unverified Assumptions** | Live server latency, 100k+ account memory footprint, and single-process vs multi-process DLL stability (`SDK verification required`). |

---

## 2. High-Level Layered Architecture

```mermaid
flowchart TB
    subgraph External["External Clients & Agents"]
        CRM["CRM / Risk Desk / BI"]
        WSC["WebSocket Subscribers"]
        AI["AI Agents (MCP Clients)"]
        ADM["Local Admin Browser (127.0.0.1)"]
    end

    subgraph Edge["Interface & Transport Layer (Zero Business Logic)"]
        REST["REST Router (/api/v1/* + OpenAPI)"]
        WS["WebSocket Gateway (/ws/v1/events)"]
        MCP["MCP Server (stdio / Streamable HTTP)"]
        UI["Admin Panel Router (/admin)"]
    end

    subgraph Security["Central Security & Policy Gateway"]
        AUTH["API Key / Admin Auth + IP Allowlist + Rate Limiter"]
        AUTHZ["Server / Group / Login Scope Enforcer"]
        LIC["Offline License Entitlement Guard"]
        AUDIT["Structured Security Audit Logger"]
    end

    subgraph Services["Central Service Layer (Single Source of Truth, Read-Only in V1.0)"]
        SVC_SRV["Server & Health Service"]
        SVC_ACC["User, Account & Group Service"]
        SVC_TRD["Position, Order & Deal Service"]
        SVC_MKT["Symbol & Market Data Service"]
        SVC_RPT["Authoritative Reporting Service"]
        SVC_EVT["Event Query, Subscription & Recovery Service"]
        SVC_ADM["Local Admin & Backup Service"]
    end

    subgraph Engine["Multi-Server Connection & Event Engine"]
        MGR["Supervisor / Connection Orchestrator"]
        EVPROC["Event Normalizer, Sequence Assigner & AuthZ Router"]
        W1["Server Worker A (Isolated Subprocess + data_path)"]
        W2["Server Worker B (Isolated Subprocess + data_path)"]
    end

    subgraph Storage["Local File Storage (No External DB)"]
        CFG["config/*.json (Atomic + Locked)"]
        SEC["secure/protected_secrets.dat (Windows DPAPI)"]
        EVLOG["data/event_recovery/ (Bounded WAL Segments)"]
        LOGS["logs/ (Rotating App, Security, Connection)"]
    end

    CRM --> REST
    WSC --> WS
    AI --> MCP
    ADM --> UI

    REST & WS & MCP --> AUTH
    UI --> AUTH
    AUTH --> AUTHZ --> LIC --> Services
    AUTH --> AUDIT
    AUTHZ --> AUDIT

    Services --> MGR
    SVC_EVT --> EVPROC
    MGR --> W1 & W2
    W1 & W2 --> EVPROC
    Services --> Storage
    EVPROC --> EVLOG
```

---

## 3. Core Architectural Principles

### 3.1 Single Central Service Layer
* **Rule:** REST (`/api/v1/*`), WebSocket (`/ws/v1/events`), and MCP tools must **never** call `MT5Manager` directly and must **never** implement independent authorization checks.
* Every external call passes through:
  1. **Authentication & Transport Guard** (TLS, size limit, IP allowlist, rate limit, API key verification -> `ClientPrincipal`).
  2. **License Entitlement Guard** (verifies active offline license allows the requested capability/server count).
  3. **Central Service Method** (e.g., `AccountService.get_account(principal, server_id, login)`), which performs **Authorization Scope Enforcement** before dispatching to the Multi-Server Engine.
  4. **Audit Hook** (records access metadata and denials without secrets).

### 3.2 Genuine V1.0 Read-Only Enforcement
* **Interface Level:** No write routes, WebSocket write commands, or MCP write tools exist in V1.0.
* **Service Level:** V1.0 service modules expose only read/query/subscribe interfaces (`ServerReadService`, `AccountService`, `TradingReadService`, `MarketDataService`, `ReportingService`, `EventService`).
* **Worker Level:** The MT5 Worker RPC contract exposes **only** read/query/subscribe commands in V1.0 (`ping`, `connect`, `disconnect`, `query_*`, `subscribe_*`, `select_symbols`). Even if an internal bug occurred, the worker process has no dispatch handlers for `Dealer*`, `OrderAdd*`, `PositionUpdate*`, `UserAdd*`, etc.
* **MT5 Server Credential Level (Recommended Best Practice):** Documentation instructs administrators to configure dedicated read-only MT5 Manager accounts (`MTConManager.EnManagerRights`) where possible as defense-in-depth.

### 3.3 Real-Time Event Pipeline Architecture
```
[MT5 Network Thread: Sink Callback (OnPositionAdd, OnTick, ...)]
   │  (Copy primitive/dict snapshot ONLY; ZERO *Request/*Update calls)
   ▼
[In-Process Thread-Safe Bounded Queue (queue.Queue / asyncio bridge)]
   │  (Per-worker IPC pipe / local socket to Gateway Event Processor)
   ▼
[Event Normalizer & Sequence Assigner]
   │  Assigns: event_id (UUIDv7), server_id, seq (monotonic int per server),
   │           ts_utc, event_type, entity_scope (login, group, symbol)
   ▼
[Non-Tick Recovery Ring / Segmented WAL]  (Ticks optionally bypassed/coalesced)
   │
   ▼
[Authorization-Aware Subscriber Router]
   │  Re-validates ClientPrincipal status + server/group/login scope PER EVENT
   ├──► [WebSocket Per-Client Bounded Send Queue] (drop/close on slow consumer)
   └──► [REST Polling Cursor Reader (/api/v1/events/poll?after_seq=...)]
```

### 3.4 Authoritative Reporting vs. Real-Time Events
* Real-time events (`PositionSink`, `OrderSink`, `DealSink`, `TickSink`) optimize **low-latency notifications**, not historical completeness. Disconnects, restarts, or queue drops can miss transient events.
* All financial and historical reports (`ReportingService`) MUST query authoritative MT5 server APIs (`DealRequest*`, `HistoryRequest*`, `DailyRequest*`, `PositionRequest*`, `UserAccountRequest*`, `UserRequest*`).

---

## 4. Technology Stack Direction (V1.0)

| Component | Recommended Technology | Notes / Verification |
|---|---|---|
| **Runtime** | Python 3.14 x64 (`win_amd64`) | Matches installed `mt5manager 5.0.5735` wheel (`cp314-cp314-win_amd64`) |
| **MT5 SDK** | `MT5Manager 5.0.5735` + `numpy>=1.7` | Verified installed (`numpy 2.4.4`) |
| **HTTP / WebSocket** | `FastAPI` + `Starlette` + `Uvicorn` + `Pydantic v2` | Verified installed (`fastapi 0.139.0`, `uvicorn 0.50.2`, `pydantic 2.13.4`) |
| **MCP Server** | Official Python `mcp` SDK | Not yet installed; must be added & pinned during implementation |
| **Crypto / Secrets** | `cryptography` (Ed25519/TLS) + `argon2-cffi` + Windows `ctypes` DPAPI (`CryptProtectData`) | `cryptography 49.0.0`, `argon2-cffi 25.1.0` verified installed |
| **Admin Web UI** | Server-rendered HTML/HTMX or static SPA served by FastAPI on `/admin` | Zero external Node runtime required in portable ZIP |
| **Testing / QA** | `pytest`, `httpx`, `ruff`, `mypy`/`pyright` | `pytest 9.1.1`, `httpx 0.28.1` verified installed |

---

## 5. V2.0 Extensibility Without V1.0 Compromise
* When V2.0 (trading & financial writes) is authorized after the 6-month milestone:
  * A new `TradingWriteService` and `BalanceWriteService` plug into the Central Service Layer behind **new explicit write permission scopes**, dual-control/idempotency keys, and pre-trade risk guards.
  * Multi-server workers, security gateway, DPAPI secret store, file storage, and client registry remain intact without architectural rewrite.

