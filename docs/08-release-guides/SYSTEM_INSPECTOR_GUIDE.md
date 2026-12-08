# MT5 Manager Gateway V1.0 — System Inspector & Interactive Safe Diagnostics Guide

## Purpose

The **System Inspector** is built directly into the local Administration Panel (`https://127.0.0.1:8443/admin` or `/admin/inspector`) so an operator or project owner can inspect live gateway health, verify read-only safety boundaries, and run non-destructive self-tests without reading Python source code or running manual terminal scripts.

> **Strict V1.0 Read-Only Guarantee:** Every diagnostic, REST probe, WebSocket self-test, MCP audit, and MT5 check in the System Inspector is strictly read-only. No trade, order modification, balance change, or configuration mutation is ever sent to MT5 servers.

## Accessing the System Inspector

1. Start the gateway normally (`py -m mt5_gateway serve` or the portable launcher).
2. Open `https://127.0.0.1:8443/admin` (or `https://127.0.0.1:8443/admin/inspector`).
3. Sign in with your local administrator username, password, and TOTP code (if enabled).
4. Click **System Inspector & Diagnostics** in the top workspace bar.

## The 12 System Inspector Sections

1. **Overview** — Real-time gateway version, uptime, `MT5Manager` SDK load status, offline license state, connected server count, active API client count, and the latest safe diagnostic result. Includes the one-click **Run Complete Safe Diagnostic** button.
2. **Build Inventory** — Live inspection of REST v1 GET-only routes, WebSocket verified/experimental channels, MCP stdio read-only tools, installed Python dependencies, and plain-language module verification status.
3. **MT5 Diagnostics** — Lists configured servers (without ever revealing passwords) and lets you run a safe per-server check covering DPAPI secret presence, license entitlement, SDK load status, TCP host:port reachability, and read-only worker RPC connectivity.
4. **REST Explorer** — Displays all live `/api/v1/*` GET endpoints with plain-language descriptions and lets you send safe HTTP `GET` probes (with optional client `X-API-Key` to test authorized access, or blank to verify fail-closed `401` rejection). Non-GET methods are strictly rejected.
5. **WebSocket Tester** — Runs live protocol security checks proving query-string keys are rejected (`4401`), invalid auth fails closed (`4401`), and an optional client key can subscribe cleanly to verified read-only channels (`server`, `ticks`, `book`).
6. **MCP Inspector** — Audits all MCP stdio tools for `readOnlyHint=True` and `destructiveHint=False`, lists resources/prompts, and runs safe read-only tool probes.
7. **License Inspector** — Displays embedded Ed25519 public key fingerprint, current Windows `MachineGuid`, `license.lic` status, and `OD-06` offline perpetual policy, plus a non-destructive forged-signature rejection probe.
8. **Security Checks** — Verifies V1.0 read-only surface invariants, TLS & loopback admin binding, absence of plaintext MT5 passwords in `servers.json`, DPAPI encrypt/decrypt roundtrip, unauthenticated REST `401` enforcement, and `scrub_value` token redaction.
9. **Storage & Recovery** — Inspects `config/`, `secure/`, `logs/`, `event_recovery/`, `backups/`, and `certs/` sizes and runs isolated temp-directory self-tests on `AtomicJsonStore`, `EventRecoveryWal` crash-tail recovery, and SHA-256 `BackupManager` export/restore.
10. **Test Center** — Categorized diagnostic suites with plain-language explanations ("What it checks" & "Expected result") and the guided **Run Complete Safe Diagnostic** runner.
11. **Test History** — Persistent, secret-scrubbed run history stored under `logs/inspector/history_*.jsonl` across gateway restarts.
12. **Release Readiness** — Honest deployment gate checklist showing `PASS`, `WARN`, `BLOCKED`, or `FAIL` for V1.0 read-only boundary, admin bootstrap, embedded public key, offline license, `MT5Manager` SDK, server connectivity, API clients, and HTTPS TLS.

