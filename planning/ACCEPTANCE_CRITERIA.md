# MT5 Manager Gateway — V1.0 Acceptance Criteria

V1.0 is **not complete** and cannot be signed off for release until every criterion below passes verification with recorded evidence.

## 1. Multi-Server Connectivity & Isolation
- [ ] At least 2 independent MT5 Manager server connections operate concurrently, each with an isolated `data_path` and independent lifecycle/error state.
- [ ] Disconnecting, misconfiguring, or crashing Server A's connection does **not** interrupt REST, WebSocket, or MCP operations on Server B.
- [ ] Safe automatic reconnection with bounded exponential backoff recovers subscriptions and updates server health status without duplicating event callbacks.

## 2. Genuine V1.0 Read-Only Security Boundary
- [ ] Static and dynamic route/tool audits confirm **zero** trade execution, order modification, balance/credit adjustment, or user/config write endpoints exist in REST, WebSocket, MCP, or the Admin Panel.
- [ ] Attempting any write/trading action via REST, WebSocket messages, or MCP tool calls returns a structured rejection (`403`/`404`/`405` or MCP error) and executes zero SDK write methods.

## 3. Customer, Account, Group & Server Data Isolation
- [ ] **Cross-Client Isolation:** Client A cannot query accounts, positions, orders, deals, or reports belonging to Client B (verified via automated negative tests).
- [ ] **Cross-Server Isolation:** Client authorized only for `server_a` receives `403 Forbidden` (or filtered omission) for `server_b` resources and events.
- [ ] **WebSocket/Polling Re-Authorization:** Revoking a client's key or removing a group/login from its permissions stops event delivery on active WebSocket connections immediately on the next permission check.
- [ ] **Group Membership Sync:** When an MT5 user moves from an authorized group to an unauthorized group, subsequent queries and events deny access for that client.
- [ ] **Parameter Tampering Resistance:** Supplying unauthorized `login`, `group`, or `server_id` in query strings, path params, JSON bodies, WebSocket subscribe frames, or MCP arguments is rejected server-side.

## 4. SDK Integration & Historical Reporting Accuracy
- [ ] All V1.0 REST/MCP/Report operations use verified `MT5Manager` SDK methods; `False` return values are never silently treated as empty success and always inspect `MT5Manager.LastError()`.
- [ ] Native sink callbacks perform zero server-command calls (`*Request`, `*Update`, etc.) and enqueue events safely from the SDK network thread.
- [ ] Historical reports (realized P&L, trading volume, deal history) query authoritative MT5 deal/daily/account data rather than local event logs.
- [ ] Financial metrics (`balance`, `credit`, `equity`, `floating_pnl`, `realized_pnl`, `margin`, `free_margin`, `margin_level`) are returned distinctly without conflation.

## 5. Real-Time Event Engine Reliability
- [ ] Events include monotonic per-server sequence numbers (`seq`), unique `event_id`, and UTC timestamps.
- [ ] Bounded queues and backpressure protect gateway memory when a subscriber disconnects or falls behind (`slow consumer` policy drops/disconnects safely without blocking MT5 callbacks).
- [ ] Reconnecting WebSocket and REST polling clients can recover missed non-tick events within the configured retention window without silent corruption.

## 6. Central Service Layer & Interface Parity
- [ ] REST, WebSocket, and MCP invoke the exact same central service and authorization modules.
- [ ] OpenAPI/Swagger documentation accurately matches all `/api/v1/` endpoints and schemas.

## 7. Security, Credential Protection & Local Storage
- [ ] Zero external databases are required or bundled.
- [ ] MT5 Manager passwords are encrypted via Windows DPAPI and never appear in API responses, MCP outputs, WebSocket payloads, logs, or unencrypted exports.
- [ ] API keys are stored only as cryptographic hashes (never plaintext).
- [ ] Local configuration writes are atomic, file-locked, schema-validated, backed up, and recoverable from simulated crash/corruption tests.
- [ ] Audit logs record auth attempts, permission denials, client/permission edits, server config edits, and connection state transitions without leaking secrets.

## 8. Local Administration Panel & Offline Licensing
- [ ] Local web admin panel binds to `127.0.0.1` by default and exposes all 11 required sections (Dashboard, MT5 servers, Connection status, API clients, Permissions, Subscriptions, License status, Settings, Security logs, App logs, Backup/recovery).
- [ ] Offline license verification validates asymmetric cryptographic signatures with zero outbound network calls and enforces configured license limits/expiry policy.

## 9. Portable Distribution & Clean-Machine Validation
- [ ] `MT5ManagerGateway_Portable.zip` extracts cleanly onto a clean supported Windows x64 desktop and Windows Server VM (no pre-installed Python or external DB) and starts via the provided launcher.
- [ ] Dependency inventory, pinned versions, third-party license notices, SBOM, vulnerability scan, and MetaQuotes redistribution verification are complete.

