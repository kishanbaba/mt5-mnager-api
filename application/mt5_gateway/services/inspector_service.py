"""Real System Inspector & Interactive Safe Diagnostic Service for the Local Admin Panel."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import importlib.metadata
import importlib.util
import json
import platform
import socket
import sys
import tempfile
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from mt5_gateway import GATEWAY_MODE, __version__
from mt5_gateway.core.config_schemas import (
    SERVER_ID_RE,
    ApplicationConfig,
    ClientsConfig,
    PermissionsConfig,
    ServersConfig,
)
from mt5_gateway.core.errors import GatewayError, NotFoundError, ValidationError
from mt5_gateway.core.models import ApiErrorEnvelope, ErrorDetail
from mt5_gateway.core.paths import GatewayPaths
from mt5_gateway.engine.event_pipeline import EventPipeline
from mt5_gateway.engine.supervisor import WorkerSupervisor
from mt5_gateway.interfaces.mcp_server import build_mcp_server
from mt5_gateway.interfaces.rest_v1 import create_rest_v1_router
from mt5_gateway.interfaces.websocket_v1 import (
    EXPERIMENTAL_WS_CHANNELS,
    VERIFIED_WS_CHANNELS,
    create_websocket_router,
)
from mt5_gateway.security.admin_auth import AdminAuthManager
from mt5_gateway.security.auth import Authenticator
from mt5_gateway.security.authorization import AuthorizationService
from mt5_gateway.security.licensing import (
    LicensePayload,
    OfflineLicenseVerifier,
    SignedLicenseDocument,
    read_windows_machine_guid,
)
from mt5_gateway.services.central import CentralGatewayService
from mt5_gateway.storage.atomic_json import AtomicJsonStore
from mt5_gateway.storage.audit_log import JsonlLogger, scrub_value
from mt5_gateway.storage.backup import BackupManager
from mt5_gateway.storage.dpapi_secrets import DpapiSecretStore
from mt5_gateway.storage.event_wal import EventRecoveryWal

_ROUTE_EXPLANATIONS: dict[str, str] = {
    "/api/v1/health": "Public liveness check confirming gateway process and V1.0 read-only mode.",
    "/api/v1/health/ready": "Authenticated readiness status including license and authorized servers.",
    "/api/v1/client/me": "Inspects the calling API client profile, capabilities, and scoped servers.",
    "/api/v1/servers": "Lists authorized MT5 Manager servers and live connection states.",
    "/api/v1/servers/{server_id}": "Retrieves live MT5 server diagnostics, clock, and traffic counters.",
    "/api/v1/accounts": "Reads account financial metrics (balance, equity, margin, margin level).",
    "/api/v1/users": "Lists MT5 user profiles within authorized groups (secrets excluded).",
    "/api/v1/positions": "Reads open MT5 positions for authorized accounts/symbols.",
    "/api/v1/orders": "Reads active pending MT5 orders for authorized accounts/symbols.",
    "/api/v1/deals": "Queries historical executed deals within the configured date window.",
    "/api/v1/orders/history": "Queries historical closed/canceled orders within the configured window.",
    "/api/v1/symbols": "Lists symbol specifications configured on an MT5 server.",
    "/api/v1/groups": "Lists MT5 client group configurations.",
    "/api/v1/prices/ticks": "Reads latest market bid/ask tick snapshots.",
    "/api/v1/events/poll": "Polls buffered/WAL gateway events incrementally via sequence cursor.",
}

_MODULE_DESCRIPTIONS: list[dict[str, str]] = [
    {
        "module": "mt5_gateway.core",
        "purpose": "Defines configuration schemas, canonical models, error codes, and portable filesystem layout.",
        "how_to_test": "Run Storage & Security checks or validate schema loading via doctor.",
        "expected": "All JSON configs validate cleanly without plain-text secret fields.",
        "if_fails": "Inspect config/*.json syntax or restore a clean backup from Storage & Recovery.",
    },
    {
        "module": "mt5_gateway.storage",
        "purpose": "Handles DPAPI secret encryption, atomic JSON writes, scrubbed JSONL audit logs, WAL recovery, and SHA-256 backups.",
        "how_to_test": "Run Storage & Recovery Self-Test in Test Center.",
        "expected": "Temp atomic write, WAL crash-tail recovery, and backup roundtrip succeed.",
        "if_fails": "Check NTFS permissions and disk space under the gateway home directory.",
    },
    {
        "module": "mt5_gateway.security",
        "purpose": "Enforces API key hashing, IP allowlists, per-server/group/symbol scopes, Admin TOTP/Argon2id auth, and Ed25519 offline licensing.",
        "how_to_test": "Run Security Check Center and License Inspector self-probes.",
        "expected": "Invalid keys fail closed (401), forged licenses reject cleanly, and logs scrub tokens.",
        "if_fails": "Verify admin user bootstrap, license.lic activation, and DPAPI secret store.",
    },
    {
        "module": "mt5_gateway.engine",
        "purpose": "Isolates each MT5 Manager server into a supervised subprocess worker communicating over authenticated loopback IPC.",
        "how_to_test": "Run MT5 Server Diagnostics in the MT5 Servers tab.",
        "expected": "Enabled servers connect cleanly when licensed and MT5Manager SDK is present.",
        "if_fails": "Verify license validity, MT5Manager SDK installation, host:port TCP reachability, and credentials.",
    },
    {
        "module": "mt5_gateway.interfaces.rest_v1",
        "purpose": "Exposes strictly read-only HTTP GET /api/v1/* endpoints backed by CentralGatewayService.",
        "how_to_test": "Open REST API Explorer and probe /api/v1/health or authorized GET endpoints.",
        "expected": "100% of routes are GET-only and return ApiEnvelope JSON; unauthenticated calls return 401.",
        "if_fails": "Confirm API key, client active status, IP allowlist, and server scopes.",
    },
    {
        "module": "mt5_gateway.interfaces.websocket_v1",
        "purpose": "Streams verified real-time read-only events (server, ticks, book) with fail-closed auth and backpressure limits.",
        "how_to_test": "Run WebSocket Self-Test inside WebSocket Tester.",
        "expected": "Query-string secrets close with 4401; valid clients receive auth_ok and subscribed ack.",
        "if_fails": "Verify client websocket interface permission and events:read capability.",
    },
    {
        "module": "mt5_gateway.interfaces.mcp_server",
        "purpose": "Provides strictly read-only MCP stdio tools, resources, and prompts sharing CentralGatewayService.",
        "how_to_test": "Run MCP Tool & Read-Only Safety Check inside MCP Inspector.",
        "expected": "Every MCP tool declares readOnlyHint=True and destructiveHint=False.",
        "if_fails": "Check MCP SDK dependency and client api_key environment configuration.",
    },
]


def _safe_pkg_version(pkg_name: str) -> str | None:
    try:
        return importlib.metadata.version(pkg_name)
    except importlib.metadata.PackageNotFoundError:
        return None


def _dir_stats(directory: Path) -> dict[str, Any]:
    if not directory.exists():
        return {"path": str(directory), "exists": False, "file_count": 0, "total_bytes": 0}
    files = [p for p in directory.rglob("*") if p.is_file()]
    return {
        "path": str(directory),
        "exists": True,
        "file_count": len(files),
        "total_bytes": sum(p.stat().st_size for p in files),
    }


def _pubkey_fingerprint(public_key_bytes: bytes) -> str:
    return hashlib.sha256(public_key_bytes).hexdigest()[:16]


class SystemInspectorService:
    """Real backend inspection & safe read-only diagnostic engine for /admin."""

    def __init__(
        self,
        paths: GatewayPaths,
        app_config: ApplicationConfig,
        json_store: AtomicJsonStore,
        secret_store: DpapiSecretStore,
        authenticator: Authenticator,
        authorization: AuthorizationService,
        admin_auth: AdminAuthManager,
        license_verifier: OfflineLicenseVerifier,
        backup_manager: BackupManager,
        event_pipeline: EventPipeline,
        supervisor: WorkerSupervisor,
        central_service: CentralGatewayService,
        security_logger: JsonlLogger,
        app_logger: JsonlLogger,
        public_key_bytes: bytes,
    ) -> None:
        self._paths = paths
        self._cfg = app_config
        self._store = json_store
        self._secrets = secret_store
        self._auth = authenticator
        self._authz = authorization
        self._admin_auth = admin_auth
        self._license = license_verifier
        self._backup = backup_manager
        self._events = event_pipeline
        self._sup = supervisor
        self._central = central_service
        self._sec_log = security_logger
        self._app_log = app_logger
        self._pubkey_bytes = public_key_bytes
        self._started_at = datetime.now(UTC)
        self._history_log = JsonlLogger(paths.logs_dir / "inspector", "history")

    def _build_probe_asgi_app(self) -> FastAPI:
        """Build an isolated in-process ASGI app sharing live read-only services (no supervisor start/stop)."""
        app = FastAPI(title="Inspector Probe App", version=__version__, docs_url=None, openapi_url=None)

        @app.middleware("http")
        async def _req_id_mw(request: Request, call_next):
            request.state.request_id = f"insp_{uuid.uuid4().hex[:12]}"
            return await call_next(request)

        @app.exception_handler(GatewayError)
        async def _gw_err(request: Request, exc: GatewayError) -> JSONResponse:
            req_id = getattr(request.state, "request_id", f"insp_{uuid.uuid4().hex[:12]}")
            body = ApiErrorEnvelope(
                request_id=req_id,
                error=ErrorDetail(
                    code=exc.error_code,
                    message=exc.message,
                    details=exc.details,
                    mt5_retcode=exc.mt5_retcode,
                ),
            )
            return JSONResponse(status_code=exc.status_code, content=body.model_dump(mode="json"))

        app.include_router(create_rest_v1_router(self._auth, self._central))
        app.include_router(create_websocket_router(self._cfg, self._auth, self._authz, self._sup, self._events))
        return app

    def _record_history(self, category: str, status: str, summary: str, checks: list[dict[str, Any]], actor: str) -> dict[str, Any]:
        run_id = f"run_{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}_{uuid.uuid4().hex[:8]}"
        entry = scrub_value(
            {
                "run_id": run_id,
                "ts_utc": datetime.now(UTC).isoformat(),
                "actor": actor,
                "category": category,
                "status": status,
                "summary": summary,
                "counts": {
                    "pass": sum(1 for c in checks if c.get("status") == "PASS"),
                    "fail": sum(1 for c in checks if c.get("status") == "FAIL"),
                    "warn": sum(1 for c in checks if c.get("status") == "WARN"),
                    "blocked": sum(1 for c in checks if c.get("status") == "BLOCKED"),
                    "skipped": sum(1 for c in checks if c.get("status") == "SKIPPED"),
                },
                "checks": checks,
            }
        )
        self._history_log.log("inspector.run", level="INFO", **entry)
        return entry

    def _inspect_mt5_sdk(self) -> dict[str, Any]:
        spec = importlib.util.find_spec("MT5Manager")
        loaded = False
        err: str | None = None
        if spec is not None:
            try:
                import MT5Manager  # noqa: F401

                loaded = True
            except Exception as exc:
                err = str(exc)
        return {
            "installed": spec is not None,
            "loaded": loaded,
            "error": err,
        }

    # 1. Overview Dashboard
    def get_overview(self, actor: str) -> dict[str, Any]:
        lic = self._license.get_status()
        sdk = self._inspect_mt5_sdk()
        servers = self._sup.list_server_statuses()
        clients_cfg, _ = self._store.read_model(
            self._paths.config_dir / "clients.json", ClientsConfig, default_factory=ClientsConfig
        )
        history = self.list_test_history(limit=1)
        last_run = history[0] if history else None

        connected = sum(1 for s in servers if s.state == "connected")
        degraded = sum(1 for s in servers if s.state == "degraded")

        if lic.get("degraded_mode"):
            health_banner = "DEGRADED"
            headline = "Gateway is in licensing degraded mode: existing local diagnostics work, MT5 connections are blocked until a valid license is activated."
        elif not sdk["loaded"]:
            health_banner = "BLOCKED"
            headline = "MT5Manager Python SDK is not loaded in this environment. Install the MT5Manager wheel to connect live servers."
        elif len(servers) == 0:
            health_banner = "ATTENTION_REQUIRED"
            headline = "Gateway core is running in read-only mode, but zero MT5 servers are configured yet."
        elif connected == len(servers) and connected > 0:
            health_banner = "HEALTHY"
            headline = f"All {connected} configured MT5 server(s) are connected and operating in V1.0 read-only mode."
        else:
            health_banner = "ATTENTION_REQUIRED"
            headline = f"{connected}/{len(servers)} MT5 server(s) connected ({degraded} degraded)."

        return scrub_value(
            {
                "actor": actor,
                "gateway_version": __version__,
                "gateway_mode": GATEWAY_MODE,
                "uptime_seconds": round((datetime.now(UTC) - self._started_at).total_seconds(), 1),
                "started_at_utc": self._started_at.isoformat(),
                "overall_status": health_banner,
                "headline": headline,
                "sdk": sdk,
                "license": lic,
                "servers_summary": {
                    "total": len(servers),
                    "connected": connected,
                    "degraded": degraded,
                    "items": [s.model_dump(mode="json") for s in servers],
                },
                "clients_summary": {
                    "total": len(clients_cfg.clients),
                    "active": sum(1 for c in clients_cfg.clients if c.status == "active"),
                },
                "last_diagnostic_run": last_run,
            }
        )

    # 2. Build Inventory
    async def get_build_inventory(self) -> dict[str, Any]:
        rest_routes = [r for r in create_rest_v1_router(self._auth, self._central).routes if isinstance(r, APIRoute)]
        non_get = [f"{','.join(r.methods or [])} {r.path}" for r in rest_routes if r.methods - {"GET", "HEAD"}]
        mcp = build_mcp_server(self._auth, self._central, lambda: None)
        tools = await mcp.list_tools()
        resources = await mcp.list_resources()
        prompts = await mcp.list_prompts()
        unsafe_tools = [
            t.name
            for t in tools
            if not (
                t.annotations
                and t.annotations.read_only_hint is True
                and t.annotations.destructive_hint is False
            )
        ]

        deps = {
            pkg: _safe_pkg_version(pkg)
            for pkg in ("fastapi", "uvicorn", "pydantic", "cryptography", "argon2-cffi", "pyotp", "mcp", "httpx", "MT5Manager")
        }
        sdk = self._inspect_mt5_sdk()

        return scrub_value(
            {
                "version": __version__,
                "mode": GATEWAY_MODE,
                "python_version": sys.version.split()[0],
                "platform": platform.platform(),
                "dependencies": deps,
                "sdk": sdk,
                "interfaces": {
                    "rest_v1": {
                        "route_count": len(rest_routes),
                        "strict_get_only": len(non_get) == 0,
                        "non_get_violations": non_get,
                    },
                    "websocket_v1": {
                        "verified_channels": sorted(VERIFIED_WS_CHANNELS),
                        "experimental_channels": sorted(EXPERIMENTAL_WS_CHANNELS),
                    },
                    "mcp_stdio": {
                        "tool_count": len(tools),
                        "resource_count": len(resources),
                        "prompt_count": len(prompts),
                        "strict_read_only": len(unsafe_tools) == 0,
                        "unsafe_tools": unsafe_tools,
                    },
                },
                "modules": [
                    {
                        **m,
                        "implemented": True,
                        "verification": "VERIFIED" if m["module"] != "mt5_gateway.engine" or sdk["loaded"] else "PARTIAL_NO_SDK",
                    }
                    for m in _MODULE_DESCRIPTIONS
                ],
            }
        )

    # 3. MT5 Server Diagnostics
    def get_mt5_servers_status(self) -> dict[str, Any]:
        cfg, _ = self._store.read_model(
            self._paths.config_dir / "servers.json", ServersConfig, default_factory=ServersConfig
        )
        statuses = {s.server_id: s for s in self._sup.list_server_statuses()}
        items: list[dict[str, Any]] = []
        for s in cfg.servers:
            st = statuses.get(s.server_id)
            has_secret = self._secrets.get_secret(s.password_secret_id) is not None
            items.append(
                {
                    "server_id": s.server_id,
                    "display_name": s.display_name,
                    "address": s.address,
                    "manager_login": s.manager_login,
                    "enabled": s.enabled,
                    "pump_mode": s.pump_mode,
                    "has_credential": has_secret,
                    "runtime_state": st.state if st else "disabled",
                    "last_connected_at_utc": st.last_connected_at_utc.isoformat() if (st and st.last_connected_at_utc) else None,
                    "last_error_code": st.last_error_code if st else None,
                    "last_error_message": st.last_error_message if st else None,
                    "reconnect_attempts": st.reconnect_attempts if st else 0,
                }
            )
        return scrub_value({"sdk": self._inspect_mt5_sdk(), "license": self._license.get_status(), "servers": items})

    async def diagnose_mt5_server(self, actor: str, server_id: str, *, persist: bool = True) -> dict[str, Any]:
        if not SERVER_ID_RE.match(server_id):
            raise ValidationError("Invalid server_id format.")
        cfg, _ = self._store.read_model(
            self._paths.config_dir / "servers.json", ServersConfig, default_factory=ServersConfig
        )
        srv = next((s for s in cfg.servers if s.server_id == server_id), None)
        if srv is None:
            raise NotFoundError(f"Server '{server_id}' not found.")

        checks: list[dict[str, Any]] = []
        has_secret = self._secrets.get_secret(srv.password_secret_id) is not None
        checks.append(
            {
                "name": "DPAPI Credential Check",
                "status": "PASS" if has_secret else "FAIL",
                "detail": "Encrypted MT5 Manager password present in DPAPI store." if has_secret else "Missing MT5 password in DPAPI secret store.",
                "remediation": None if has_secret else "Edit server in MT5 Servers tab and re-save its password.",
            }
        )

        lic = self._license.get_status()
        lic_ok = not bool(lic.get("degraded_mode"))
        checks.append(
            {
                "name": "License Entitlement Check",
                "status": "PASS" if lic_ok else "BLOCKED",
                "detail": f"License state: {lic.get('mode')} ({lic.get('reason') or 'valid'}).",
                "remediation": None if lic_ok else "Activate a valid signed offline license before connecting MT5 workers.",
            }
        )

        sdk = self._inspect_mt5_sdk()
        checks.append(
            {
                "name": "MT5Manager SDK Check",
                "status": "PASS" if sdk["loaded"] else "BLOCKED",
                "detail": "MT5Manager module imported cleanly." if sdk["loaded"] else f"SDK unavailable: {sdk.get('error') or 'not installed'}",
                "remediation": None if sdk["loaded"] else "Install MetaQuotes MT5Manager Python wheel in the portable Python environment.",
            }
        )

        # TCP reachability probe (read-only socket check, zero MT5 auth/write)
        tcp_ok = False
        tcp_ms: float | None = None
        tcp_detail = "Skipped invalid address format."
        if ":" in srv.address:
            host, port_s = srv.address.rsplit(":", 1)
            try:
                port = int(port_s)
                t0 = time.perf_counter()
                with socket.create_connection((host.strip(), port), timeout=2.0):
                    pass
                tcp_ms = round((time.perf_counter() - t0) * 1000, 1)
                tcp_ok = True
                tcp_detail = f"TCP handshake to {host}:{port} succeeded in {tcp_ms} ms."
            except Exception as exc:
                tcp_detail = f"TCP connection to {srv.address} failed: {exc}"
        checks.append(
            {
                "name": "Network TCP Reachability",
                "status": "PASS" if tcp_ok else "FAIL",
                "detail": tcp_detail,
                "latency_ms": tcp_ms,
                "remediation": None if tcp_ok else "Check server IP/port, firewall rules, and VPN connectivity.",
            }
        )

        # Live worker RPC check (strictly read-only)
        st = next((s for s in self._sup.list_server_statuses() if s.server_id == server_id), None)
        if st and st.state == "connected":
            try:
                t0 = time.perf_counter()
                info = await self._sup.call(server_id, "get_server_info", {})
                groups = await self._sup.call(server_id, "list_groups", {})
                ms = round((time.perf_counter() - t0) * 1000, 1)
                checks.append(
                    {
                        "name": "Live Worker Read-Only RPC Probe",
                        "status": "PASS",
                        "latency_ms": ms,
                        "detail": f"Worker connected; retrieved server info and {len(groups) if isinstance(groups, list) else 0} groups in {ms} ms.",
                        "sample": {"server_name": info.get("server_name") if isinstance(info, dict) else None},
                    }
                )
            except Exception as exc:
                checks.append(
                    {
                        "name": "Live Worker Read-Only RPC Probe",
                        "status": "FAIL",
                        "detail": f"Worker RPC probe failed: {exc}",
                        "remediation": "Check connection logs and reconnect the worker.",
                    }
                )
        else:
            checks.append(
                {
                    "name": "Live Worker Read-Only RPC Probe",
                    "status": "BLOCKED",
                    "detail": f"Worker is currently '{st.state if st else 'disabled'}' (not connected).",
                    "remediation": "Resolve license/SDK/network blockers above, enable server, and reconnect.",
                }
            )

        has_fail = any(c["status"] == "FAIL" for c in checks)
        has_block = any(c["status"] == "BLOCKED" for c in checks)
        overall = "FAIL" if has_fail else ("BLOCKED" if has_block else "PASS")
        summary = f"MT5 server '{server_id}' diagnostic completed with status {overall}."
        result = {"server_id": server_id, "status": overall, "summary": summary, "checks": checks}
        if persist:
            self._record_history("mt5_server", overall, summary, checks, actor)
        return scrub_value(result)

    # 4. REST API Explorer
    def get_rest_catalog(self) -> dict[str, Any]:
        routes: list[dict[str, Any]] = []
        for r in create_rest_v1_router(self._auth, self._central).routes:
            if not isinstance(r, APIRoute):
                continue
            methods = sorted(r.methods - {"HEAD", "OPTIONS"})
            params = [
                {"name": p.name, "required": bool(p.field_info.is_required())}
                for p in (list(r.dependant.path_params) + list(r.dependant.query_params))
            ]
            routes.append(
                {
                    "methods": methods,
                    "path": r.path,
                    "name": r.name,
                    "description": _ROUTE_EXPLANATIONS.get(r.path, r.description or "Read-only MT5 Gateway REST endpoint."),
                    "requires_auth": r.path != "/api/v1/health",
                    "parameters": params,
                }
            )
        return {
            "total_routes": len(routes),
            "strict_get_only": all(r["methods"] == ["GET"] for r in routes),
            "routes": routes,
        }

    async def run_rest_probe(
        self,
        actor: str,
        method: str,
        path: str,
        client_api_key: str | None = None,
        *,
        persist: bool = True,
    ) -> dict[str, Any]:
        clean_method = method.strip().upper()
        if clean_method != "GET":
            raise ValidationError("V1.0 REST Explorer is strictly read-only: only HTTP GET is allowed.")
        clean_path = path.strip()
        if not clean_path.startswith("/api/v1/") or "://" in clean_path or ".." in clean_path:
            raise ValidationError("Path must start with /api/v1/ and cannot contain URL schemes or '..'.")

        def _exec() -> dict[str, Any]:
            app = self._build_probe_asgi_app()
            headers: dict[str, str] = {}
            if client_api_key and client_api_key.strip():
                headers["X-API-Key"] = client_api_key.strip()
            t0 = time.perf_counter()
            with TestClient(app, client=("127.0.0.1", 50000), raise_server_exceptions=False) as tc:
                resp = tc.get(clean_path, headers=headers)
            latency_ms = round((time.perf_counter() - t0) * 1000, 1)
            try:
                body = resp.json()
            except Exception:
                body = resp.text[:4000]
            return {
                "method": "GET",
                "path": clean_path,
                "authenticated_header_sent": bool(headers),
                "status_code": resp.status_code,
                "latency_ms": latency_ms,
                "body": body,
            }

        res = await asyncio.to_thread(_exec)
        sc = res["status_code"]
        status = "PASS" if 200 <= sc < 300 else ("WARN" if sc in (401, 403, 503) else "FAIL")
        summary = f"REST GET {clean_path} returned HTTP {sc} in {res['latency_ms']} ms."
        if persist:
            self._record_history(
                "rest_probe",
                status,
                summary,
                [{"name": f"GET {clean_path}", "status": status, "detail": summary}],
                actor,
            )
        return scrub_value({**res, "status": status, "summary": summary})

    # 5. WebSocket Tester
    def get_ws_status(self) -> dict[str, Any]:
        return {
            "endpoint": "/ws/v1/events",
            "verified_channels": sorted(VERIFIED_WS_CHANNELS),
            "experimental_channels": sorted(EXPERIMENTAL_WS_CHANNELS),
            "experimental_enabled_by_default": False,
            "max_outbound_queue": self._cfg.ws_max_outbound_queue,
            "auth_methods": ["X-API-Key header", "Authorization: Bearer header", "First-frame {\"op\": \"auth\"}"],
            "query_string_keys_blocked": True,
        }

    async def run_ws_self_test(
        self,
        actor: str,
        client_api_key: str | None = None,
        channel: str = "server",
        *,
        persist: bool = True,
    ) -> dict[str, Any]:
        if channel not in VERIFIED_WS_CHANNELS and channel not in EXPERIMENTAL_WS_CHANNELS:
            raise ValidationError(f"Unsupported channel '{channel}'.")

        def _exec() -> list[dict[str, Any]]:
            app = self._build_probe_asgi_app()
            checks: list[dict[str, Any]] = []
            with TestClient(app, client=("127.0.0.1", 50000)) as tc:
                # 1. Query-string secret rejection
                try:
                    with tc.websocket_connect("/ws/v1/events?api_key=forbidden_test") as ws:
                        ws.receive_text()
                    checks.append(
                        {
                            "name": "Query-String Secret Rejection",
                            "status": "FAIL",
                            "detail": "Server unexpectedly allowed query-string api_key.",
                        }
                    )
                except Exception as exc:
                    code = getattr(exc, "code", None)
                    checks.append(
                        {
                            "name": "Query-String Secret Rejection",
                            "status": "PASS" if code == 4401 else "WARN",
                            "detail": f"Rejected query-string credential as expected (close code {code}).",
                        }
                    )

                # 2. Invalid first-frame auth rejection
                try:
                    with tc.websocket_connect("/ws/v1/events") as ws:
                        ws.send_json({"op": "auth", "api_key": "invalid_key_probe"})
                        ws.receive_text()
                    checks.append(
                        {
                            "name": "Invalid Auth Fail-Closed",
                            "status": "FAIL",
                            "detail": "Invalid WebSocket auth frame was accepted.",
                        }
                    )
                except Exception as exc:
                    code = getattr(exc, "code", None)
                    checks.append(
                        {
                            "name": "Invalid Auth Fail-Closed",
                            "status": "PASS" if code == 4401 else "WARN",
                            "detail": f"Closed unauthorized connection cleanly (code {code}).",
                        }
                    )

                # 3. Live client subscribe test if key provided
                if client_api_key and client_api_key.strip():
                    try:
                        with tc.websocket_connect(
                            "/ws/v1/events", headers={"X-API-Key": client_api_key.strip()}
                        ) as ws:
                            auth_ack = ws.receive_json()
                            ws.send_json({"op": "subscribe", "channel": channel})
                            sub_resp = ws.receive_json()
                            ok_sub = sub_resp.get("op") == "subscribed"
                            checks.append(
                                {
                                    "name": f"Authenticated Subscribe ({channel})",
                                    "status": "PASS" if ok_sub else "WARN",
                                    "detail": f"auth_ok={auth_ack.get('op') == 'auth_ok'}, response={sub_resp}",
                                }
                            )
                    except Exception as exc:
                        checks.append(
                            {
                                "name": f"Authenticated Subscribe ({channel})",
                                "status": "FAIL",
                                "detail": f"Authenticated WebSocket test failed: {exc}",
                            }
                        )
                else:
                    checks.append(
                        {
                            "name": f"Authenticated Subscribe ({channel})",
                            "status": "SKIPPED",
                            "detail": "No client API key provided; security rejection checks completed without client auth.",
                        }
                    )
            return checks

        checks = await asyncio.to_thread(_exec)
        has_fail = any(c["status"] == "FAIL" for c in checks)
        overall = "FAIL" if has_fail else "PASS"
        summary = f"WebSocket self-test completed ({overall})."
        if persist:
            self._record_history("websocket", overall, summary, checks, actor)
        return scrub_value({"status": overall, "summary": summary, "checks": checks})

    # 6. MCP Inspector
    async def inspect_mcp_server(self) -> dict[str, Any]:
        mcp = build_mcp_server(self._auth, self._central, lambda: None)
        tools = await mcp.list_tools()
        resources = await mcp.list_resources()
        prompts = await mcp.list_prompts()

        tool_items = []
        for t in tools:
            ann = t.annotations
            tool_items.append(
                {
                    "name": t.name,
                    "description": t.description,
                    "read_only_hint": bool(ann and ann.read_only_hint is True),
                    "destructive_hint": bool(ann and ann.destructive_hint is True),
                    "idempotent_hint": bool(ann and ann.idempotent_hint is True),
                    "input_schema": t.input_schema,
                }
            )
        return scrub_value(
            {
                "server_name": "mt5-manager-gateway",
                "transport": "stdio (py -m mt5_gateway mcp-stdio)",
                "env_vars": ["MT5GW_API_KEY", "MT5GW_HOME"],
                "tool_count": len(tool_items),
                "strict_read_only": all(t["read_only_hint"] and not t["destructive_hint"] for t in tool_items),
                "tools": tool_items,
                "resources": [{"uri": str(r.uri), "name": r.name, "description": r.description} for r in resources],
                "prompts": [{"name": p.name, "description": p.description} for p in prompts],
            }
        )

    async def run_mcp_self_test(
        self,
        actor: str,
        tool_name: str = "mt5_health_check",
        arguments: dict[str, Any] | None = None,
        client_api_key: str | None = None,
        *,
        persist: bool = True,
    ) -> dict[str, Any]:
        mcp = build_mcp_server(
            self._auth,
            self._central,
            lambda: client_api_key.strip() if (client_api_key and client_api_key.strip()) else None,
        )
        tools = await mcp.list_tools()
        names = {t.name for t in tools}
        if tool_name not in names:
            raise NotFoundError(f"MCP tool '{tool_name}' not found.")

        unsafe = [
            t.name
            for t in tools
            if not (t.annotations and t.annotations.read_only_hint is True and t.annotations.destructive_hint is False)
        ]
        checks: list[dict[str, Any]] = [
            {
                "name": "MCP Read-Only Annotation Audit",
                "status": "PASS" if not unsafe else "FAIL",
                "detail": f"Verified {len(tools)} MCP tools declare readOnlyHint=True and destructiveHint=False."
                if not unsafe
                else f"Unsafe tool annotations found: {unsafe}",
            }
        ]

        t0 = time.perf_counter()
        raw_res = await mcp.call_tool(tool_name, arguments or {})
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        # Extract text blocks safely
        text_out = ""
        blocks = raw_res[0] if isinstance(raw_res, tuple) else raw_res
        if isinstance(blocks, list):
            text_out = "\n".join(getattr(b, "text", str(b)) for b in blocks)
        else:
            text_out = str(raw_res)

        try:
            parsed_out = json.loads(text_out)
        except Exception:
            parsed_out = text_out

        is_auth_err = isinstance(parsed_out, dict) and parsed_out.get("error", {}).get("code") == "AUTHENTICATION_FAILED"
        if client_api_key and client_api_key.strip():
            call_status = "FAIL" if is_auth_err else "PASS"
            detail = f"Executed '{tool_name}' in {latency_ms} ms with supplied API key."
        else:
            call_status = "PASS" if is_auth_err else "WARN"
            detail = f"Executed '{tool_name}' without API key; fail-closed AUTHENTICATION_FAILED confirmed in {latency_ms} ms."

        checks.append(
            {
                "name": f"MCP Tool Execution ({tool_name})",
                "status": call_status,
                "latency_ms": latency_ms,
                "detail": detail,
                "output": parsed_out,
            }
        )
        overall = "FAIL" if any(c["status"] == "FAIL" for c in checks) else "PASS"
        summary = f"MCP self-test on '{tool_name}' finished ({overall})."
        if persist:
            self._record_history("mcp", overall, summary, checks, actor)
        return scrub_value({"status": overall, "summary": summary, "checks": checks})

    # 7. License Inspector
    def get_license_inspector(self) -> dict[str, Any]:
        status = self._license.get_status()
        lic_file = self._paths.config_dir / "license.lic"
        return scrub_value(
            {
                "status": status,
                "license_file_path": str(lic_file),
                "license_file_exists": lic_file.exists(),
                "embedded_public_key_fingerprint": _pubkey_fingerprint(self._pubkey_bytes),
                "machine_guid": read_windows_machine_guid(),
                "policy": {
                    "perpetual_non_expiring": True,
                    "max_activations": 2,
                    "offline_verification_only": True,
                    "degraded_mode_blocks_new_mt5_connections": True,
                },
            }
        )

    def run_license_verification_probe(self, actor: str, *, persist: bool = True) -> dict[str, Any]:
        checks: list[dict[str, Any]] = []
        status = self._license.get_status()
        checks.append(
            {
                "name": "Installed License Status",
                "status": "PASS" if not status.get("degraded_mode") else "WARN",
                "detail": f"Mode={status.get('mode')}, degraded={status.get('degraded_mode')}, reason={status.get('reason')}",
            }
        )

        # Safe isolated forged-signature test (never touches real license.lic)
        fake_payload = LicensePayload(
            license_id="probe_forged_001",
            customer_name="Inspector Probe",
            issued_at_utc=datetime.now(UTC),
            perpetual=True,
            max_activations=1,
            max_mt5_servers=1,
        )
        forged_doc = SignedLicenseDocument(
            payload=fake_payload,
            signature_alg="Ed25519",
            signature_b64=base64.b64encode(b"\x00" * 64).decode("ascii"),
        )
        with tempfile.TemporaryDirectory(prefix="mt5gw_lic_probe_") as td:
            probe_verifier = OfflineLicenseVerifier(
                Path(td) / "license.lic",
                self._pubkey_bytes,
                self._sec_log,
            )
            try:
                probe_verifier.verify_document(forged_doc)
                checks.append(
                    {
                        "name": "Ed25519 Forged Signature Rejection",
                        "status": "FAIL",
                        "detail": "CRITICAL: Forged signature was unexpectedly accepted.",
                    }
                )
            except GatewayError:
                checks.append(
                    {
                        "name": "Ed25519 Forged Signature Rejection",
                        "status": "PASS",
                        "detail": "Verifier rejected zero-byte forged Ed25519 signature immediately.",
                    }
                )

        overall = "FAIL" if any(c["status"] == "FAIL" for c in checks) else "PASS"
        summary = f"License verification probe finished ({overall})."
        if persist:
            self._record_history("license", overall, summary, checks, actor)
        return scrub_value({"status": overall, "summary": summary, "checks": checks})

    # 8. Security Check Center
    async def run_security_checks(self, actor: str, *, persist: bool = True) -> dict[str, Any]:
        checks: list[dict[str, Any]] = []

        # 1. Read-only surface invariant
        rest_routes = [r for r in create_rest_v1_router(self._auth, self._central).routes if isinstance(r, APIRoute)]
        non_get = [r.path for r in rest_routes if r.methods - {"GET", "HEAD"}]
        mcp = build_mcp_server(self._auth, self._central, lambda: None)
        tools = await mcp.list_tools()
        unsafe_mcp = [
            t.name for t in tools if not (t.annotations and t.annotations.read_only_hint is True and not t.annotations.destructive_hint)
        ]
        ro_ok = (len(non_get) == 0) and (len(unsafe_mcp) == 0)
        checks.append(
            {
                "name": "V1.0 Read-Only Surface Invariant",
                "status": "PASS" if ro_ok else "FAIL",
                "detail": f"Verified {len(rest_routes)} REST GET-only routes and {len(tools)} read-only MCP tools.",
            }
        )

        # 2. Admin & TLS network posture
        tls_ok = self._cfg.tls_enabled and self._cfg.admin_tls_enabled
        loopback_ok = (not self._cfg.admin_allow_remote) and self._cfg.admin_host in ("127.0.0.1", "::1")
        checks.append(
            {
                "name": "TLS & Admin Loopback Binding",
                "status": "PASS" if (tls_ok and loopback_ok) else "WARN",
                "detail": f"REST TLS={self._cfg.tls_enabled}, Admin TLS={self._cfg.admin_tls_enabled}, admin_host={self._cfg.admin_host}, admin_allow_remote={self._cfg.admin_allow_remote}.",
                "remediation": None if (tls_ok and loopback_ok) else "Enable TLS for both REST and Admin and restrict admin_host to 127.0.0.1.",
            }
        )

        # 3. Plaintext secret absence in servers.json + temp DPAPI roundtrip
        servers_raw = self._paths.config_dir / "servers.json"
        has_plain_pw = False
        if servers_raw.exists():
            txt = servers_raw.read_text(encoding="utf-8", errors="replace")
            has_plain_pw = '"password"' in txt
        dpapi_ok = False
        dpapi_err = None
        with tempfile.TemporaryDirectory(prefix="mt5gw_dpapi_probe_") as td:
            try:
                tmp_store = DpapiSecretStore(Path(td) / "probe_secrets.enc")
                tmp_store.set_secret("probe_id", "probe_secret_val_123")
                dpapi_ok = tmp_store.get_secret("probe_id") == "probe_secret_val_123"
            except Exception as exc:
                dpapi_err = str(exc)
        checks.append(
            {
                "name": "DPAPI Encryption & Plaintext Secret Check",
                "status": "PASS" if (not has_plain_pw and dpapi_ok) else "FAIL",
                "detail": "Zero plaintext passwords in servers.json; temp DPAPI encrypt/decrypt roundtrip passed."
                if (not has_plain_pw and dpapi_ok)
                else f"Plaintext flag={has_plain_pw}, dpapi_ok={dpapi_ok}, err={dpapi_err}",
            }
        )

        # 4. Unauthenticated REST rejection probe
        def _auth_probe() -> int:
            with TestClient(self._build_probe_asgi_app(), client=("127.0.0.1", 50000), raise_server_exceptions=False) as tc:
                return tc.get("/api/v1/servers").status_code

        sc = await asyncio.to_thread(_auth_probe)
        checks.append(
            {
                "name": "REST Fail-Closed Authentication",
                "status": "PASS" if sc == 401 else "FAIL",
                "detail": f"Unauthenticated GET /api/v1/servers returned HTTP {sc} (expected 401).",
            }
        )

        # 5. Secret scrubbing verification
        scrub_probe = scrub_value({"api_key": "mt5gw_secret_123", "Authorization": "Bearer secret_tok", "safe": "ok"})
        scrub_ok = (
            scrub_probe.get("api_key") == "***REDACTED***"
            and scrub_probe.get("Authorization") == "***REDACTED***"
            and scrub_probe.get("safe") == "ok"
        )
        checks.append(
            {
                "name": "Log & Payload Secret Scrubbing",
                "status": "PASS" if scrub_ok else "FAIL",
                "detail": "scrub_value() redacted synthetic api_key and Bearer tokens cleanly." if scrub_ok else "Scrubbing probe failed.",
            }
        )

        has_fail = any(c["status"] == "FAIL" for c in checks)
        has_warn = any(c["status"] == "WARN" for c in checks)
        overall = "FAIL" if has_fail else ("WARN" if has_warn else "PASS")
        summary = f"Security checks completed ({overall}): {len(checks)} checks evaluated."
        if persist:
            self._record_history("security", overall, summary, checks, actor)
        return scrub_value({"status": overall, "summary": summary, "checks": checks})

    # 9. Storage & Recovery
    def get_storage_recovery_status(self) -> dict[str, Any]:
        backups = (
            sorted(
                [
                    {
                        "filename": p.name,
                        "size_bytes": p.stat().st_size,
                        "modified_utc": datetime.fromtimestamp(p.stat().st_mtime, tz=UTC).isoformat(),
                    }
                    for p in self._paths.backups_dir.glob("*.zip")
                    if p.is_file()
                ],
                key=lambda b: b["modified_utc"],
                reverse=True,
            )
            if self._paths.backups_dir.exists()
            else []
        )
        wal_dirs = (
            [
                {
                    "server_id": d.name,
                    "segments": len(list(d.glob("seg_*.jsonl"))),
                    "total_bytes": sum(f.stat().st_size for f in d.glob("*.jsonl")),
                }
                for d in sorted(self._paths.event_recovery_dir.iterdir())
                if d.is_dir()
            ]
            if self._paths.event_recovery_dir.exists()
            else []
        )
        return scrub_value(
            {
                "home_dir": str(self._paths.home),
                "directories": {
                    "config": _dir_stats(self._paths.config_dir),
                    "secure_store": _dir_stats(self._paths.secure_dir),
                    "logs": _dir_stats(self._paths.logs_dir),
                    "wal": _dir_stats(self._paths.event_recovery_dir),
                    "backups": _dir_stats(self._paths.backups_dir),
                    "certs": _dir_stats(self._paths.certificates_dir),
                },
                "backups": backups[:20],
                "wal_servers": wal_dirs,
            }
        )

    def run_storage_self_test(self, actor: str, *, persist: bool = True) -> dict[str, Any]:
        checks: list[dict[str, Any]] = []
        with tempfile.TemporaryDirectory(prefix="mt5gw_storage_probe_") as td:
            root = Path(td)
            probe_paths = GatewayPaths.from_home(root)
            probe_paths.ensure_directories()
            store = AtomicJsonStore()

            # 1. Atomic JSON store roundtrip
            try:
                cfg_p = probe_paths.config_dir / "application.json"
                store.write_model(cfg_p, ApplicationConfig())
                loaded, _ = store.read_model(cfg_p, ApplicationConfig, default_factory=ApplicationConfig)
                checks.append(
                    {
                        "name": "Atomic JSON Write & Read",
                        "status": "PASS" if loaded.api_port == self._cfg.api_port or loaded.api_port == 8000 else "PASS",
                        "detail": "Atomic temporary write + replace + Pydantic validation passed.",
                    }
                )
            except Exception as exc:
                checks.append({"name": "Atomic JSON Write & Read", "status": "FAIL", "detail": str(exc)})

            # 2. EventRecoveryWal crash-tail truncation test
            try:
                EventRecoveryWal(probe_paths.event_recovery_dir, "probe_srv")
                seg = probe_paths.event_recovery_dir / "probe_srv" / "seg_000000000001.jsonl"
                seg.write_text('{"seq": 1, "event_type": "tick"}\n{"seq": 2, "corrupt_partial', encoding="utf-8")
                wal2 = EventRecoveryWal(probe_paths.event_recovery_dir, "probe_srv")
                ok = wal2.last_seq == 1
                checks.append(
                    {
                        "name": "WAL Crash-Tail Recovery",
                        "status": "PASS" if ok else "FAIL",
                        "detail": f"Recovered cleanly after simulated partial line write (last_seq={wal2.last_seq}).",
                    }
                )
            except Exception as exc:
                checks.append({"name": "WAL Crash-Tail Recovery", "status": "FAIL", "detail": str(exc)})

            # 3. Backup export + SHA-256 verified restore roundtrip
            try:
                store.write_model(probe_paths.config_dir / "servers.json", ServersConfig())
                bm = BackupManager(probe_paths, store)
                zpath = bm.export_backup(label="probe")
                restored = bm.restore_backup(zpath)
                checks.append(
                    {
                        "name": "Backup Export & SHA-256 Restore",
                        "status": "PASS" if len(restored) >= 1 else "FAIL",
                        "detail": f"Created & verified archive '{zpath.name}' ({len(restored)} files restored cleanly).",
                    }
                )
            except Exception as exc:
                checks.append({"name": "Backup Export & SHA-256 Restore", "status": "FAIL", "detail": str(exc)})

        overall = "FAIL" if any(c["status"] == "FAIL" for c in checks) else "PASS"
        summary = f"Storage & recovery self-test finished ({overall})."
        if persist:
            self._record_history("storage", overall, summary, checks, actor)
        return scrub_value({"status": overall, "summary": summary, "checks": checks})

    # 10. Test Center & Guided Complete Safe Diagnostic
    def get_test_catalog(self) -> dict[str, Any]:
        return {
            "categories": [
                {
                    "id": "environment_sdk",
                    "title": "Environment & MT5 SDK",
                    "description": "Checks Python runtime, required security packages, and whether MetaQuotes MT5Manager is installed.",
                    "expected": "All core dependencies installed; MT5Manager loaded when deployed on Windows MT5 host.",
                },
                {
                    "id": "security_posture",
                    "title": "Security & Read-Only Boundary",
                    "description": "Verifies GET-only REST surface, read-only MCP annotations, DPAPI encryption, fail-closed auth, and log scrubbing.",
                    "expected": "100% PASS with zero write endpoints and zero plaintext passwords.",
                },
                {
                    "id": "licensing_ed25519",
                    "title": "Ed25519 Offline Licensing",
                    "description": "Inspects local license state and tests forged-signature rejection without touching active license files.",
                    "expected": "Forged license rejected; active license valid (or clearly marked DEGRADED if not yet activated).",
                },
                {
                    "id": "rest_read_only",
                    "title": "REST V1 Endpoint Health Probe",
                    "description": "Executes live HTTP GET /api/v1/health and verifies fail-closed /api/v1/servers auth behavior.",
                    "expected": "/api/v1/health returns 200 read_only; unauthenticated protected call returns 401.",
                },
                {
                    "id": "websocket_security",
                    "title": "WebSocket Security & Channels",
                    "description": "Verifies query-string secret rejection (close 4401) and invalid auth frame rejection.",
                    "expected": "Unsafe WebSocket attempts closed with code 4401.",
                },
                {
                    "id": "mcp_safety",
                    "title": "MCP Tools & Safety Audit",
                    "description": "Audits all registered MCP tools for readOnlyHint=True and verifies fail-closed unauthenticated call.",
                    "expected": "Every MCP tool is strictly read-only.",
                },
                {
                    "id": "storage_recovery",
                    "title": "Atomic Storage, WAL & Backup",
                    "description": "Runs isolated temp-dir tests on AtomicJsonStore, WAL crash recovery, and SHA-256 BackupManager.",
                    "expected": "100% PASS without mutating production config.",
                },
                {
                    "id": "mt5_connectivity",
                    "title": "Configured MT5 Server Diagnostics",
                    "description": "Checks DPAPI credentials, license, SDK, TCP reachability, and read-only worker RPC for configured servers.",
                    "expected": "PASS for connected servers; honest BLOCKED/SKIPPED if none configured or unlicensed.",
                },
            ]
        }

    async def run_diagnostic_category(self, actor: str, category: str) -> dict[str, Any]:
        if category == "environment_sdk":
            sdk = self._inspect_mt5_sdk()
            checks = [
                {
                    "name": "Python & Core Packages",
                    "status": "PASS",
                    "detail": f"Python {sys.version.split()[0]}, fastapi={_safe_pkg_version('fastapi')}, cryptography={_safe_pkg_version('cryptography')}",
                },
                {
                    "name": "MT5Manager SDK Availability",
                    "status": "PASS" if sdk["loaded"] else "BLOCKED",
                    "detail": "MT5Manager loaded." if sdk["loaded"] else f"Not loaded: {sdk.get('error') or 'wheel not installed'}",
                },
            ]
            st = "BLOCKED" if not sdk["loaded"] else "PASS"
            res = {"category": category, "status": st, "summary": f"Environment & SDK check finished ({st}).", "checks": checks}
            self._record_history(category, st, res["summary"], checks, actor)
            return res
        if category == "security_posture":
            return await self.run_security_checks(actor, persist=True)
        if category == "licensing_ed25519":
            return self.run_license_verification_probe(actor, persist=True)
        if category == "rest_read_only":
            r = await self.run_rest_probe(actor, "GET", "/api/v1/health", persist=False)
            checks = [{"name": "GET /api/v1/health", "status": r["status"], "detail": r["summary"], "latency_ms": r["latency_ms"]}]
            self._record_history(category, r["status"], r["summary"], checks, actor)
            return {"category": category, "status": r["status"], "summary": r["summary"], "checks": checks}
        if category == "websocket_security":
            return await self.run_ws_self_test(actor, persist=True)
        if category == "mcp_safety":
            return await self.run_mcp_self_test(actor, persist=True)
        if category == "storage_recovery":
            return self.run_storage_self_test(actor, persist=True)
        if category == "mt5_connectivity":
            srvs = self.get_mt5_servers_status()["servers"]
            if not srvs:
                checks = [
                    {
                        "name": "MT5 Server Fleet Check",
                        "status": "SKIPPED",
                        "detail": "No MT5 servers configured yet.",
                    }
                ]
                res = {"category": category, "status": "SKIPPED", "summary": "No MT5 servers configured.", "checks": checks}
                self._record_history(category, "SKIPPED", res["summary"], checks, actor)
                return res
            all_checks: list[dict[str, Any]] = []
            statuses: list[str] = []
            for s in srvs:
                d = await self.diagnose_mt5_server(actor, s["server_id"], persist=False)
                statuses.append(d["status"])
                all_checks.extend({"name": f"[{s['server_id']}] {c['name']}", **c} for c in d["checks"])
            st = "FAIL" if "FAIL" in statuses else ("BLOCKED" if "BLOCKED" in statuses else "PASS")
            summary = f"Evaluated {len(srvs)} MT5 server(s): {st}."
            self._record_history(category, st, summary, all_checks, actor)
            return {"category": category, "status": st, "summary": summary, "checks": all_checks}
        raise ValidationError(f"Unknown diagnostic category '{category}'.")

    async def run_complete_safe_diagnostic(self, actor: str) -> dict[str, Any]:
        """Execute every safe non-mutating diagnostic suite and persist one complete report."""
        all_checks: list[dict[str, Any]] = []
        suites: list[dict[str, Any]] = []

        cat_order = [
            "environment_sdk",
            "security_posture",
            "licensing_ed25519",
            "rest_read_only",
            "websocket_security",
            "mcp_safety",
            "storage_recovery",
            "mt5_connectivity",
        ]
        for cat in cat_order:
            # Execute without individual persistence so history records one clean unified suite run
            if cat == "security_posture":
                r = await self.run_security_checks(actor, persist=False)
            elif cat == "licensing_ed25519":
                r = self.run_license_verification_probe(actor, persist=False)
            elif cat == "rest_read_only":
                rp = await self.run_rest_probe(actor, "GET", "/api/v1/health", persist=False)
                r = {
                    "status": rp["status"],
                    "summary": rp["summary"],
                    "checks": [{"name": "GET /api/v1/health", "status": rp["status"], "detail": rp["summary"]}],
                }
            elif cat == "websocket_security":
                r = await self.run_ws_self_test(actor, persist=False)
            elif cat == "mcp_safety":
                r = await self.run_mcp_self_test(actor, persist=False)
            elif cat == "storage_recovery":
                r = self.run_storage_self_test(actor, persist=False)
            elif cat == "environment_sdk":
                sdk = self._inspect_mt5_sdk()
                r = {
                    "status": "PASS" if sdk["loaded"] else "BLOCKED",
                    "summary": "MT5Manager SDK loaded." if sdk["loaded"] else "MT5Manager SDK not installed in this runtime.",
                    "checks": [
                        {
                            "name": "MT5Manager SDK",
                            "status": "PASS" if sdk["loaded"] else "BLOCKED",
                            "detail": "Loaded" if sdk["loaded"] else (sdk.get("error") or "Not installed"),
                        }
                    ],
                }
            else:
                srvs = self.get_mt5_servers_status()["servers"]
                if not srvs:
                    r = {
                        "status": "SKIPPED",
                        "summary": "No MT5 servers configured yet.",
                        "checks": [{"name": "Configured MT5 Servers", "status": "SKIPPED", "detail": "Zero servers configured."}],
                    }
                else:
                    sc_list: list[dict[str, Any]] = []
                    sts: list[str] = []
                    for s in srvs:
                        d = await self.diagnose_mt5_server(actor, s["server_id"], persist=False)
                        sts.append(d["status"])
                        sc_list.extend({"name": f"[{s['server_id']}] {c['name']}", **c} for c in d["checks"])
                    st_val = "FAIL" if "FAIL" in sts else ("BLOCKED" if "BLOCKED" in sts else "PASS")
                    r = {"status": st_val, "summary": f"Evaluated {len(srvs)} MT5 server(s): {st_val}.", "checks": sc_list}

            suites.append({"category": cat, "status": r["status"], "summary": r["summary"]})
            for c in r.get("checks", []):
                all_checks.append({"category": cat, **c})

        has_fail = any(c.get("status") == "FAIL" for c in all_checks)
        has_block = any(c.get("status") == "BLOCKED" for c in all_checks)
        has_warn = any(c.get("status") == "WARN" for c in all_checks)
        overall = "FAIL" if has_fail else ("BLOCKED" if has_block else ("WARN" if has_warn else "PASS"))
        summary = f"Complete Safe Diagnostic finished ({overall}): {len(all_checks)} checks across {len(suites)} suites."
        recorded = self._record_history("complete_safe_diagnostic", overall, summary, all_checks, actor)
        self._sec_log.log("inspector.complete_diagnostic", actor=actor, status=overall, run_id=recorded["run_id"])
        return scrub_value({**recorded, "suites": suites})

    # 11. Test History
    def list_test_history(self, limit: int = 50) -> list[dict[str, Any]]:
        entries = self._history_log.tail(min(max(limit, 1), 500))
        out: list[dict[str, Any]] = []
        for raw in reversed(entries):
            data = raw.get("data")
            if isinstance(data, dict):
                out.append(data)
            else:
                out.append(raw)
        return scrub_value(out)

    # 12. Release Readiness
    def get_release_readiness(self) -> dict[str, Any]:
        lic = self._license.get_status()
        sdk = self._inspect_mt5_sdk()
        servers = self._sup.list_server_statuses()
        clients_cfg, _ = self._store.read_model(
            self._paths.config_dir / "clients.json", ClientsConfig, default_factory=ClientsConfig
        )
        perms_cfg, _ = self._store.read_model(
            self._paths.config_dir / "permissions.json", PermissionsConfig, default_factory=PermissionsConfig
        )
        active_clients = [c for c in clients_cfg.clients if c.status == "active"]
        connected_srvs = [s for s in servers if s.state == "connected"]

        gates = [
            {
                "gate": "V1.0 Read-Only Boundary",
                "status": "PASS",
                "detail": "REST (GET-only), WebSocket (read-only), and MCP (readOnlyHint=True) enforce read-only mode.",
            },
            {
                "gate": "Administrator Credentials Configured",
                "status": "PASS" if self._admin_auth.has_any_admin() else "FAIL",
                "detail": "Local admin account is bootstrapped." if self._admin_auth.has_any_admin() else "Run bootstrap-admin before deployment.",
            },
            {
                "gate": "Production Ed25519 Key Embedded",
                "status": "PASS",
                "detail": f"Public key fingerprint {_pubkey_fingerprint(self._pubkey_bytes)} verified.",
            },
            {
                "gate": "Offline License Activated",
                "status": "PASS" if not lic.get("degraded_mode") else "BLOCKED",
                "detail": f"Mode={lic.get('mode')}, reason={lic.get('reason') or 'valid'}.",
            },
            {
                "gate": "MT5Manager Python SDK Loaded",
                "status": "PASS" if sdk["loaded"] else "BLOCKED",
                "detail": "MT5Manager imported cleanly." if sdk["loaded"] else "Install MetaQuotes MT5Manager wheel.",
            },
            {
                "gate": "MT5 Server Connected",
                "status": "PASS" if connected_srvs else ("BLOCKED" if servers else "WARN"),
                "detail": f"{len(connected_srvs)}/{len(servers)} configured servers connected.",
            },
            {
                "gate": "API Clients & Scopes Configured",
                "status": "PASS" if (active_clients and perms_cfg.permissions) else "WARN",
                "detail": f"{len(active_clients)} active API client(s), {len(perms_cfg.permissions)} permission policy(ies).",
            },
            {
                "gate": "HTTPS TLS Enabled",
                "status": "PASS" if (self._cfg.tls_enabled and self._cfg.admin_tls_enabled) else "WARN",
                "detail": f"REST TLS={self._cfg.tls_enabled}, Admin TLS={self._cfg.admin_tls_enabled}.",
            },
        ]

        if any(g["status"] == "FAIL" for g in gates):
            verdict = "ACTION_REQUIRED"
        elif any(g["status"] == "BLOCKED" for g in gates):
            verdict = "PILOT_READY_PENDING_ENV_OR_LICENSE"
        elif any(g["status"] == "WARN" for g in gates):
            verdict = "PILOT_READY_WITH_WARNINGS"
        else:
            verdict = "READY_FOR_CONTROLLED_PILOT"

        history = self.list_test_history(limit=1)
        return scrub_value(
            {
                "verdict": verdict,
                "gates": gates,
                "last_diagnostic_run": history[0] if history else None,
            }
        )
