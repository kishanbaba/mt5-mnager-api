# Testing Strategy — MT5 Manager Gateway

**Status:** Specification (Planning Phase)  
**Target Framework:** `pytest`, `httpx` (FastAPI ASGI TestClient + WebSocket client), `ruff`, `mypy`/`pyright`.

---

## 1. Test Pyramid & Coverage Domains

| Category | Scope | Environment |
|---|---|---|
| **1. Unit Tests** | Storage atomic writes, DPAPI wrapper mocks/live Win32, scope wildcard matcher, rate limiter, Ed25519 license verifier, P&L/volume math, event normalizer | Offline (`pytest`) |
| **2. Integration Tests** | Central Service Layer + FastAPI REST + WebSocket + MCP adapters with mock/fake MT5 worker | Offline (`pytest` + `httpx`) |
| **3. SDK Integration Tests** | Real `MT5Manager.ManagerAPI(data_path)` connect/disconnect, `LastError()`, `PumpModes`, `UserRequest*`, `DealRequestPage`, `PositionSubscribe`, `TickSubscribe`, reconnect | Staging MT5 Server (**SDK verification required**) |
| **4. Multi-Server Tests** | 2+ simultaneous MT5 servers; kill/disconnect Server A worker and assert Server B continues uninterrupted with zero event cross-talk | Staging Multi-Server |
| **5. Security Tests** | Auth bypass attempts, malformed keys, expired/revoked keys, IP spoof (`X-Forwarded-For` from untrusted peer), oversized payloads, read-only route audit (assert no POST/PUT/DELETE/PATCH trading routes exist) | Offline + Staging |
| **6. Data Isolation Tests** | Client A vs Client B across groups, logins, and servers; ticket enumeration (`DealRequest(ticket)` belonging to Client B); live WS delivery termination immediately upon permission revocation or user group move | Offline + Staging |
| **7. Recovery & Storage Tests** | Simulated crash mid-config write (`.tmp` leftover), corrupt primary `.json` fallback to `.bak1`, truncated WAL tail line recovery, backup export/import (confirm zero plaintext passwords in export) | Offline (`pytest`) |
| **8. Portable Packaging Tests** | Fresh extraction of `MT5ManagerGateway_Portable.zip` on clean Windows Desktop & Windows Server x64 VMs (no system Python installed), DLL load verification, offline license activation, startup/shutdown scripts | Clean Windows VMs |

---

## 2. Mandatory Automated Security & Isolation Assertions

1. **Zero Write Route/Tool Gate (CI Check):**
   - Inspect FastAPI `app.routes` and assert only `GET` / `HEAD` / `OPTIONS` exist under `/api/v1/`.
   - Inspect MCP `list_tools()` and assert every tool has `readOnlyHint=True` and none match trading/balance/user-mutation names.
   - Inspect Worker RPC dispatch table and assert zero `Dealer*`, `OrderAdd*`, `PositionUpdate*`, `UserAdd*`, etc. handlers exist.
2. **Cross-Tenant Leakage Matrix:**
   - Every new REST endpoint, WebSocket channel, and MCP tool MUST ship with a negative isolation test proving Client A receives `403`/`404`/empty-filtered result when requesting Client B's `server_id`, `group`, `login`, or `ticket`.
3. **Secret Scrubbing Check:**
   - Run automated assertions over captured logs (`application`, `security`, `connection`) and API error responses after injecting sentinel passwords to confirm zero secret leakage.

