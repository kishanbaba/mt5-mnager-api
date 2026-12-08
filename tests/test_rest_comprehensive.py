"""Comprehensive REST API V1.0 tests (all 39 GET endpoints, pagination, sorting, empty results, PII & error handling)."""

from __future__ import annotations

import base64
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from mt5_gateway.app_runtime import build_gateway_runtime, create_fastapi_app
from mt5_gateway.core.config_schemas import ClientPermissionPolicy, InterfaceAccess, ServerScopePolicy
from mt5_gateway.core.errors import NotFoundError
from mt5_gateway.core.models import ServerPublicInfo
from mt5_gateway.security.licensing import (
    LicensePayload,
    LicensePolicyHooks,
    canonical_license_bytes,
    read_windows_machine_guid,
)


class FullRestFakeSupervisor:
    """In-memory WorkerSupervisor supporting all 39 REST V1.0 endpoints & deterministic edge cases."""

    def __init__(self) -> None:
        self._users = {
            "srv_1": {
                1001: {
                    "login": 1001, "name": "Alice EUR", "first_name": "Alice", "last_name": "EUR",
                    "group": "real\\eur\\std", "leverage": 100, "balance": 5000.0, "credit": 100.0,
                    "balance_prev_day": 4900.0, "equity_prev_day": 4950.0, "rights": 1,
                    "country": "DE", "email": "alice@test.local", "phone": "+49123456",
                    "company": "Acme", "comment": "", "registration": 1700000000, "last_access": 1700000100,
                },
                1002: {
                    "login": 1002, "name": "VIP User", "first_name": "VIP", "last_name": "User",
                    "group": "real\\eur\\vip", "leverage": 100, "balance": 50000.0, "credit": 0.0,
                    "balance_prev_day": 50000.0, "equity_prev_day": 50000.0, "rights": 1,
                    "country": "CH", "email": "vip@test.local", "phone": "+41123456",
                    "company": "VIP", "comment": "", "registration": 1700000000, "last_access": 1700000100,
                },
                1003: {
                    "login": 1003, "name": "Charlie EUR", "first_name": "Charlie", "last_name": "EUR",
                    "group": "real\\eur\\std", "leverage": 200, "balance": 2000.0, "credit": 0.0,
                    "balance_prev_day": 2000.0, "equity_prev_day": 2000.0, "rights": 1,
                    "country": "FR", "email": "charlie@test.local", "phone": "+33123456",
                    "company": "Beta", "comment": "", "registration": 1700000000, "last_access": 1700000100,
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
        out = [ServerPublicInfo(server_id="srv_1", display_name="Server 1", state="connected")]
        if allowed_server_ids is not None:
            return [s for s in out if s.server_id in allowed_server_ids]
        return out

    async def reload_servers(self) -> None:
        return None

    async def call(self, server_id: str, op: str, params: dict[str, Any] | None = None, timeout_s: float = 30.0) -> Any:
        p = params or {}
        if server_id not in self._users:
            raise NotFoundError(f"Unknown server: {server_id}")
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
                "login": login, "balance": u["balance"], "credit": u["credit"], "equity": u["balance"] + 10.0,
                "floating_pnl": 10.0, "profit": 10.0, "margin": 100.0, "margin_free": u["balance"] - 90.0,
                "margin_level": 5000.0, "margin_leverage": u["leverage"], "currency_digits": 2,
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
            return [await self.call(server_id, "get_group", {"group": g}) for g in sorted({u["group"] for u in self._users[server_id].values()})]
        if op == "list_positions":
            if p.get("login") == 1003:
                return []
            pos = [{
                "position_ticket": 9001, "login": 1001, "symbol": "EURUSD", "action": 0,
                "volume": 100, "volume_ext": 1000000, "price_open": 1.08, "price_current": 1.081,
                "price_sl": 0.0, "price_tp": 0.0, "profit": 10.0, "storage": 0.0,
                "contract_size": 100000.0, "digits": 5, "reason": 0, "comment": "",
                "time_create_msc": 1796680000000, "time_update_msc": 1796681000000,
            }]
            if p.get("login") is not None:
                return [x for x in pos if x["login"] == int(p["login"])]
            return pos
        if op == "get_position_by_ticket":
            if int(p["ticket"]) == 9001:
                return (await self.call(server_id, "list_positions", {}))[0]
            raise NotFoundError("Position ticket not found")
        if op == "list_orders":
            return [{
                "order_ticket": 8001, "login": 1001, "symbol": "EURUSD", "type": 2, "state": 1,
                "volume_initial": 50, "volume_current": 50, "price_order": 1.07, "price_current": 1.08,
                "price_sl": 0.0, "price_tp": 0.0, "price_trigger": 0.0, "position_id": 0,
                "reason": 0, "comment": "", "time_setup_msc": 1796680000000, "time_done_msc": 0, "time_expiration": 0,
            }]
        if op == "get_order":
            if int(p["ticket"]) == 8001:
                return (await self.call(server_id, "list_orders", {}))[0]
            raise NotFoundError("Order not found")
        if op == "list_order_history":
            return (await self.call(server_id, "list_orders", {}))
        if op == "list_deals":
            return [{
                "deal_ticket": 7001, "order_ticket": 6001, "position_id": 9001, "login": 1001,
                "symbol": "EURUSD", "action": 0, "entry": 0, "volume": 100, "volume_ext": 1000000,
                "price": 1.08, "profit": 100.0, "profit_raw": 100.0, "commission": -2.0, "fee": 0.0,
                "storage": 0.0, "reason": 0, "comment": "", "time_msc": 1796680000000,
            }]
        if op == "get_deal":
            if int(p["ticket"]) == 7001:
                return (await self.call(server_id, "list_deals", {}))[0]
            raise NotFoundError("Deal not found")
        if op == "list_symbols":
            return [
                {
                    "symbol": "EURUSD", "path": "Forex\\EURUSD", "description": "Euro",
                    "digits": 5, "point": 0.00001, "contract_size": 100000.0, "currency_base": "EUR",
                    "currency_profit": "USD", "currency_margin": "EUR", "spread": 0,
                    "volume_min": 1, "volume_max": 10000, "volume_step": 1, "trade_mode": 4, "calc_mode": 0,
                },
                {
                    "symbol": "BTCUSD", "path": "Crypto\\BTCUSD", "description": "Bitcoin",
                    "digits": 2, "point": 0.01, "contract_size": 1.0, "currency_base": "BTC",
                    "currency_profit": "USD", "currency_margin": "BTC", "spread": 0,
                    "volume_min": 1, "volume_max": 100, "volume_step": 1, "trade_mode": 4, "calc_mode": 0,
                },
            ]
        if op == "get_symbol":
            return (await self.call(server_id, "list_symbols", {}))[0]
        if op == "get_tick":
            return {"symbol": str(p["symbol"]), "bid": 1.085, "ask": 1.0852, "last": 0.0, "volume": 1, "volume_ext": 100, "datetime_msc": 1796681352000, "flags": 6}
        if op == "get_tick_stat":
            return {"symbol": str(p["symbol"]), "bid_high": 1.09, "bid_low": 1.08, "ask_high": 1.091, "ask_low": 1.081, "last_high": 0.0, "last_low": 0.0, "price_open": 1.082, "price_close": 1.085, "trade_volume": 10, "datetime_msc": 1796681352000}
        if op == "get_market_book":
            return {"symbol": str(p["symbol"]), "datetime_msc": 1796681352000, "flags": 2, "items_total": 1, "items": [{"price": 1.085, "type": 1, "volume": 50}]}
        if op == "get_chart_bars":
            return [{"datetime": 1796680000, "open": 1.08, "high": 1.09, "low": 1.07, "close": 1.085, "tick_volume": 100, "volume": 1000, "spread": 2}]
        if op == "get_tick_history":
            return [{"symbol": str(p["symbol"]), "bid": 1.085, "ask": 1.0852, "last": 0.0, "volume": 1, "bank": "", "flags": 6, "datetime_msc": 1796681352000}]
        if op == "list_daily":
            return [{"datetime": 1796601600, "login": 1001, "group": "real\\eur\\std", "currency": "USD", "balance": 5000.0, "balance_prev_day": 4900.0, "credit": 100.0, "equity_prev_day": 4950.0, "profit": 10.0, "profit_equity": 5010.0, "margin": 100.0, "margin_free": 4910.0, "margin_level": 5010.0, "daily_balance": 100.0, "daily_profit": 10.0, "daily_storage": 0.0, "daily_comm_instant": 0.0}]
        if op == "get_exposure":
            return [{"symbol": "EURUSD", "digits": 5, "price_rate": 1.085, "volume_clients": 1.0, "volume_coverage": 0.0, "volume_net": 1.0}]
        if op == "get_summary":
            return [{"symbol": "EURUSD", "digits": 5, "position_clients": 1, "position_coverage": 0, "volume_buy_clients": 100, "volume_sell_clients": 0, "volume_net": 100, "profit_clients": 10.0, "profit_coverage": 0.0, "profit_uncovered": 10.0}]
        return []


def _setup_full_rest(tmp_path: Path):
    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key().public_bytes_raw()
    rt = build_gateway_runtime(
        tmp_path,
        license_public_key_bytes=pub,
        license_policy_hooks=LicensePolicyHooks(enforce_machine_binding=True, enforce_expiry=False),
    )
    payload = LicensePayload(
        license_id="lic_rest",
        customer_name="REST QA",
        issued_at_utc=datetime.now(UTC) - timedelta(days=1),
        perpetual=True,
        max_mt5_servers=5,
        binding={"machine_guids": [read_windows_machine_guid()]},
    )
    sig = base64.b64encode(priv.sign(canonical_license_bytes(payload))).decode("ascii")
    rt.license_verifier.activate(
        json.dumps({"payload": payload.model_dump(mode="json"), "signature_alg": "Ed25519", "signature_b64": sig})
    )
    sup = FullRestFakeSupervisor()
    rt.supervisor = sup  # type: ignore[assignment]
    rt.central_service._sup = sup  # type: ignore[assignment]
    rt.admin_service._sup = sup  # type: ignore[assignment]
    rt.admin_auth.bootstrap_admin("admin", "AdminSecretPass!2026")
    tok = rt.admin_service.create_client("admin", client_id="cli_full", name="Full REST")["api_key_once"]
    rt.admin_service.set_client_permissions(
        "admin",
        ClientPermissionPolicy(
            client_id="cli_full",
            interfaces=InterfaceAccess(rest=True, websocket=True, mcp=True),
            capabilities=[
                "servers:read", "users:read", "accounts:read", "groups:read",
                "positions:read", "orders:read", "deals:read", "symbols:read",
                "prices:read", "reports:read", "events:read",
            ],
            server_scopes={
                "srv_1": ServerScopePolicy(
                    allowed_groups=["real\\eur\\*"],
                    denied_groups=["real\\eur\\vip"],
                    denied_logins=[9999],
                    allowed_symbols=["EURUSD"],
                    # OD-11 default: full PII visibility without automatic masking
                )
            },
        ),
    )
    app = create_fastapi_app(rt, include_admin=True, manage_supervisor_lifespan=False)
    return rt, TestClient(app, client=("127.0.0.1", 50000)), tok


def test_all_39_rest_get_endpoints_and_od11_unmasked_pii(tmp_path: Path) -> None:
    _, client, tok = _setup_full_rest(tmp_path)
    h = {"Authorization": f"Bearer {tok}"}
    dt_q = {"from_utc": "2010-01-01T00:00:00Z", "to_utc": "2026-12-08T00:00:00Z"}

    # Every single one of 39 endpoints returns 200 and expected shape
    endpoints = [
        ("/api/v1/health", None),
        ("/api/v1/health/ready", None),
        ("/api/v1/client/me", None),
        ("/api/v1/servers", None),
        ("/api/v1/servers/srv_1", None),
        ("/api/v1/servers/srv_1/status", None),
        ("/api/v1/servers/srv_1/users", None),
        ("/api/v1/servers/srv_1/users/logins", None),
        ("/api/v1/servers/srv_1/users/1001", None),
        ("/api/v1/servers/srv_1/accounts", None),
        ("/api/v1/servers/srv_1/accounts/1001", None),
        ("/api/v1/servers/srv_1/groups", None),
        ("/api/v1/servers/srv_1/groups/real\\eur\\std", None),
        ("/api/v1/servers/srv_1/positions", None),
        ("/api/v1/servers/srv_1/positions/9001", None),
        ("/api/v1/servers/srv_1/accounts/1001/positions", None),
        ("/api/v1/servers/srv_1/orders/history", dt_q),
        ("/api/v1/servers/srv_1/orders", None),
        ("/api/v1/servers/srv_1/orders/8001", None),
        ("/api/v1/servers/srv_1/accounts/1001/orders", None),
        ("/api/v1/servers/srv_1/deals", dt_q),
        ("/api/v1/servers/srv_1/deals/7001", None),
        ("/api/v1/servers/srv_1/accounts/1001/deals", dt_q),
        ("/api/v1/servers/srv_1/symbols", None),
        ("/api/v1/servers/srv_1/symbols/EURUSD", None),
        ("/api/v1/servers/srv_1/prices/bars", {**dt_q, "symbol": "EURUSD"}),
        ("/api/v1/servers/srv_1/prices/ticks/history", {**dt_q, "symbol": "EURUSD"}),
        ("/api/v1/servers/srv_1/prices/EURUSD/stat", None),
        ("/api/v1/servers/srv_1/prices/EURUSD/book", None),
        ("/api/v1/servers/srv_1/prices/EURUSD", None),
        ("/api/v1/servers/srv_1/reports/account-summary", {"login": 1001}),
        ("/api/v1/servers/srv_1/reports/group-summary", {"group": "real\\eur\\std"}),
        ("/api/v1/servers/srv_1/reports/pnl", dt_q),
        ("/api/v1/servers/srv_1/reports/volume", dt_q),
        ("/api/v1/servers/srv_1/reports/daily", dt_q),
        ("/api/v1/servers/srv_1/reports/exposure", None),
        ("/api/v1/servers/srv_1/reports/summary", None),
        ("/api/v1/events/poll", None),
        ("/api/v1/servers/srv_1/events/poll", None),
    ]
    assert len(endpoints) == 39
    for url, params in endpoints:
        r = client.get(url, params=params, headers=h)
        assert r.status_code == 200, f"Endpoint {url} failed: {r.status_code} {r.text}"
        assert r.json()["status"] == "ok"

    # OD-11: Verify zero automatic PII masking by default
    u_data = client.get("/api/v1/servers/srv_1/users/1001", headers=h).json()["data"]
    assert u_data["email"] == "alice@test.local"
    assert u_data["phone"] == "+49123456"
    assert u_data["first_name"] == "Alice"
    assert u_data["country"] == "DE"


def test_rest_validation_pagination_empty_tampering_and_rate_limit(tmp_path: Path) -> None:
    rt, client, tok = _setup_full_rest(tmp_path)
    h = {"Authorization": f"Bearer {tok}"}

    # Invalid parameters rejected with 422 / 400
    assert client.get("/api/v1/servers/BAD$ID/users", headers=h).status_code == 422
    assert client.get("/api/v1/servers/srv_1/users/0", headers=h).status_code == 422
    assert client.get("/api/v1/servers/srv_1/positions/0", headers=h).status_code == 422
    assert client.get("/api/v1/servers/srv_1/users", params={"limit": 1001}, headers=h).status_code == 422
    assert client.get("/api/v1/servers/srv_1/prices/bars", params={"symbol": "EURUSD", "from_utc": "2026-01-01T00:00:00Z", "to_utc": "2026-01-02T00:00:00Z", "limit": 1001}, headers=h).status_code == 422
    assert client.get("/api/v1/servers/srv_1/deals", params={"from_utc": "2026-12-08T00:00:00Z", "to_utc": "2026-12-01T00:00:00Z"}, headers=h).status_code == 422
    assert client.get("/api/v1/servers/srv_1/users", params={"sort_by": "__bad__"}, headers=h).status_code == 422
    assert client.get("/api/v1/events/poll", params={"cursors": "badformat"}, headers=h).status_code == 422
    assert client.get("/api/v1/servers/srv_1/users", headers={**h, "Content-Length": "abc"}).status_code == 400

    # Empty result + pagination boundaries
    empty_pos = client.get("/api/v1/servers/srv_1/accounts/1003/positions", headers=h)
    assert empty_pos.status_code == 200
    assert empty_pos.json()["data"] == []
    assert empty_pos.json()["pagination"]["total"] == 0

    p1 = client.get("/api/v1/servers/srv_1/users", params={"limit": 1, "offset": 0, "sort_by": "login"}, headers=h).json()
    assert len(p1["data"]) == 1 and p1["pagination"]["has_more"] is True and p1["pagination"]["total"] == 2
    p2 = client.get("/api/v1/servers/srv_1/users", params={"limit": 1, "offset": 1, "sort_by": "login"}, headers=h).json()
    assert len(p2["data"]) == 1 and p2["pagination"]["has_more"] is False
    # Max page size 1000 allowed
    assert client.get("/api/v1/servers/srv_1/users", params={"limit": 1000}, headers=h).status_code == 200

    # Parameter tampering rejected server-side with 403
    assert client.get("/api/v1/servers/srv_1/positions", params={"group": "real\\eur\\vip"}, headers=h).status_code == 403
    assert client.get("/api/v1/servers/srv_1/users", params={"logins": "1001,1002"}, headers=h).status_code == 403
    assert client.get("/api/v1/servers/srv_1/symbols/BTCUSD", headers=h).status_code == 403
    assert client.get("/api/v1/servers/srv_1/positions", params={"symbol": "BTCUSD"}, headers=h).status_code == 403

    # Rate limit triggers 429
    from mt5_gateway.core.config_schemas import ClientsConfig, RateLimitPolicy

    c_path = rt.paths.config_dir / "clients.json"
    c_cfg, _ = rt.json_store.read_model(c_path, ClientsConfig)
    c_cfg.clients[0].rate_limit = RateLimitPolicy(requests_per_minute=60, burst=2, max_ws_connections=2)
    rt.json_store.write_model(c_path, c_cfg)
    rt.authenticator.reload()
    statuses = [client.get("/api/v1/client/me", headers=h).status_code for _ in range(5)]
    assert 429 in statuses

