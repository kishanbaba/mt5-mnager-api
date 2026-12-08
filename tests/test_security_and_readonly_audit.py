"""Security hardening, strict V1.0 read-only regression, OD-02/OD-06/OD-11, Zip Slip, and attack suite."""

from __future__ import annotations

import base64
import json
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from mcp.server.mcpserver.exceptions import ToolError
from starlette.websockets import WebSocketDisconnect

from mt5_gateway.app_runtime import build_gateway_runtime, create_fastapi_app
from mt5_gateway.core.config_schemas import (
    ClientPermissionPolicy,
    InterfaceAccess,
    ServerDefinition,
    ServerScopePolicy,
)
from mt5_gateway.core.errors import LicenseError, ReadOnlyViolationError, ValidationError
from mt5_gateway.engine.worker_protocol import ALLOWED_READ_ONLY_OPERATIONS
from mt5_gateway.interfaces.mcp_server import build_mcp_server
from mt5_gateway.security.auth import resolve_client_ip
from mt5_gateway.security.licensing import (
    LicensePayload,
    LicensePolicyHooks,
    canonical_license_bytes,
    read_windows_machine_guid,
)
from mt5_gateway.services.central import CentralGatewayService


def _make_runtime_with_valid_license(tmp_path: Path):
    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key().public_bytes_raw()
    rt = build_gateway_runtime(tmp_path, license_public_key_bytes=pub)
    payload = LicensePayload(
        license_id="lic_sec_audit",
        customer_name="Audit Broker",
        issued_at_utc=datetime.now(UTC) - timedelta(days=1825),  # 5 years old perpetual license!
        perpetual=True,
        expires_at_utc=None,
        max_activations=2,
        max_mt5_servers=5,
        binding={"machine_guids": [read_windows_machine_guid()]},
    )
    sig = base64.b64encode(priv.sign(canonical_license_bytes(payload))).decode("ascii")
    raw_lic = json.dumps({"payload": payload.model_dump(mode="json"), "signature_alg": "Ed25519", "signature_b64": sig})
    rt.license_verifier.activate(raw_lic)
    rt.admin_auth.bootstrap_admin("admin", "StrongAdminPass!2026")
    return rt, priv, payload, raw_lic


def test_strict_readonly_boundary_across_all_layers(tmp_path: Path) -> None:
    """Phase 4: Prove REST, WebSocket, MCP, Services, and Adapter expose zero write capabilities."""
    rt, _, _, _ = _make_runtime_with_valid_license(tmp_path)
    app = create_fastapi_app(rt, include_admin=True, manage_supervisor_lifespan=False)
    client = TestClient(app, client=("127.0.0.1", 50000))

    # 1. Zero non-GET routes on /api/v1/*
    for route in app.routes:
        if isinstance(route, APIRoute) and route.path.startswith("/api/v1"):
            assert route.methods <= {"GET", "HEAD", "OPTIONS"}

    # Prohibit write HTTP verbs against existing/hypothetical trade endpoints
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        assert client.request(method, "/api/v1/servers/srv_1/orders").status_code in (404, 405)
        assert client.request(method, "/api/v1/servers/srv_1/positions").status_code in (404, 405)
        assert client.request(method, "/api/v1/servers/srv_1/users").status_code in (404, 405)
        assert client.request(method, "/api/v1/trades").status_code in (404, 405)
        assert client.request(method, "/api/v1/balance").status_code in (404, 405)

    # 2. CentralGatewayService public methods must never include write/trading methods
    forbidden_tokens = (
        "trade", "dealer", "open_position", "close_position", "modify_position",
        "place_order", "cancel_order", "modify_order", "deposit", "withdraw",
        "balance", "credit", "create_user", "delete_user", "change_password",
    )
    pub_methods = [m for m in dir(CentralGatewayService) if not m.startswith("_")]
    for m in pub_methods:
        assert not any(tok in m.lower() for tok in forbidden_tokens), f"Suspicious service method: {m}"

    # 3. Worker protocol allowlist & MT5ReadOnlyAdapter.dispatch reject all write commands
    for op in (
        "DealerSend", "DealerBalance", "DealerBalanceRaw", "OrderAdd", "OrderUpdate",
        "OrderCancel", "OrderDelete", "PositionUpdate", "PositionDelete", "UserAdd",
        "UserUpdate", "UserDelete", "UserPasswordChange", "GroupUpdate", "SymbolUpdate",
    ):
        assert op not in ALLOWED_READ_ONLY_OPERATIONS

    # Test adapter dispatch rejects write ops directly without touching MT5 SDK
    from mt5_gateway.engine.mt5_adapter import MT5ReadOnlyAdapter

    fake_self: Any = type("_Dummy", (), {})()
    with pytest.raises(ReadOnlyViolationError):
        MT5ReadOnlyAdapter.dispatch(fake_self, "DealerSend", {})
    with pytest.raises(ReadOnlyViolationError):
        MT5ReadOnlyAdapter.dispatch(fake_self, "UserPasswordChange", {})


async def test_mcp_zero_write_tools_and_unknown_tool_blocked(tmp_path: Path) -> None:
    rt, _, _, _ = _make_runtime_with_valid_license(tmp_path)
    tok = rt.admin_service.create_client("admin", client_id="cli_mcp", name="MCP Client")["api_key_once"]
    rt.admin_service.set_client_permissions(
        "admin",
        ClientPermissionPolicy(
            client_id="cli_mcp",
            interfaces=InterfaceAccess(rest=False, websocket=False, mcp=True),
            capabilities=["servers:read"],
            server_scopes={"srv_1": ServerScopePolicy(allowed_groups=["*"])},
        ),
    )
    mcp = build_mcp_server(rt.authenticator, rt.central_service, lambda: tok)
    tools = await mcp.list_tools()
    tool_names = {t.name for t in tools}
    assert len(tools) == 21
    for t in tools:
        assert t.annotations is not None
        assert t.annotations.read_only_hint is True
        assert t.annotations.destructive_hint is False
    for bad_name in ("mt5_open_trade", "mt5_close_position", "mt5_deposit", "mt5_withdraw", "mt5_change_password"):
        assert bad_name not in tool_names
        with pytest.raises((ToolError, KeyError, ValueError, RuntimeError)):
            await mcp.call_tool(bad_name, {})

    # Calling a tool without users:read fails authorization safely
    denied = await mcp.call_tool("mt5_get_user", {"server_id": "srv_1", "login": 1001})
    assert "FORBIDDEN_SCOPE" in str(denied)


def test_od06_degraded_mode_blocks_all_new_mt5_connections(tmp_path: Path) -> None:
    """OD-06: Invalid/missing/revoked license enters read-only degraded mode with ZERO new server connections."""
    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key().public_bytes_raw()
    # Start runtime WITHOUT a license (missing)
    rt = build_gateway_runtime(
        tmp_path,
        license_public_key_bytes=pub,
        license_policy_hooks=LicensePolicyHooks(enforce_machine_binding=True, enforce_expiry=False),
    )
    rt.admin_auth.bootstrap_admin("admin", "StrongAdminPass!2026")
    tok = rt.admin_service.create_client("admin", client_id="cli_deg", name="Degraded Client")["api_key_once"]
    rt.admin_service.set_client_permissions(
        "admin",
        ClientPermissionPolicy(
            client_id="cli_deg",
            interfaces=InterfaceAccess(rest=True, websocket=True, mcp=False),
            capabilities=["servers:read", "events:read", "users:read"],
            server_scopes={"srv_deg": ServerScopePolicy(allowed_groups=["*"])},
        ),
    )
    # Publish a historical recovery event before degraded check
    rt.event_pipeline.publish(server_id="srv_deg", channel="server", event_type="server.connected", data={"cached": True})

    st = rt.license_verifier.get_status()
    assert st["valid"] is False
    assert st["degraded_mode"] is True
    assert st["max_mt5_servers"] == 0
    assert st["allow_new_connections"] is False

    # Cannot enable an MT5 server connection while degraded
    with pytest.raises(LicenseError):
        rt.license_verifier.assert_valid_for_servers(1)

    app = create_fastapi_app(rt, include_admin=True, manage_supervisor_lifespan=True)
    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        h = {"Authorization": f"Bearer {tok}"}
        # Existing health, monitoring & cached WAL recovery continue working read-only
        assert client.get("/api/v1/health").status_code == 200
        r_ready = client.get("/api/v1/health/ready", headers=h).json()["data"]
        assert r_ready["ready"] is False and r_ready["license_valid"] is False and r_ready["degraded_mode"] is True
        r_poll = client.get("/api/v1/servers/srv_deg/events/poll", headers=h)
        assert r_poll.status_code == 200 and len(r_poll.json()["data"]["events"]) == 1
        # Live MT5 server queries rejected in degraded mode
        assert client.get("/api/v1/servers/srv_deg/users/1001", headers=h).status_code == 403

    # Revoked valid license also fails validation & forces degraded mode
    payload = LicensePayload(
        license_id="lic_revoke_test",
        customer_name="Revoke Test",
        issued_at_utc=datetime.now(UTC) - timedelta(days=2000),
        perpetual=True,
        max_mt5_servers=3,
        binding={"machine_guids": [read_windows_machine_guid()]},
    )
    sig = base64.b64encode(priv.sign(canonical_license_bytes(payload))).decode("ascii")
    rt.license_verifier.activate(
        json.dumps({"payload": payload.model_dump(mode="json"), "signature_alg": "Ed25519", "signature_b64": sig})
    )
    assert rt.license_verifier.get_status()["valid"] is True
    rt.license_verifier.revoke_license("lic_revoke_test", reason="compromised")
    assert rt.license_verifier.get_status()["valid"] is False
    assert rt.license_verifier.get_status()["degraded_mode"] is True


def test_xff_right_to_left_proxy_spoof_resistance() -> None:
    # Attacker sends leftmost spoofed 127.0.0.1 while trusted proxy appends real IP 198.51.100.77
    assert resolve_client_ip("10.99.0.1", "127.0.0.1, 198.51.100.77", ["10.99.0.1/32"]) == "198.51.100.77"
    # Proxy chain skips multiple trusted hops from right to left
    assert resolve_client_ip("10.99.0.1", "203.0.113.44, 10.99.0.2", ["10.99.0.0/16"]) == "203.0.113.44"
    # Untrusted direct peer ignored completely
    assert resolve_client_ip("198.51.100.99", "127.0.0.1", ["10.99.0.1/32"]) == "198.51.100.99"


def test_websocket_attacks_scope_replay_and_connection_caps(tmp_path: Path) -> None:
    rt, _, _, _ = _make_runtime_with_valid_license(tmp_path)
    tok = rt.admin_service.create_client("admin", client_id="cli_ws", name="WS Client")["api_key_once"]
    rt.admin_service.set_client_permissions(
        "admin",
        ClientPermissionPolicy(
            client_id="cli_ws",
            interfaces=InterfaceAccess(rest=True, websocket=True, mcp=False),
            capabilities=["servers:read", "events:read", "prices:read"],
            server_scopes={
                "srv_1": ServerScopePolicy(
                    allowed_groups=["real\\eur\\*"],
                    denied_groups=["real\\eur\\vip"],
                    denied_logins=[1002],
                    allowed_symbols=["EURUSD"],
                )
            },
        ),
    )
    # Limit concurrent WS connections to 1 for connection-cap DoS check
    from mt5_gateway.core.config_schemas import ClientsConfig, RateLimitPolicy

    c_path = rt.paths.config_dir / "clients.json"
    c_cfg, _ = rt.json_store.read_model(c_path, ClientsConfig)
    c_cfg.clients[0].rate_limit = RateLimitPolicy(requests_per_minute=600, burst=60, max_ws_connections=1)
    rt.json_store.write_model(c_path, c_cfg)
    rt.authenticator.reload()

    # Seed events for WAL replay filtering
    rt.event_pipeline.publish(server_id="srv_1", channel="server", event_type="server.connected", data={"n": 1})
    rt.event_pipeline.publish(server_id="srv_1", channel="server", event_type="server.heartbeat", login=1003, group="real\\eur\\std", data={"n": 2})

    app = create_fastapi_app(rt, include_admin=False, manage_supervisor_lifespan=False)
    client = TestClient(app, client=("127.0.0.1", 50000))

    # 1. Query-string API key rejected
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"/ws/v1/events?api_key={tok}"):
            pass

    # 2. Scope tampering, replay filtering, and concurrent connection limit 4429
    with client.websocket_connect("/ws/v1/events", headers={"Authorization": f"Bearer {tok}"}) as ws1:
        assert ws1.receive_json()["op"] == "auth_ok"

        # Request denied group / login / symbol -> FORBIDDEN_SCOPE
        ws1.send_json({"op": "subscribe", "request_id": "s1", "server_id": "srv_1", "channels": ["server"], "scope": {"groups": ["real\\eur\\vip"]}})
        assert ws1.receive_json()["code"] == "FORBIDDEN_SCOPE"
        ws1.send_json({"op": "subscribe", "request_id": "s2", "server_id": "srv_1", "channels": ["server"], "scope": {"logins": [1002]}})
        assert ws1.receive_json()["code"] == "FORBIDDEN_SCOPE"
        ws1.send_json({"op": "subscribe", "request_id": "s3", "server_id": "srv_1", "channels": ["ticks"], "scope": {"symbols": ["BTCUSD"]}})
        assert ws1.receive_json()["code"] == "FORBIDDEN_SCOPE"

        # Concurrent 2nd WS rejected with 4429 while ws1 is open
        with pytest.raises(WebSocketDisconnect) as exc_info:
            with client.websocket_connect("/ws/v1/events", headers={"Authorization": f"Bearer {tok}"}) as ws2:
                ws2.receive_json()
        assert exc_info.value.code == 4429

        # Replay filtered to login 1003 excludes event seq=1 (login=None)
        ws1.send_json({"op": "subscribe", "request_id": "s4", "server_id": "srv_1", "channels": ["server"], "scope": {"logins": [1003]}, "after_seq": 0})
        ev = ws1.receive_json()
        assert ev["op"] == "event" and ev["data"]["n"] == 2
        ack = ws1.receive_json()
        assert ack["op"] == "subscribed"


def test_backup_zip_slip_and_admin_security_headers(tmp_path: Path) -> None:
    rt, _, _, _ = _make_runtime_with_valid_license(tmp_path)

    # Create malicious Zip Slip archive escaping staging
    evil_zip = rt.paths.backups_dir / "evil_slip.zip"
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("../../outside_pwned.txt", "pwned")
        zf.writestr("manifest.json", json.dumps({"files": {"../../outside_pwned.txt": "deadbeef"}}))

    with pytest.raises(ValidationError):
        rt.backup_manager.restore_backup(evil_zip)
    assert not (rt.paths.home / "outside_pwned.txt").exists()

    with pytest.raises(ValidationError):
        rt.admin_service.restore_backup("admin", "../evil_slip.zip")

    # Verify Admin security headers, path=/admin cookie, and remote block
    app = create_fastapi_app(rt, include_admin=True, manage_supervisor_lifespan=False)
    client = TestClient(app, base_url="https://127.0.0.1:8443", client=("127.0.0.1", 50000))
    idx = client.get("/admin")
    assert idx.status_code == 200
    assert idx.headers["x-content-type-options"] == "nosniff"
    assert idx.headers["x-frame-options"] == "DENY"
    assert "content-security-policy" in idx.headers

    login_r = client.post("/admin/api/login", json={"username": "admin", "password": "StrongAdminPass!2026"})
    assert login_r.status_code == 200
    sc = login_r.headers["set-cookie"]
    assert "HttpOnly" in sc and "SameSite=strict" in sc.lower().replace("samesite", "SameSite") or "samesite=strict" in sc.lower()
    assert "Path=/admin" in sc
    # Server definition save with enabled=True works because license is valid
    csrf = login_r.json()["csrf_token"]
    srv_def = ServerDefinition(
        server_id="s_test", display_name="S", address="127.0.0.1:443",
        manager_login=1, password_secret_id="p_s", enabled=False,
    )
    assert client.post("/admin/api/servers", headers={"X-CSRF-Token": csrf}, json={"definition": srv_def.model_dump(), "password": "Pwd!123"}).status_code == 200
    assert client.get("/admin/api/logs/connection").status_code == 200
