# MT5 Manager Gateway — Project Status

**Current Stage:** Planning and Architecture Specification  
**Coding Authorization:** **NOT YET AUTHORIZED** (Awaiting project-owner specification approval)

## Approved Product Decisions
- Multiple MT5 Manager servers (official `MT5Manager` Python SDK).
- Windows x64 primary platform.
- Portable ZIP distribution only (`MT5ManagerGateway_Portable.zip`); no traditional installer in V1.0.
- REST API (`/api/v1/`), WebSocket + REST polling, and MCP server sharing one central service & authorization layer.
- Local file-based storage only (no external databases).
- Local web administration panel (`127.0.0.1` default).
- Offline asymmetric license-key activation.
- V1.0 is strictly **read-only** monitoring, reporting, market data, and event streaming.
- V2.0 full trading & financial operations deferred to a future milestone after six months.

## Current Phase Progress
- [x] Folder structure initialized (`application/`, `config/`, `tests/`, `scripts/` reserved empty)
- [x] Local Python (`3.14.4` x64) and `mt5manager` (`5.0.5735`) SDK introspected & documented (`planning/SDK_METHOD_INVENTORY.md`)
- [x] System, Multi-Server, Security, and Storage architectures specified
- [x] REST API (36 endpoints), WebSocket protocol, and MCP Server (18 tools) specified
- [x] Roadmap, Testing Strategy, Coding Standards, Offline Licensing, and Portable Packaging documented
- [x] Master Project Specification, Feature Matrix, Open Decisions, and Acceptance Criteria completed
- [ ] Live MT5 server verification items (`OD-15`)
- [ ] Project-owner resolution of `planning/OPEN_DECISIONS.md`
- [ ] Explicit project-owner authorization to start Phase 1 implementation

## Not Yet Authorized
- Gateway application code (`application/`), configuration templates (`config/`), automated tests (`tests/`), or build scripts (`scripts/`).
- Production REST, WebSocket, MCP, Admin Panel, or MT5 connection workers.
- Trading execution operations (excluded from V1.0 entirely).
- Portable ZIP executable packaging.

