# MT5 Manager Gateway (V1.0 Read-Only)

Commercial-grade, portable Windows x64 Python gateway connecting multiple MetaTrader 5 Manager servers via MetaQuotes' official `MT5Manager` SDK (`ManagerAPI`), exposing unified **read-only** **REST (`/api/v1/`)**, **WebSocket (`/ws/v1/events`)**, and **MCP (`stdio`)** interfaces with centralized deny-first customer data isolation, local DPAPI/file storage, a local HTTPS administration panel (`https://127.0.0.1:8443/admin` with TOTP), and perpetual offline Ed25519 licensing.

> **Status:** V1.0 implementation, automated testing, and `dist/MT5ManagerGateway_Portable.zip` packaging complete. See [PROJECT_STATUS.md](PROJECT_STATUS.md), [TEST_RESULTS.md](TEST_RESULTS.md), and [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md).

## Quick Commands (Development)
```powershell
# Run full automated test suite (18 tests)
python -m pytest -v

# Run local diagnostics
$env:PYTHONPATH="application"; python -m mt5_gateway doctor

# Build portable distribution ZIP (dist/MT5ManagerGateway_Portable.zip)
powershell -ExecutionPolicy Bypass -File scripts\build_portable_zip.ps1
```

## Documentation Suite

- **Status & Trackers:** [PROJECT_STATUS.md](PROJECT_STATUS.md) | [IMPLEMENTATION_PROGRESS.md](IMPLEMENTATION_PROGRESS.md) | [TEST_RESULTS.md](TEST_RESULTS.md) | [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) | [OPEN_DECISIONS.md](planning/OPEN_DECISIONS.md)
- **Master & Architecture Specs:** [MASTER_PROJECT_SPECIFICATION.md](docs/MASTER_PROJECT_SPECIFICATION.md) | [SYSTEM_ARCHITECTURE.md](docs/03-architecture/SYSTEM_ARCHITECTURE.md) | [MULTI_SERVER_ARCHITECTURE.md](docs/03-architecture/MULTI_SERVER_ARCHITECTURE.md) | [SECURITY_ARCHITECTURE.md](docs/03-architecture/SECURITY_ARCHITECTURE.md) | [DATA_STORAGE_ARCHITECTURE.md](docs/03-architecture/DATA_STORAGE_ARCHITECTURE.md)
- **API & Protocol Specs:** [REST_API_SPECIFICATION.md](docs/04-api/REST_API_SPECIFICATION.md) | [WEBSOCKET_EVENT_SPECIFICATION.md](docs/04-api/WEBSOCKET_EVENT_SPECIFICATION.md) | [MCP_TOOL_SPECIFICATION.md](docs/04-api/MCP_TOOL_SPECIFICATION.md)
- **SDK & OD-15 Validation:** [SDK_METHOD_INVENTORY.md](planning/SDK_METHOD_INVENTORY.md) | [OD15_LIVE_SDK_VALIDATION_REPORT.md](docs/02-technical-reference/OD15_LIVE_SDK_VALIDATION_REPORT.md) | [OD15_CALLBACK_SIGNATURES.md](docs/02-technical-reference/OD15_CALLBACK_SIGNATURES.md) | [OD15_PUMP_MODE_AND_FIELDS.md](docs/02-technical-reference/OD15_PUMP_MODE_AND_FIELDS.md) | [OD15_MULTISERVER_VALIDATION.md](docs/02-technical-reference/OD15_MULTISERVER_VALIDATION.md)
- **Release & Operator Guides:** [INSTALLATION_AND_STARTUP_GUIDE.md](docs/08-release-guides/INSTALLATION_AND_STARTUP_GUIDE.md) | [ADMINISTRATION_GUIDE.md](docs/08-release-guides/ADMINISTRATION_GUIDE.md) | [SECURITY_GUIDE.md](docs/08-release-guides/SECURITY_GUIDE.md) | [TROUBLESHOOTING_GUIDE.md](docs/08-release-guides/TROUBLESHOOTING_GUIDE.md) | [RELEASE_NOTES_V1.md](docs/08-release-guides/RELEASE_NOTES_V1.md)
