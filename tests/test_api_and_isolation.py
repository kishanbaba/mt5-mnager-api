"""Integration, V1.0 read-only boundary, cross-tenant isolation, WS, MCP, and Admin tests."""

from __future__ import annotations

import base64
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from mt5_gateway.app_runtime import build_gateway_runtime, create_fastapi_app
from mt5_gateway.core.config_schemas import (
    ClientPermissionPolicy,
    InterfaceAccess,
    ServerDefinition,
    ServerScopePolicy,
)
from mt5_gateway.core.errors import NotFoundError
from mt5_gateway.core.models import ServerPublicInfo
from mt5_gateway.engine.worker_protocol import ALLOWED_READ_ONLY_OPERATIONS
from mt5_gateway.interfaces.mcp_server import build_mcp_server
from mt5_gateway.security.licensing import (
    LicensePayload,
    LicensePolicyHooks,
    canonical_license_bytes,
    read_windows_machine_guid,
)


class FakeSupervisor:
    """Deterministic in-memory WorkerSupervisor replacement for offline API/isolation tests."""

    def __init__(self, runtime: Any) -> None:
        self._rt = runtime
        self._users = {
            "srv_1": {
                1001: {
                    "login": 1001, "name": "Alice EUR", "first_name": "Alice", "last_name": "EUR",
                    "group": "real\\eur\\std", "leverage": 100, "balance": 5000.0, "credit": 100.0,
                    "balance_prev_day": 4900.0, "equity_prev_day": 4950.0, "rights": 1,
                    "country": "DE", "email": "alice@test.local", "phone": "+49123456",
                    "company": "", "comment": "", "registration": 1700000000, "last_access": 1700000100,
                },
                1002: {
                    "login": 1002, "name": "VIP User", "first_name": "VIP", "last_name": "User",
                    "group": "real\\eur\\vip", "leverage": 100, "balance": 50000.0, "credit": 0.0,
                    "balance_prev_day": 50000.0, "equity_prev_day": 50000.0, "rights": 1,
                    "country": "CH", "email": "vip@test.local", "phone": "+41123456",
                    "company": "", "comment": "", "registration": 1700000000, "last_access": 1700000100,
                },
            },
            "srv_2": {
                2001: {
                    "login": 2001, "name": "Bob Demo", "first_name": "Bob", "last_name": "Demo",
                    "group": "demo\\std", "leverage": 500, "balance": 10000.0, "credit": 0.0,
                    "balance_prev_day": 10000.0, "equity_prev_day": 10000.0, "rights": 1,
                    "country": "UK", "email": "bob@test.local", "phone": "+44123456",
                    "company": "", "comment": "", "registration": 1700000000, "last_access": 1700000100,
                },
            },
        }
        self._login_groups: dict[tuple[str, int], str] = {}

    def resolve_cached_login_group(self, server_id: str, login: int) -> str | None:
        return self._login_groups.get((server_id, login))

    def update_login_group_cache(self, server_id: str, users: list[dict[str, Any]]) -> None:
        for u in users:
            self._login_groups[(server_id, int(u["login"]))] = str(u["group"])

    def has_server(self, server_id: str) -> bool:
        return server_id in self._users

    def list_server_statuses(self, allowed_server_ids: set[str] | None = None) -> list[ServerPublicInfo]:
        out = [
            ServerPublicInfo(server_id="srv_1", display_name="Server 1", state="connected"),
            ServerPublicInfo(server_id="srv_2", display_name="Server 2", state="connected"),
        ]
        if allowed_server_ids is not None:
            return [s for s in out if s.server_id in allowed_server_ids]
        return out

    async def reload_servers(self) -> None:
        return None

    async def call(self, server_id: str, op: str, params: dict[str, Any] | None = None, timeout_s: float = 30.0) -> Any:
        p = params or {}
        if server_id not in self._users:
            raise NotFoundError("Unknown server")
        if op == "get_status":
            return {"connected": True, "bytes_read": 100, "bytes_sent": 50, "server_time": 1796681352}
        if op == "get_user":
            u = self._users[server_id].get(int(p["login"]))
            if not u:
                raise NotFoundError("User not found")
            return u
        if op == "list_users":
            return list(self._users[server_id].values())
        if op == "get_account":
            login = int(p["login"])
            u = self._users[server_id].get(login)
            if not u:
                raise NotFoundError("Account not found")
            return {
                "login": login, "balance": u["balance"], "credit": u["credit"], "equity": u["balance"] + 25.0,
                "floating_pnl": 25.0, "profit": 25.0, "margin": 200.0, "margin_free": u["balance"] - 175.0,
                "margin_level": 2500.0, "margin_leverage": u["leverage"], "currency_digits": 2,
            }
        if op == "list_accounts":
            return [await self.call(server_id, "get_account", {"login": lid}) for lid in self._users[server_id]]
        if op == "get_group":
            return {
                "group": p["group"], "currency": "USD", "currency_digits": 2,
                "margin_call": 50.0, "margin_stop_out": 20.0, "margin_mode": 0,
                "demo_leverage": 100, "permissions_flags": 0, "trade_flags": 0,
            }
        if op == "list_groups":
            groups = sorted({u["group"] for u in self._users[server_id].values()})
            return [await self.call(server_id, "get_group", {"group": g}) for g in groups]
        if op == "list_positions":
            if server_id == "srv_1":
                pos = [{
                    "position_ticket": 9001, "login": 1001, "symbol": "EURUSD", "action": 0,
                    "volume": 100, "volume_ext": 1000000, "price_open": 1.08, "price_current": 1.0825,
                    "price_sl": 0.0, "price_tp": 0.0, "profit": 25.0, "storage": -1.5,
                    "contract_size": 100000.0, "digits": 5, "reason": 0, "comment": "",
                    "time_create_msc": 1796680000000, "time_update_msc": 1796681000000,
                }]
                if p.get("login") is not None:
                    return [x for x in pos if x["login"] == int(p["login"])]
                return pos
            return []
        if op == "get_position_by_ticket":
            if server_id == "srv_1" and int(p["ticket"]) == 9001:
                return (await self.call("srv_1", "list_positions", {}))[0]
            raise NotFoundError("Position ticket not found")
        if op == "list_orders":
            return []
        if op == "list_deals":
            if server_id == "srv_1":
                return [
                    {
                        "deal_ticket": 7001, "order_ticket": 6001, "position_id": 9001, "login": 1001,
                        "symbol": "EURUSD", "action": 0, "entry": 0, "volume": 100, "volume_ext": 1000000,
                        "price": 1.08, "profit": 150.0, "profit_raw": 150.0, "commission": -5.0, "fee": 0.0,
                        "storage": -2.0, "reason": 0, "comment": "", "time_msc": 1796680000000,
                    },
                    {
                        "deal_ticket": 7002, "order_ticket": 0, "position_id": 0, "login": 1001,
                        "symbol": "", "action": 2, "entry": 0, "volume": 0, "volume_ext": 0,
                        "price": 0.0, "profit": 5000.0, "profit_raw": 5000.0, "commission": 0.0, "fee": 0.0,
                        "storage": 0.0, "reason": 0, "comment": "deposit", "time_msc": 1796670000000,
                    },
                    {
                        "deal_ticket": 7003, "order_ticket": 6003, "position_id": 9002, "login": 1002,
                        "symbol": "EURUSD", "action": 1, "entry": 1, "volume": 500, "volume_ext": 5000000,
                        "price": 1.09, "profit": 9999.0, "profit_raw": 9999.0, "commission": 0.0, "fee": 0.0,
                        "storage": 0.0, "reason": 0, "comment": "vip", "time_msc": 1796680000000,
                    },
                ]
            return []
        if op == "get_deal":
            if server_id == "srv_1" and int(p["ticket"]) == 7003:
                return (await self.call("srv_1", "list_deals", {}))[2]
            raise NotFoundError("Deal not found")
        if op == "list_symbols":
            return [{
                "symbol": "EURUSD", "path": "Forex\\EURUSD", "description": "Euro vs US Dollar",
                "digits": 5, "point": 0.00001, "contract_size": 100000.0, "currency_base": "EUR",
                "currency_profit": "USD", "currency_margin": "EUR", "spread": 0,
                "volume_min": 1, "volume_max": 10000, "volume_step": 1, "trade_mode": 4, "calc_mode": 0,
            }]
        if op == "get_tick":
            return {
                "symbol": str(p["symbol"]), "bid": 1.0850, "ask": 1.0852, "last": 0.0,
                "volume": 10, "volume_ext": 100000, "datetime_msc": 1796681352000, "flags": 6,
            }
        if op == "get_market_book":
            return {
                "symbol": str(p["symbol"]),
                "datetime_msc": 1796681352000,
                "flags": 2,
                "items_total": 1,
                "items": [{"price": 1.085, "type": 1, "volume": 50}],
            }
        if op == "get_exposure":
            return [
                {"symbol": "EURUSD", "digits": 5, "price_rate": 1.085, "volume_clients": 1.0, "volume_coverage": 0.0, "volume_net": 1.0}
            ]
        if op == "get_summary":
            return [
                {
                    "symbol": "EURUSD", "digits": 5, "position_clients": 1, "position_coverage": 0,
                    "volume_buy_clients": 100, "volume_sell_clients": 0, "volume_net": 100,
                    "profit_clients": 25.0, "profit_coverage": 0.0, "profit_uncovered": 25.0,
                }
            ]
        return []


def _build_test_gateway(tmp_path: Path):
    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key().public_bytes_raw()
    rt = build_gateway_runtime(
        tmp_path,
        license_public_key_bytes=pub,
        license_policy_hooks=LicensePolicyHooks(enforce_machine_binding=True, enforce_expiry=False),
    )

    # Activate valid perpetual MachineGuid license
    payload = LicensePayload(
        license_id="lic_test",
        customer_name="QA",
        issued_at_utc=datetime.now(UTC) - timedelta(days=1),
        perpetual=True,
        max_mt5_servers=5,
        binding={"machine_guids": [read_windows_machine_guid()]},
    )
    sig = base64.b64encode(priv.sign(canonical_license_bytes(payload))).decode("ascii")
    rt.license_verifier.activate(
        json.dumps({"payload": payload.model_dump(mode="json"), "signature_alg": "Ed25519", "signature_b64": sig})
    )

    # Wire FakeSupervisor cleanly
    fake_sup = FakeSupervisor(rt)
    rt.supervisor = fake_sup  # type: ignore[assignment]
    rt.central_service._sup = fake_sup  # type: ignore[assignment]
    rt.admin_service._sup = fake_sup  # type: ignore[assignment]

    # Bootstrap admin and create two isolated clients
    rt.admin_auth.bootstrap_admin("admin", "AdminSecretPass!2026")
    tok_a = rt.admin_service.create_client("admin", client_id="cli_a", name="Client A")["api_key_once"]
    tok_b = rt.admin_service.create_client("admin", client_id="cli_b", name="Client B")["api_key_once"]

    all_caps = [
        "servers:read", "users:read", "accounts:read", "groups:read",
        "positions:read", "orders:read", "deals:read", "symbols:read",
        "prices:read", "reports:read", "events:read",
    ]
    rt.admin_service.set_client_permissions(
        "admin",
        ClientPermissionPolicy(
            client_id="cli_a",
            interfaces=InterfaceAccess(rest=True, websocket=True, mcp=True),
            capabilities=all_caps,  # type: ignore[arg-type]
            server_scopes={
                "srv_1": ServerScopePolicy(
                    allowed_groups=["real\\eur\\*"],
                    denied_groups=["real\\eur\\vip"],
                    allowed_symbols=["EURUSD"],
                    pii_access="full",
                )
            },
        ),
    )
    rt.admin_service.set_client_permissions(
        "admin",
        ClientPermissionPolicy(
            client_id="cli_b",
            interfaces=InterfaceAccess(rest=True, websocket=True, mcp=False),
            capabilities=all_caps,  # type: ignore[arg-type]
            server_scopes={
                "srv_2": ServerScopePolicy(allowed_groups=["demo\\*"], allowed_symbols=["EURUSD"])
            },
        ),
    )
    app = create_fastapi_app(rt, include_admin=True, manage_supervisor_lifespan=False)
    return rt, app, tok_a, tok_b


def test_v1_readonly_route_and_worker_audit(tmp_path: Path) -> None:
    _, app, _, _ = _build_test_gateway(tmp_path)
    for route in app.routes:
        if isinstance(route, APIRoute) and route.path.startswith("/api/v1"):
            assert route.methods <= {"GET", "HEAD", "OPTIONS"}, f"Write method exposed: {route.path} {route.methods}"

    forbidden_tokens = ("open", "close", "delete", "update", "add", "cancel", "balance", "dealer", "password")
    for op in ALLOWED_READ_ONLY_OPERATIONS:
        assert not any(tok in op for tok in forbidden_tokens), f"Suspicious op in worker protocol: {op}"


def test_rest_isolation_and_reporting_separation(tmp_path: Path) -> None:
    rt, app, tok_a, tok_b = _build_test_gateway(tmp_path)
    client = TestClient(app, client=("127.0.0.1", 50000))
    hdr_a = {"Authorization": f"Bearer {tok_a}"}
    hdr_b = {"Authorization": f"Bearer {tok_b}"}

    # Unauthenticated /health works; /health/ready requires key
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/health/ready").status_code == 401

    # Client A reads authorized user 1001; blocked from VIP 1002, ticket 7003 (belongs to 1002), and srv_2
    assert client.get("/api/v1/servers/srv_1/users/1001", headers=hdr_a).status_code == 200
    assert client.get("/api/v1/servers/srv_1/users/1002", headers=hdr_a).status_code == 403
    assert client.get("/api/v1/servers/srv_1/deals/7003", headers=hdr_a).status_code == 403
    assert client.get("/api/v1/servers/srv_2/users/2001", headers=hdr_a).status_code == 403

    # Client B blocked from srv_1
    assert client.get("/api/v1/servers/srv_1/users/1001", headers=hdr_b).status_code == 403

    # Reporting separates realized_pnl, deposits, floating_pnl, and excludes VIP deal 7003 from Client A
    r_pnl = client.get(
        "/api/v1/servers/srv_1/reports/pnl",
        params={"from_utc": "2026-12-01T00:00:00Z", "to_utc": "2026-12-08T00:00:00Z"},
        headers=hdr_a,
    )
    assert r_pnl.status_code == 200
    pnl_data = r_pnl.json()["data"]
    assert pnl_data["realized_pnl"] == 150.0
    assert pnl_data["balance_deposits"] == 5000.0
    assert pnl_data["current_floating_pnl"] == 23.5  # 25.0 profit - 1.5 storage

    # Token format mt5gw_live_ + X-API-Key header + unlimited date range + sorting + Exposure/Summary/Book
    assert tok_a.startswith("mt5gw_live_")
    assert client.get("/api/v1/servers/srv_1/reports/exposure", headers={"X-API-Key": tok_a}).status_code == 200
    assert client.get("/api/v1/servers/srv_1/reports/summary", headers={"X-API-Key": tok_a}).status_code == 200
    assert client.get("/api/v1/servers/srv_1/prices/EURUSD/book", headers={"X-API-Key": tok_a}).status_code == 200
    r_deals_unlim = client.get(
        "/api/v1/servers/srv_1/deals",
        params={"from_utc": "2010-01-01T00:00:00Z", "to_utc": "2026-12-08T00:00:00Z", "sort_by": "deal_ticket", "sort_order": "desc"},
        headers=hdr_a,
    )
    assert r_deals_unlim.status_code == 200

    # Key rotation keeps old key active during grace window alongside new key
    rot = rt.admin_service.rotate_client_key("admin", "cli_a", grace_hours=1)
    assert client.get("/api/v1/servers/srv_1/users/1001", headers=hdr_a).status_code == 200
    assert client.get("/api/v1/servers/srv_1/users/1001", headers={"Authorization": f"Bearer {rot['api_key_once']}"}).status_code == 200

    # Revoking Client A immediately stops access
    rt.admin_service.set_client_status("admin", "cli_a", "revoked")
    assert client.get("/api/v1/servers/srv_1/users/1001", headers=hdr_a).status_code == 401


def test_websocket_security_and_experimental_gate(tmp_path: Path) -> None:
    rt, app, tok_a, _ = _build_test_gateway(tmp_path)
    client = TestClient(app, client=("127.0.0.1", 50000))

    # Publish an event before connect for WAL replay test
    rt.event_pipeline.publish(server_id="srv_1", channel="server", event_type="server.connected", data={"ok": True})

    with client.websocket_connect("/ws/v1/events", headers={"Authorization": f"Bearer {tok_a}"}) as ws:
        assert ws.receive_json()["op"] == "auth_ok"

        # Unverified channel rejected when experimental flag is False
        ws.send_json({"op": "subscribe", "request_id": "r1", "server_id": "srv_1", "channels": ["deals"]})
        err = ws.receive_json()
        assert err["code"] == "UNVERIFIED_CHANNEL_DISABLED"

        # Write command rejected with READ_ONLY_MODE
        ws.send_json({"op": "open_trade", "request_id": "r2"})
        err_ro = ws.receive_json()
        assert err_ro["code"] == "READ_ONLY_MODE"

        # Verified channel with after_seq=0 replays server event
        ws.send_json({"op": "subscribe", "request_id": "r3", "server_id": "srv_1", "channels": ["server"], "after_seq": 0})
        replayed = ws.receive_json()
        assert replayed["op"] == "event"
        assert replayed["event_type"] == "server.connected"
        sub_ack = ws.receive_json()
        assert sub_ack["op"] == "subscribed"


async def test_mcp_read_only_tools_and_isolation(tmp_path: Path) -> None:
    rt, _, tok_a, _ = _build_test_gateway(tmp_path)
    mcp = build_mcp_server(rt.authenticator, rt.central_service, lambda: tok_a)
    tools = await mcp.list_tools()
    assert len(tools) == 21
    for t in tools:
        assert t.annotations is not None
        assert t.annotations.read_only_hint is True
        assert t.annotations.destructive_hint is False

    assert "EURUSD" in str(await mcp.call_tool("mt5_get_exposure", {"server_id": "srv_1"}))
    assert "EURUSD" in str(await mcp.call_tool("mt5_get_market_book", {"server_id": "srv_1", "symbol": "EURUSD"}))

    # Allowed user works; VIP 1002 returns FORBIDDEN_SCOPE
    res_ok = await mcp.call_tool("mt5_get_user", {"server_id": "srv_1", "login": 1001})
    assert "Alice EUR" in str(res_ok)
    res_denied = await mcp.call_tool("mt5_get_user", {"server_id": "srv_1", "login": 1002})
    assert "FORBIDDEN_SCOPE" in str(res_denied)


def test_admin_panel_loopback_csrf_and_secret_masking(tmp_path: Path) -> None:
    rt, app, _, _ = _build_test_gateway(tmp_path)
    client = TestClient(app, base_url="https://127.0.0.1:8443", client=("127.0.0.1", 50000))

    # Unauthenticated admin API rejected
    assert client.get("/admin/api/dashboard").status_code == 401

    login_r = client.post("/admin/api/login", json={"username": "admin", "password": "AdminSecretPass!2026"})
    assert login_r.status_code == 200
    csrf = login_r.json()["csrf_token"]

    # Upsert server stores secret in DPAPI and masks output
    srv_def = ServerDefinition(
        server_id="demo_1",
        display_name="Demo 1",
        address="127.0.0.1:443",
        manager_login=1001,
        password_secret_id="pwd_demo_1",
        enabled=False,
    )
    # Missing CSRF fails
    assert client.post("/admin/api/servers", json={"definition": srv_def.model_dump(), "password": "SecretMT5!"}).status_code == 401
    # Valid CSRF succeeds
    r_add = client.post(
        "/admin/api/servers",
        headers={"X-CSRF-Token": csrf},
        json={"definition": srv_def.model_dump(), "password": "SecretMT5!"},
    )
    assert r_add.status_code == 200

    r_list = client.get("/admin/api/servers")
    assert r_list.status_code == 200
    assert "SecretMT5!" not in r_list.text
    assert r_list.json()["servers"][0]["password_masked"] == "********"


    # Remote IP rejected by Admin Panel when admin_allow_remote=False
    remote_client = TestClient(app, client=("203.0.113.99", 50000))
    assert remote_client.get("/admin").status_code == 403


def test_tick_throttling_and_admin_tls_cert_generation(tmp_path: Path) -> None:
    from mt5_gateway.app_runtime import ensure_local_admin_tls_cert

    rt, _, _, _ = _build_test_gateway(tmp_path)
    ev1 = rt.event_pipeline.publish(server_id="srv_1", channel="ticks", event_type="price.tick", symbol="EURUSD", data={"bid": 1.1})
    ev2 = rt.event_pipeline.publish(server_id="srv_1", channel="ticks", event_type="price.tick", symbol="EURUSD", data={"bid": 1.2})
    assert ev1 is not None and ev1.seq is None
    # Immediate duplicate within 100ms throttle window coalesced/dropped
    assert ev2 is None

    cert_p, key_p = ensure_local_admin_tls_cert(rt.paths, rt.app_config)
    assert cert_p.exists() and key_p.exists()

