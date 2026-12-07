# MT5 Manager Gateway

Commercial-grade, portable Windows x64 Python gateway connecting multiple MetaTrader 5 Manager servers via MetaQuotes' official `MT5Manager` SDK, exposing unified **read-only (V1.0)** **REST**, **WebSocket**, and **Model Context Protocol (MCP)** interfaces with strict customer data isolation, local file storage, a local web administration panel, and offline licensing.

> **Current Stage:** Planning & Architecture Specification (`PROJECT_STATUS.md`). Coding has **not** yet been authorized.

## Key Documentation

- **Project Context & Reference (Source Material):**
  - [AI Agent Understanding](docs/01-project-understanding/AI_AGENT_UNDERSTANDING.md)
  - [MT5Manager Python SDK Blueprint](docs/02-technical-reference/mt5manager_python_sdk_mcp_server_blueprint.md)
- **Master Specification:**
  - [Master Project Specification](docs/MASTER_PROJECT_SPECIFICATION.md)
- **Architecture:**
  - [System Architecture](docs/03-architecture/SYSTEM_ARCHITECTURE.md)
  - [Multi-Server Architecture](docs/03-architecture/MULTI_SERVER_ARCHITECTURE.md)
  - [Security Architecture](docs/03-architecture/SECURITY_ARCHITECTURE.md)
  - [Data Storage Architecture](docs/03-architecture/DATA_STORAGE_ARCHITECTURE.md)
- **API & Protocol Specifications (V1.0 Read-Only):**
  - [REST API Specification (`/api/v1/`)](docs/04-api/REST_API_SPECIFICATION.md)
  - [WebSocket Event Specification (`/ws/v1/events`)](docs/04-api/WEBSOCKET_EVENT_SPECIFICATION.md)
  - [MCP Tool Specification](docs/04-api/MCP_TOOL_SPECIFICATION.md)
- **Development, Licensing & Release:**
  - [Development Roadmap](docs/05-development/DEVELOPMENT_ROADMAP.md)
  - [Testing Strategy](docs/05-development/TESTING_STRATEGY.md)
  - [Coding Standards](docs/05-development/CODING_STANDARDS.md)
  - [Offline License Specification](docs/06-licensing/OFFLINE_LICENSE_SPECIFICATION.md)
  - [Portable Packaging (`MT5ManagerGateway_Portable.zip`)](docs/07-release/PORTABLE_PACKAGING.md)
- **Planning & SDK Verification:**
  - [Verified SDK Method Inventory (`mt5manager 5.0.5735`)](planning/SDK_METHOD_INVENTORY.md)
  - [Feature Matrix](planning/FEATURE_MATRIX.md)
  - [Open Decisions](planning/OPEN_DECISIONS.md)
  - [V1.0 Acceptance Criteria](planning/ACCEPTANCE_CRITERIA.md)
