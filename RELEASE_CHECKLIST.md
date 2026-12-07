# V1.0 Release & Acceptance Checklist — MT5 Manager Gateway

| # | Final Acceptance Condition (Section 11) | Status | Verification Evidence |
|---|---|---|---|
| 1 | Application starts successfully | **Verified** | `mt5-gateway` CLI (`serve`, `mcp-stdio`, `doctor`, `bootstrap-admin`) & dual ASGI runtime |
| 2 | Multiple MT5 server workers operate independently | **Verified (1 host)** | `WorkerSupervisor` isolated subprocesses + `OD15-F1` crash test + `test_live_worker_subprocess_read_only_smoke`; 2nd physical server host pending |
| 3 | Approved REST functionality works | **Verified** | 39 `GET`-only `/api/v1/` endpoints tested in `tests/test_api_and_isolation.py` |
| 4 | WebSocket functionality works for verified events | **Verified** | `/ws/v1/events` tested for auth, `server`/`ticks`/`book`, replay, backpressure; unverified sinks gated off (`OD-15`) |
| 5 | MCP `stdio` works | **Verified** | `mcp 2.3.0` `stdio` server tested with 21 `read_only_hint=True` tools & isolated portable runtime check |
| 6 | Admin panel works securely | **Verified** | `https://127.0.0.1:8443/admin`, Argon2id + RFC 6238 TOTP, CSRF, `Secure` cookie, remote IP rejection |
| 7 | Authorization isolation tests pass | **Verified** | Cross-server, cross-group, cross-login, ticket lookup, WS & MCP isolation tests pass |
| 8 | File storage and recovery work | **Verified** | DPAPI vault, atomic JSON + `.bak1`/`.bak2` recovery, 100k/24h WAL, encrypted backup export/restore pass |
| 9 | Offline licensing works | **Verified** | Ed25519 perpetual signature, `MachineGuid` soft binding, max 2 activations, offline transfer receipt, degraded mode pass *(replace `_DEFAULT_PLACEHOLDER_PUBKEY` with release keypair before shipping)* |
| 10 | No write operations are exposed | **Verified** | Route method audit + `ALLOWED_READ_ONLY_OPERATIONS` audit + WS `READ_ONLY_MODE` test + MCP `destructive_hint=False` |
| 11 | All required automated tests pass | **Verified** | `18/18` `pytest` tests pass |
| 12 | Portable packaging works on clean Windows | **Verified locally (Server 2019); Win10/11 VM pending** | `MT5ManagerGateway_Portable.zip` isolated extraction + `install_mt5_sdk.bat` + `diagnose_gateway.bat` pass; clean Win10/11 VM test recommended pre-GA |
| 13 | Documentation is complete | **Verified** | Architecture, REST, WS, MCP, SDK inventory, OD-15 reports, User/Admin/Security/Troubleshooting guides, SBOM, Release Notes |
| 14 | Final acceptance report is produced | **Verified** | `TEST_RESULTS.md`, `IMPLEMENTATION_PROGRESS.md`, `PROJECT_STATUS.md`, and this checklist |

## Pre-Distribution Owner Actions
1. Replace `_DEFAULT_PLACEHOLDER_PUBKEY` in `application/mt5_gateway/app_runtime.py` with your vendor Ed25519 public key and keep the corresponding private key air-gapped.
2. Confirm MetaQuotes `MT5APIManager64.dll` written redistribution permission (`OD-09`) or ship with the active customer-provided `vendor/mt5_sdk/` + `install_mt5_sdk.bat` workflow.
3. Validate `MT5ManagerGateway_Portable.zip` on a clean Windows 10/11 x64 VM (`OD-08`) and run a live trade/margin event capture if you wish to enable `OrderAdd/Update/Delete` or `DealSubscribe` streams (`OD-15`).

