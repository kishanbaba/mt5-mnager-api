MT5 Manager Gateway

AI Agent Understanding Document

Document type: Project context and development guidance
Project: MT5 Manager Gateway
Initial package: MT5ManagerGateway_Portable.zip
Initial release: V1.0 — Monitoring & Integration Gateway
Future release: V2.0 — Full Trading Gateway
Status: Planning and specification phase. Coding has not yet been authorized.

⸻

1. Purpose of This Document

This document explains the MT5 Manager Gateway project to AI agents and software development tools.

Any AI agent working on this project must read and understand this document before proposing architecture changes, writing code, generating files, or implementing features.

The purpose is to ensure that:

* All agents understand the same project objectives.
* Initial-release features are not confused with future features.
* Security requirements are followed consistently.
* MT5 Manager SDK usage is technically correct.
* No agent independently changes important product decisions.
* The system remains maintainable, portable, secure, and suitable for commercial distribution.

This document is project context, not permission to start coding.

2. Product Overview

MT5 Manager Gateway is a Python-based software gateway that connects to one or more MetaTrader 5 trading servers through MetaQuotes’ official Python Manager API package, MT5Manager.

It exposes controlled access to MT5 Manager functionality through three integration interfaces:

1. REST API
2. WebSocket real-time communication
3. Model Context Protocol (MCP) server

The gateway is intended to connect MT5 Manager infrastructure with external applications such as:

* CRM systems
* Risk Desk applications
* Trading management platforms
* Reporting dashboards
* Business intelligence systems
* AI agents and automation platforms
* Other authorized software applications

The gateway must keep MT5 Manager server credentials and connections under the control of its local administrator.

External applications must never receive or modify the underlying MT5 Manager credentials.

3. Core Product Principles

Every implementation decision must follow these principles.

3.1 Security first

Security is a fundamental requirement, not an optional feature.

3.2 Multiple MT5 servers

The gateway must support multiple independent MT5 Manager server connections.

3.3 One central business logic layer

REST, WebSocket, and MCP must use the same internal service and authorization layers.

Do not implement separate business logic for each interface.

3.4 Customer data isolation

An API client must only access the MT5 servers, accounts, groups, and information explicitly assigned to it.

3.5 No external database

The product must use local file-based storage. Do not introduce PostgreSQL, MySQL, MongoDB, Redis, or another external database as a product requirement.

3.6 Portable distribution

The initial product must be distributed as a portable ZIP package.

3.7 Future expansion

The architecture must allow full trading functionality to be added after the initial six-month period without redesigning the entire gateway.

4. Confirmed Product Decisions

These decisions are approved and must not be changed by an AI agent without explicit authorization.

Area	Confirmed decision
Product	MT5 Manager Gateway
Programming language	Python
MT5 integration	Official MetaQuotes MT5Manager package
MT5 servers	Multiple
Initial distribution	Portable ZIP only
Package name	MT5ManagerGateway_Portable.zip
REST API	Required
Real-time communication	WebSocket and REST polling
AI integration	MCP server
Storage	Local files only
Administration	Local web-based administration panel
Licensing	Offline license-key activation
Initial trading scope	Read-only
Full trading functionality	Future milestone after six months
Primary platform	Windows x64
Coding status	Not yet authorized

5. Release Scope

5.1 V1.0 — Monitoring & Integration Gateway

The first release must focus on secure MT5 connectivity, account monitoring, reporting, market data, and external integrations.

Included functionality

MT5 connection management

* Configure multiple MT5 Manager servers.
* Connect and disconnect independently.
* Monitor connection status.
* Handle connection failures.
* Reconnect safely.
* Isolate server-specific failures.

Account and user information

* Retrieve account information.
* Retrieve account balance and equity.
* Retrieve credit and other available account metrics.
* Retrieve account group information.
* List accounts by authorized group.
* Retrieve user information.
* Read user and group information where supported by the SDK.

Trading information

* Retrieve current open positions.
* Retrieve available order information.
* Retrieve historical deals.
* Monitor position changes.
* Monitor position openings and closures.
* Retrieve trading history.

These are monitoring and read operations. They do not authorize the gateway to execute trades.

Market data

* Retrieve symbols.
* Retrieve available price information.
* Subscribe to supported price and tick events.
* Provide real-time price information through WebSocket.

Reporting

* Account balance reports.
* Equity reports.
* Floating profit/loss reports.
* Realized profit/loss reports.
* Open position reports.
* Historical trading reports.
* Trading volume reports.
* Account and group summaries.

Real-time communication

* WebSocket event streaming.
* REST event polling.
* Account-specific subscriptions.
* Group-specific subscriptions.
* Server-specific event isolation.
* Connection status notifications.

Integration

* REST API.
* WebSocket.
* MCP server.
* API documentation.
* OpenAPI/Swagger documentation.

Administration

* Local administration panel.
* MT5 server configuration.
* API client management.
* Permission management.
* License status.
* Connection monitoring.
* Security and application logs.

5.2 Explicitly excluded from V1.0

The following operations must not be implemented as accessible operations in the initial release:

* Opening market trades.
* Closing positions.
* Partially closing positions.
* Modifying positions.
* Modifying stop loss or take profit.
* Creating pending orders.
* Modifying or deleting pending orders.
* Depositing or withdrawing funds.
* Modifying account credit.
* Other financial or trading write operations.

Do not expose these operations through REST, WebSocket commands, MCP tools, or the administration panel.

The initial product must have a genuine read-only security boundary, not merely hide trading buttons.

5.3 V2.0 — Future Trading Gateway

Full trading functionality is planned for a future milestone after the first six months.

Potential future capabilities include:

* Open trades.
* Close positions.
* Partial close.
* Modify positions.
* Modify SL and TP.
* Create pending orders.
* Modify and cancel pending orders.
* Deposit and withdrawal operations.
* Credit operations.
* Additional trading administration.

These capabilities require a separate implementation phase, permissions, testing, safeguards, and release approval.

Do not implement V2.0 functionality during V1.0 development.

6. Overall Architecture

The gateway should use a modular, layered architecture.

Conceptually:

                 EXTERNAL APPLICATIONS
                          |
          +---------------+---------------+
          |               |               |
         REST          WebSocket          MCP
          |               |               |
          +---------------+---------------+
                          |
                 SECURITY GATEWAY
                          |
             AUTHENTICATION / AUTHORIZATION
                          |
                 CENTRAL SERVICE LAYER
                          |
       +------------------+------------------+
       |                  |                  |
  MT5 Connection      Reporting          Event Engine
     Manager           Service             |
       |                  |                 |
       +------------------+-----------------+
                          |
                 MULTI-SERVER ENGINE
                          |
             +------------+------------+
             |            |            |
          Server A     Server B     Server C
             |            |            |
             +------------+------------+
                          |
                 OFFICIAL MT5Manager SDK

This is a logical architecture. The final implementation structure must be documented and tested before release.

6.1 Central service layer

All external interfaces must call the same internal services.

For example:

* REST account request → Account Service.
* MCP account request → Account Service.
* Internal reporting request → Account Service or Reporting Service.

This ensures consistent validation, authorization, error handling, and audit logging.

6.2 Multi-server architecture

Each configured MT5 server must have its own:

* Connection settings.
* Protected credentials.
* Manager API session.
* Local SDK data directory.
* Connection state.
* Error handling.
* Event subscriptions.
* Recovery process.

A failure on one MT5 server must not unnecessarily interrupt other configured servers.

Use unique data_path directories for concurrent MT5 Manager instances.

Consider dedicated worker processes for native SDK session isolation and fault recovery.

7. MT5 Manager SDK Rules

The official MetaQuotes Python package is MT5Manager.

The original technical blueprint supplied with this project provides important SDK usage rules.

AI agents must respect the following:

7.1 Platform

The documented package environment uses Windows x86-64 CPython wheels.

The native extension and its dependencies must be verified in the actual target environment.

7.2 Main interfaces

The SDK documents:

* MT5Manager.ManagerAPI(data_path: str = "")
* MT5Manager.AdminAPI(data_path: str = "")

Use the correct interface for the required operation and available SDK functionality.

7.3 Entity construction

MT5 entity objects must be constructed with the active API instance where required.

Example:

user = MT5Manager.MTUser(manager)

Do not assume entity constructors work without an API instance.

7.4 Properties

Use the Python properties exposed by the SDK for object fields, such as:

* user.Name
* user.Group
* user.Leverage
* user.Rights
* user.Balance

7.5 Error handling

The SDK blueprint documents that API failures generally return False rather than raising Python exceptions.

Inspect MT5Manager.LastError() immediately after a failed SDK operation.

It provides:

* Internal error code.
* Native return code.
* Description.

The gateway must convert native errors into safe, structured application errors.

Never silently treat a failed SDK request as a successful empty result.

7.6 Pumping modes

Pump mode 0 is suitable for direct stateless requests.

When using pump mode 0, do not assume local caches are synchronized. Use direct request methods where appropriate.

Real-time subscriptions require the appropriate pump flags.

7.7 Event callbacks

MT5 event sinks use the documented callback method names and signatures.

Callbacks execute on a network thread.

Never execute server-command methods inside native event callbacks.

Callbacks should only perform safe local operations such as:

* Copying required event data.
* Adding events to a thread-safe queue.
* Logging safe event metadata.

A separate event processor must perform normalization, authorization filtering, and delivery.

7.8 API coverage verification

The supplied SDK blueprint is not a complete official API reference.

Before claiming complete MT5 Manager API coverage, the development agent must:

1. Inspect the actual installed SDK version.
2. Inspect available public methods and classes.
3. Inspect supported enums and event sinks.
4. Verify method signatures.
5. Identify ManagerAPI versus AdminAPI functionality.
6. Build a method coverage matrix.
7. Test each implemented operation against the installed SDK.

Never invent SDK methods or assume a method exists because a similar method exists in another API version.

8. REST API Requirements

The REST API is the main integration interface for CRM, Risk Desk, and external software.

Use versioned endpoints, for example:

/api/v1/

Expected API modules:

* System health.
* MT5 server connections.
* Users and accounts.
* Groups.
* Positions.
* Orders.
* Deals and history.
* Symbols.
* Market prices.
* Reports.
* Events.
* API client information where appropriate.

All V1.0 endpoints must be read-only.

Use consistent:

* JSON response structures.
* Error response structures.
* Input validation.
* Pagination.
* Filtering.
* Date-range handling.
* Authentication.
* Authorization.
* Audit logging.

Publish complete API documentation.

Do not claim an endpoint is supported until its underlying SDK operation has been verified.

9. WebSocket and Real-Time Event Requirements

Real-time communication is a core product feature.

The gateway must provide real-time updates without exposing another customer’s data.

9.1 Event types

Where supported by the installed SDK, the event engine should handle:

* Position opened.
* Position updated.
* Position closed.
* Partial position close.
* Order added.
* Order updated.
* Order removed.
* Deal executed.
* Balance changes observed.
* Account or user changes.
* Price and tick updates.
* Symbol changes.
* MT5 connection state changes.

Distinguish between a deal execution, a position update, and a balance adjustment. These are not interchangeable events.

9.2 Event processing

Use this architecture:

MT5 Native Callback
        |
        v
Thread-Safe Event Queue
        |
        v
Event Normalization
        |
        v
Server / Account / Group Identification
        |
        v
Authorization Filtering
        |
        v
Subscriber Router
        |
        +-------- WebSocket
        |
        +-------- REST Polling
        |
        +-------- MCP Event Tools

9.3 Subscriber isolation

A client must only receive events for accounts and groups assigned to it.

For every event, validate:

* Which MT5 server generated it.
* Which account it belongs to.
* Which group it belongs to.
* Which client is subscribed.
* Whether the client is still authorized.

Do not trust account or group IDs supplied by the subscribing client without checking server-side permissions.

Recheck authorization during event delivery, not only when the subscription is created.

9.4 Reliability

Design for:

* Event identifiers.
* Timestamps.
* Sequence numbers where possible.
* Heartbeats.
* Reconnection.
* Duplicate detection.
* Bounded queues.
* Backpressure.
* Event recovery.
* At-least-once delivery where appropriate.

Do not promise exactly-once delivery without a proven mechanism.

Historical MT5 deal data must remain the authoritative source for historical trading reports. An event stream is not a substitute for complete history.

10. MCP Server Requirements

MCP provides an interface for AI agents to discover and use gateway capabilities.

The MCP server must use the same service layer and security rules as REST.

It must not bypass client permissions.

10.1 MCP capabilities

The V1.0 MCP server should expose read-only tools for:

* Health checks.
* Server connection status.
* User/account information.
* Group information.
* Account lists.
* Open positions.
* Order information.
* Historical deals.
* Symbols.
* Market prices.
* Profit/loss reports.
* Account summaries.
* Event polling.

Potential tool naming examples:

mt5_health_check
mt5_list_servers
mt5_get_user
mt5_list_users_by_group
mt5_get_positions
mt5_get_orders
mt5_get_user_deals
mt5_get_symbols
mt5_get_tick
mt5_get_profit_loss
mt5_get_account_summary
mt5_poll_events

These are proposed tool names, not a claim that the SDK already exposes identical methods.

10.2 MCP restrictions

V1.0 must not expose write-capable tools such as:

* mt5_open_trade
* mt5_close_position
* mt5_balance_operation
* mt5_create_user
* mt5_update_user
* mt5_change_user_password

Even if the original technical blueprint contains examples of these operations, they are outside the approved initial-release scope.

10.3 AI agent safety

MCP tool descriptions must clearly explain:

* What the tool reads.
* Which server it accesses.
* Which account or group scope applies.
* What the returned fields mean.
* Whether the information is live or historical.
* Any limitations or errors.

AI agents must not infer that they have trading authority simply because they can retrieve trading information.

11. Security Architecture

Security must be enforced centrally.

11.1 API client authentication

Use a locally managed API client registry.

Each client should have:

* Client ID.
* Securely generated API key.
* Hashed API key storage.
* Active/inactive status.
* Assigned MT5 servers.
* Authorized accounts and groups.
* Read permissions.
* Rate limits.
* Expiration and revocation controls.

Never store plaintext API keys.

11.2 Authorization

Use server-side permission checks.

A client must not be able to expand its access by changing:

* Account login.
* Group name.
* MT5 server identifier.
* Subscription parameters.
* API request parameters.

All requested resources must be checked against the client’s assigned permissions.

11.3 Network security

Implement:

* HTTPS/TLS.
* IP allowlisting.
* Rate limiting.
* Request-size limits.
* Secure WebSocket authentication.
* Safe CORS configuration.
* Trusted proxy configuration where applicable.

IP allowlisting is not a substitute for authentication.

Bind local administration to localhost by default. Remote administration must require explicit secure configuration.

11.4 Credential protection

MT5 Manager credentials must remain local to the gateway.

Use OS-backed protection such as Windows DPAPI where appropriate.

Do not expose passwords through:

* API responses.
* MCP tools.
* WebSocket messages.
* Application logs.
* Error messages.
* Configuration exports.

11.5 Audit logging

Maintain local audit records for:

* Authentication attempts.
* Authorization failures.
* API client changes.
* Permission changes.
* Server configuration changes.
* Connection events.
* Administrative actions.
* Sensitive data access where appropriate.

Do not log secrets.

11.6 V1.0 read-only boundary

The first release must not contain an accessible trading or financial write path.

This restriction must be enforced in service logic and permissions, not just the UI.

12. Local File Storage

No external database is permitted for the product.

Use a controlled local file-storage design.

Proposed logical layout:

MT5ManagerGateway/
│
├── application/
│   └── MT5ManagerGateway.exe
│
├── config/
│   ├── application.json
│   ├── servers.json
│   ├── clients.json
│   └── permissions.json
│
├── secure/
│   └── protected_secrets.dat
│
├── data/
│   ├── server_a/
│   ├── server_b/
│   └── event_recovery/
│
├── logs/
│   ├── application/
│   ├── security/
│   └── connection/
│
├── certificates/
├── backups/
└── documentation/

This is a proposed layout and may be refined during architecture design.

File-storage requirements:

* Atomic writes.
* File locking.
* Safe concurrent access.
* Backup and restore.
* Log rotation.
* Configuration validation.
* Versioned configuration migrations.
* File permissions.
* Corruption detection and recovery.

Do not use local event files as a replacement for authoritative MT5 trading history.

Keep storage behind a modular storage interface so future changes do not require rewriting API logic.

13. Administration Panel

The product must include a local web-based administration panel.

Expected sections:

1. Dashboard.
2. MT5 server configuration.
3. Connection status.
4. API clients.
5. Client permissions.
6. Subscription configuration where applicable.
7. License activation and status.
8. Application settings.
9. Security logs.
10. Application logs.
11. Backup and recovery.

The default administration address should be localhost, for example:

http://127.0.0.1:<configured-port>/admin

The exact port and authentication design remain to be finalized.

The administration panel must not expose MT5 credentials to ordinary API clients.

14. Licensing and Activation

The product requires offline license-key activation.

There must be no mandatory online license server or recurring online validation requirement in the approved offline model.

Proposed technical direction:

* License file or license key.
* Digitally signed license data.
* Asymmetric signature verification.
* Vendor private signing key kept securely outside the distributed application.
* Public verification key embedded in the application.
* Local signature verification.

Possible license attributes:

* License ID.
* Customer identity.
* Product edition.
* Expiry date, if applicable.
* Maximum MT5 server connections.
* Feature entitlements.
* Machine activation information.
* License status.

The following business policies still require approval:

* Machine binding.
* Number of activations.
* Rehosting or machine transfer.
* License duration.
* Expiry behavior.
* Product editions.

Do not invent these commercial terms.

Offline validation also means immediate remote revocation cannot be guaranteed.

15. Portable Distribution

The initial product must be delivered as:

MT5ManagerGateway_Portable.zip

Expected contents:

* Gateway executable.
* Required runtime dependencies.
* Configuration templates.
* Local administration panel assets.
* Startup script.
* Shutdown script.
* Documentation.
* License activation instructions.
* Optional Windows service management helper.

Customer workflow:

1. Download the ZIP.
2. Extract it to a suitable folder.
3. Run the gateway executable.
4. Activate the license.
5. Open the local administration panel.
6. Configure MT5 Manager servers.
7. Create API clients.
8. Assign account and group permissions.
9. Connect CRM, Risk Desk, REST, WebSocket, and MCP clients.

Do not create a traditional installer for the first release.

Support Windows x64 desktop and Windows Server deployment, subject to native SDK compatibility testing.

16. Code Quality and Technology Direction

The planned stack is:

Area	Preferred technology
Language	Python
MT5 integration	Official MT5Manager
REST	FastAPI
Validation	Pydantic
WebSocket	FastAPI WebSocket support
MCP	Official Python MCP SDK
Testing	pytest
Linting	Ruff
Type checking	mypy or Pyright
Documentation	Markdown and OpenAPI
Local storage	Protected files
Packaging	Windows portable executable

These are architectural preferences. Confirm compatibility and dependency versions before implementation.

Code must be:

* Modular.
* Readable.
* Typed where practical.
* Testable.
* Documented.
* Secure by default.
* Maintainable.
* Suitable for third-party security and code review.

17. Testing Requirements

Testing must cover more than whether individual endpoints return HTTP 200.

Required testing areas:

SDK integration

* Connection and disconnection.
* Multiple server instances.
* SDK return values.
* Native error handling.
* Pumping modes.
* Event subscriptions.
* Reconnection.

API

* Input validation.
* Authentication.
* Authorization.
* Pagination.
* Error responses.
* Read-only enforcement.

Data isolation

* Client A cannot read Client B’s account.
* Client A cannot subscribe to Client B’s events.
* Server A data cannot leak into Server B.
* Revoked permissions stop future access and event delivery.
* Group membership changes update access appropriately.

Real-time

* Event delivery.
* Duplicate detection.
* Reconnection.
* Queue overflow.
* Slow subscribers.
* Event recovery.

Storage

* Atomic writes.
* Concurrent writes.
* Backup.
* Restore.
* Corrupt-file handling.
* Configuration migration.

Packaging

* Clean Windows x64 machine test.
* Native DLL and dependency checks.
* Portable extraction and startup.
* Offline activation.
* Desktop and Windows Server testing.

Security

* API key protection.
* Credential protection.
* Permission bypass attempts.
* Unauthorized WebSocket subscriptions.
* MCP authorization.
* Sensitive log inspection.

18. Licensing and Third-Party Dependencies

The product must be suitable for commercial distribution and third-party review.

Maintain:

* Dependency inventory.
* Dependency version pins.
* License notices.
* Software Bill of Materials (SBOM).
* Vulnerability checks.
* Third-party attribution.

Do not assume MetaQuotes SDK or native components can be redistributed freely.

Verify the applicable MetaQuotes distribution and licensing terms before bundling native SDK components in the portable package.

Clearly distinguish:

* Gateway-owned source code.
* MetaQuotes proprietary components.
* Third-party open-source dependencies.
* Customer configuration and credentials.

19. AI Agent Operating Rules

Every AI agent working on this project must follow these rules.

Rule 1 — Understand before implementing

Read this document and relevant project technical references before making changes.

Rule 2 — Do not start coding without authorization

The current project stage is planning and specification.

Do not generate production source code until explicitly instructed.

Rule 3 — Respect confirmed decisions

Do not change:

* Portable-only distribution.
* Multiple MT5 server support.
* File-only storage.
* REST, WebSocket, and MCP interfaces.
* Offline activation.
* V1.0 read-only scope.
* V2.0 future trading milestone.

Rule 4 — Verify the real SDK

Never invent MT5Manager methods, signatures, enums, or callback names.

Inspect the installed SDK and verify every required method.

Rule 5 — Security is mandatory

Never bypass authorization for convenience.

Never expose credentials.

Never trust client-supplied account or group identifiers without permission checks.

Rule 6 — No hidden trading features

Do not add trading commands to V1.0, including hidden API routes, MCP tools, or administrative operations.

Rule 7 — Shared service layer

REST, WebSocket, and MCP must use shared internal services and authorization.

Rule 8 — Test before declaring completion

Provide tests and evidence for implemented functionality.

Do not claim an operation works merely because code has been generated.

Rule 9 — Document important decisions

When changing architecture, security, storage, SDK integration, or public API behavior, update the relevant documentation.

Rule 10 — Ask before changing product scope

If a requirement is unclear or conflicts with an approved decision, explain the conflict and ask for approval.

Do not silently decide.

20. Development Roadmap

The intended development sequence is:

1. Finalize the master architecture and SDK coverage inventory.
2. Design the multi-server connection engine.
3. Implement local security and file storage.
4. Implement read-only REST APIs.
5. Implement real-time event processing, WebSocket, and REST polling.
6. Implement reporting.
7. Implement the MCP server.
8. Implement the local administration panel.
9. Implement offline license activation.
10. Complete testing, security review, and licensing audit.
11. Package and validate the portable Windows release.

Full trading functionality is a separate future milestone after the initial six-month period.

21. Definition of V1.0 Completion

V1.0 is not complete until:

* Multiple MT5 servers can be configured and managed.
* MT5 connections are isolated and monitored.
* Read-only account and trading information can be retrieved.
* Historical reporting works against MT5 data.
* Real-time events can be delivered securely.
* REST, WebSocket, and MCP use consistent authorization.
* Cross-customer data leakage tests pass.
* No V1.0 trading or financial write operations are accessible.
* Local administration works.
* Offline license activation works.
* Local file storage is recoverable.
* The portable ZIP runs on supported clean Windows x64 environments.
* Documentation, dependency notices, and security tests are complete.

22. Open Decisions — Do Not Guess

The following details still need explicit product approval or technical verification:

1. Exact API client authentication format and key rotation policy.
2. Detailed account/group permission model.
3. Local administration authentication and configured port.
4. License machine-binding and transfer rules.
5. License duration and expiry behavior.
6. Maximum supported MT5 servers by license edition.
7. Supported Windows versions.
8. Exact SDK version and complete public method inventory.
9. WebSocket event retention and recovery duration.
10. Exact endpoint and event payload schemas.
11. MCP transport and deployment configuration.
12. Final portable executable packaging method.

Agents should identify these as unresolved decisions rather than inventing answers.

23. Final Instruction to AI Agents

You are working on MT5 Manager Gateway, a commercial-grade, portable Windows application that securely exposes MetaTrader 5 Manager information to external applications and AI agents.

Your initial responsibility is to help build V1.0 as a secure, read-only monitoring and integration gateway.

The product must support multiple MT5 servers, local file storage, offline licensing, a local administration panel, REST, WebSocket, and MCP.

Full trading functionality is deliberately postponed to a future milestone after six months.

Always prioritize:

1. Security.
2. Correctness of MT5 SDK integration.
3. Customer data isolation.
4. Maintainability.
5. Reliability.
6. Verified functionality.
7. Commercial distribution requirements.

Do not start implementation until the project owner approves the detailed master specification and explicitly authorizes development.

This document is the shared understanding of the project. If another instruction conflicts with a confirmed product decision here, stop and request clarification instead of silently changing the scope.