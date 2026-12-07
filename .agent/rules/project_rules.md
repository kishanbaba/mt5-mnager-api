# MT5 Manager Gateway — Project Rules

These rules govern all AI agents and contributors working in this repository.

## 1. Authoritative Sources of Truth
1. `docs/01-project-understanding/AI_AGENT_UNDERSTANDING.md` (Product scope, non-negotiable decisions, V1.0 vs V2.0 boundary)
2. `docs/02-technical-reference/mt5manager_python_sdk_mcp_server_blueprint.md` (Initial SDK technical reference)
3. `planning/SDK_METHOD_INVENTORY.md` (Introspected `MT5Manager 5.0.5735` method & symbol inventory)
4. `docs/MASTER_PROJECT_SPECIFICATION.md` (Master architectural & API specification once approved)

Do not overwrite `docs/01-project-understanding/AI_AGENT_UNDERSTANDING.md` or `docs/02-technical-reference/mt5manager_python_sdk_mcp_server_blueprint.md`.

## 2. Non-Negotiable Product Decisions
- **Language:** Python (Windows x64 target)
- **MT5 SDK:** Official MetaQuotes `MT5Manager` package (`mt5manager`)
- **MT5 Servers:** Multiple independent MT5 Manager server connections
- **Storage:** Local file-based storage only (NO PostgreSQL, MySQL, MongoDB, Redis, or any external database)
- **External Interfaces:** REST API (`/api/v1/`), WebSocket + REST event polling, and MCP server
- **Administration:** Local web administration panel (`127.0.0.1` by default)
- **Licensing:** Offline license-key activation (no mandatory online license server)
- **Distribution:** Portable Windows x64 ZIP only (`MT5ManagerGateway_Portable.zip`), no traditional installer in V1.0
- **Release Boundary:** V1.0 is strictly **read-only** monitoring and integration; full trading/financial write operations belong to V2.0 (6+ months future milestone).

## 3. Current Phase Gate
- **Current Stage:** Planning and Architecture Specification (`PROJECT_STATUS.md`).
- **Prohibited Until Explicit Owner Authorization:** Production gateway code in `application/`, `config/`, `tests/`, or `scripts/`, production API endpoints, live MT5 connection workers, MCP server code, admin panel UI, or portable executable packaging.

## 4. SDK & Technical Integrity
- Never invent `MT5Manager` method names, signatures, enum members, or sink callbacks.
- Always use isolated `data_path` directories per `ManagerAPI` instance.
- Never execute server-command methods (`*Request`, `*Update`, `*Delete`, `*Send`, `Dealer*`) inside native sink callbacks (`OnTick`, `OnPositionAdd`, etc.).
- Check `MT5Manager` return values explicitly (`is False`) and inspect `MT5Manager.LastError()`.

## 5. Single Central Service Layer
- REST, WebSocket, and MCP must invoke the same central service and authorization layer. Never duplicate business logic or bypass permissions per interface.

