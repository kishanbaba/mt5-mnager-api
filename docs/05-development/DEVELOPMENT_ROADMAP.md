# Development Roadmap — MT5 Manager Gateway

**Current Stage:** Phase 0 — Planning & Technical Specification (Coding NOT Yet Authorized)

---

## Release Milestones Overview

| Milestone | Scope | Target Timeline | Authorization Status |
|---|---|---|---|
| **Phase 0** | Architecture, SDK Inventory, Security & API Specs | Current | In progress (awaiting owner sign-off) |
| **V1.0** | Read-Only Monitoring, REST, WebSocket, MCP, Admin Panel, Offline Licensing, Portable ZIP | Immediate post-approval build | **Pending owner approval** |
| **V2.0** | Full Trading & Financial Write Operations (orders, positions, balance/credit, user management) | Future milestone (after 6 months) | **Strictly deferred / Not authorized** |

---

## Recommended V1.0 Implementation Phases

### Phase 1: Live SDK Validation & Foundation Harness
- **Exit Gate:** Owner resolves `OD-14` / `OD-15` via live MT5 test server verification.
- Tasks:
  1. Pin Python dependencies (add official `mcp` SDK, `ruff`, `mypy`/`pyright`, `pytest-asyncio`, `pywin32` if needed).
  2. Validate live `MT5Manager.ManagerAPI` pump modes, sink callback signatures (`OrderSubscribe`, `DealSubscribe`, `UserAccountSubscribe`), `MTAccount` vs `MTUser` fields, and multi-instance vs subprocess stability.
  3. Build local file storage layer (`ConfigStore`, `SecretStore` DPAPI, atomic writes, file locks, schema migrations, backups).

### Phase 2: Multi-Server Connection Engine & Security Gateway
- Tasks:
  1. Implement `WorkerSupervisor` and isolated MT5 server worker subprocesses with unique `data_path`s, safe reconnect backoff, and read-only worker RPC dispatch.
  2. Implement `ClientRegistry`, API key hashing, `AuthorizationService` (server/group/login/capability scope checks), IP allowlisting, rate limiting, and security audit logging.

### Phase 3: Central Service Layer & Read-Only REST API (`/api/v1/`)
- Tasks:
  1. Implement central services (`ServerReadService`, `AccountService`, `TradingReadService`, `MarketDataService`).
  2. Expose all 36 read-only `/api/v1/` REST routes with Pydantic v2 schemas and OpenAPI docs.
  3. Enforce automated negative tests verifying zero write paths and zero cross-customer leakage.

### Phase 4: Real-Time Event Engine, WebSocket & REST Polling
- Tasks:
  1. Implement thread-safe sink queues inside workers -> IPC -> Gateway Event Normalizer & monotonic sequence assigner.
  2. Implement disk-backed non-tick event recovery WAL (`data/event_recovery/`), `/api/v1/events/poll`, and `/ws/v1/events` with per-event re-authorization and slow-consumer protection.

### Phase 5: Authoritative Reporting & MCP Server
- Tasks:
  1. Implement `ReportingService` (account summary, group summary, P&L, volume, daily reports) backed strictly by MT5 historical/live APIs + NumPy aggregation.
  2. Implement MCP Server exposing the 18 read-only tools, 3 resources, and 2 prompts over the shared Central Service Layer.

### Phase 6: Local Administration Panel & Offline Licensing
- Tasks:
  1. Implement local web Admin Panel (`127.0.0.1` default) with all 11 required sections.
  2. Implement Ed25519 offline license verification and enforce owner-approved commercial policy rules (`OD-04`–`OD-07`).

### Phase 7: Hardening, Security Audit & Portable Windows x64 Packaging
- Tasks:
  1. Execute full `TESTING_STRATEGY.md` suite (isolation, recovery, load, fuzz/security).
  2. Complete dependency inventory, SBOM, vulnerability scan, and MetaQuotes native DLL redistribution confirmation (`OD-09`).
  3. Package `MT5ManagerGateway_Portable.zip` and validate on clean Windows 10/11 x64 and Windows Server x64 VMs.

