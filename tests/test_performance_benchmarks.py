"""Reproducible performance measurements (REST latency, WAL throughput, 5k historical rollup, memory/CPU)."""

from __future__ import annotations

import base64
import ctypes
import ctypes.wintypes
import json
import os
import statistics
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from mt5_gateway.app_runtime import build_gateway_runtime, create_fastapi_app
from mt5_gateway.core.config_schemas import ClientPermissionPolicy, InterfaceAccess, ServerScopePolicy
from mt5_gateway.core.models import ServerPublicInfo
from mt5_gateway.engine.event_pipeline import SubscriberQueue
from mt5_gateway.security.licensing import LicensePayload, canonical_license_bytes, read_windows_machine_guid


class _BenchSupervisor:
    def __init__(self, n_deals: int = 5000) -> None:
        self._users = [
            {
                "login": 1001, "name": "Bench User", "first_name": "Bench", "last_name": "User",
                "group": "real\\eur\\std", "leverage": 100, "balance": 10000.0, "credit": 0.0,
                "balance_prev_day": 10000.0, "equity_prev_day": 10000.0, "rights": 1,
                "country": "DE", "email": "bench@test.local", "phone": "+1", "company": "",
                "comment": "", "registration": 1700000000, "last_access": 1700000100,
            }
        ]
        self._deals = [
            {
                "deal_ticket": i + 1, "order_ticket": i + 1, "position_id": 1, "login": 1001,
                "symbol": "EURUSD", "action": i % 2, "entry": 0, "volume": 10, "volume_ext": 100000,
                "price": 1.08, "profit": 1.25, "profit_raw": 1.25, "commission": -0.1, "fee": 0.0,
                "storage": 0.0, "reason": 0, "comment": "", "time_msc": 1796680000000 + i,
            }
            for i in range(n_deals)
        ]

    def resolve_cached_login_group(self, server_id: str, login: int) -> str | None:
        return "real\\eur\\std"

    def update_login_group_cache(self, server_id: str, users: list[dict[str, Any]]) -> None:
        return None

    def has_server(self, server_id: str) -> bool:
        return server_id == "srv_bench"

    def list_server_statuses(self, allowed_server_ids: set[str] | None = None) -> list[ServerPublicInfo]:
        return [ServerPublicInfo(server_id="srv_bench", display_name="Bench", state="connected")]

    async def reload_servers(self) -> None:
        return None

    async def call(self, server_id: str, op: str, params: dict[str, Any] | None = None, timeout_s: float = 30.0) -> Any:
        if op == "list_users":
            return self._users
        if op == "get_user":
            return self._users[0]
        if op == "list_deals":
            return self._deals
        if op == "list_positions":
            return []
        return []


def _current_rss_mb() -> float:
    if os.name != "nt":
        return 0.0

    class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.wintypes.DWORD),
            ("PageFaultCount", ctypes.wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    pmc = _PROCESS_MEMORY_COUNTERS()
    pmc.cb = ctypes.sizeof(_PROCESS_MEMORY_COUNTERS)
    k32 = ctypes.windll.kernel32
    k32.GetCurrentProcess.restype = ctypes.wintypes.HANDLE
    k32.K32GetProcessMemoryInfo.argtypes = [ctypes.wintypes.HANDLE, ctypes.c_void_p, ctypes.wintypes.DWORD]
    k32.K32GetProcessMemoryInfo.restype = ctypes.wintypes.BOOL
    handle = k32.GetCurrentProcess()
    k32.K32GetProcessMemoryInfo(handle, ctypes.byref(pmc), pmc.cb)
    return round(pmc.WorkingSetSize / (1024 * 1024), 2)


def test_measured_rest_wal_large_history_and_backpressure_benchmarks(tmp_path: Path) -> None:
    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key().public_bytes_raw()
    rt = build_gateway_runtime(tmp_path, license_public_key_bytes=pub)
    payload = LicensePayload(
        license_id="lic_bench",
        customer_name="Bench",
        issued_at_utc=datetime.now(UTC) - timedelta(days=1),
        perpetual=True,
        max_mt5_servers=5,
        binding={"machine_guids": [read_windows_machine_guid()]},
    )
    sig = base64.b64encode(priv.sign(canonical_license_bytes(payload))).decode("ascii")
    rt.license_verifier.activate(
        json.dumps({"payload": payload.model_dump(mode="json"), "signature_alg": "Ed25519", "signature_b64": sig})
    )
    sup = _BenchSupervisor(n_deals=5000)
    rt.supervisor = sup  # type: ignore[assignment]
    rt.central_service._sup = sup  # type: ignore[assignment]
    rt.admin_auth.bootstrap_admin("admin", "StrongAdminPass!2026")
    tok = rt.admin_service.create_client("admin", client_id="cli_bench", name="Bench")["api_key_once"]
    from mt5_gateway.core.config_schemas import ClientsConfig, RateLimitPolicy

    c_path = rt.paths.config_dir / "clients.json"
    c_cfg, _ = rt.json_store.read_model(c_path, ClientsConfig)
    c_cfg.clients[0].rate_limit = RateLimitPolicy(requests_per_minute=60_000, burst=1000, max_ws_connections=10)
    rt.json_store.write_model(c_path, c_cfg)
    rt.authenticator.reload()
    rt.admin_service.set_client_permissions(
        "admin",
        ClientPermissionPolicy(
            client_id="cli_bench",
            interfaces=InterfaceAccess(rest=True, websocket=True, mcp=False),
            capabilities=["servers:read", "users:read", "deals:read", "reports:read", "events:read"],
            server_scopes={"srv_bench": ServerScopePolicy(allowed_groups=["real\\eur\\*"])},
        ),
    )

    app = create_fastapi_app(rt, include_admin=False, manage_supervisor_lifespan=False)
    client = TestClient(app, client=("127.0.0.1", 50000))
    h = {"Authorization": f"Bearer {tok}"}

    # Warm Argon2id cache once, then measure 100 REST GET requests
    t0_cold = time.perf_counter()
    assert client.get("/api/v1/servers/srv_bench/users/1001", headers=h).status_code == 200
    cold_ms = (time.perf_counter() - t0_cold) * 1000.0

    latencies_ms: list[float] = []
    cpu_t0 = time.process_time()
    for _ in range(100):
        s = time.perf_counter()
        assert client.get("/api/v1/servers/srv_bench/users/1001", headers=h).status_code == 200
        latencies_ms.append((time.perf_counter() - s) * 1000.0)
    rest_cpu_s = time.process_time() - cpu_t0

    # Large 5,000-deal historical P&L rollup & max-page deal query
    t_hist0 = time.perf_counter()
    r_pnl = client.get(
        "/api/v1/servers/srv_bench/reports/pnl",
        params={"from_utc": "2020-01-01T00:00:00Z", "to_utc": "2026-12-08T00:00:00Z"},
        headers=h,
    )
    assert r_pnl.status_code == 200 and r_pnl.json()["data"]["deal_count"] == 5000
    pnl_5k_ms = (time.perf_counter() - t_hist0) * 1000.0

    # WAL publish throughput (200 sequential non-tick events)
    t_wal0 = time.perf_counter()
    for i in range(200):
        rt.event_pipeline.publish(
            server_id="srv_bench", channel="server", event_type="server.connected", data={"i": i}
        )
    wal_elapsed_s = time.perf_counter() - t_wal0
    wal_eps = 200.0 / max(wal_elapsed_s, 1e-6)

    # Backpressure verification: slow subscriber with maxsize=5 triggers closed_slow instead of blocking
    import asyncio

    async def _check_backpressure() -> bool:
        rt.event_pipeline.bind_loop(asyncio.get_running_loop())
        sub = SubscriberQueue("sub_bp", "cli_bench", "srv_bench", {"server"}, [], [], [], max_size=5)
        rt.event_pipeline.register_subscription(sub)
        for i in range(12):
            rt.event_pipeline.publish(server_id="srv_bench", channel="server", event_type="server.connected", data={"bp": i})
        await asyncio.sleep(0.05)
        rt.event_pipeline.unregister_subscription("sub_bp")
        return sub.closed_slow

    closed_slow = asyncio.run(_check_backpressure())
    assert closed_slow is True

    # WebSocket replay + live delivery throughput benchmark (200 events)
    t_ws0 = time.perf_counter()
    with client.websocket_connect("/ws/v1/events", headers={"Authorization": f"Bearer {tok}"}) as ws:
        assert ws.receive_json()["op"] == "auth_ok"
        ws.send_json({"op": "subscribe", "request_id": "bench_ws", "server_id": "srv_bench", "channels": ["server"], "after_seq": 0})
        ws_recv = 0
        while True:
            msg = ws.receive_json()
            if msg.get("op") == "event":
                ws_recv += 1
            elif msg.get("op") == "subscribed":
                break
    ws_elapsed_s = max(time.perf_counter() - t_ws0, 1e-6)
    ws_eps = ws_recv / ws_elapsed_s

    latencies_ms.sort()
    p50_ms = statistics.median(latencies_ms)
    p95_ms = latencies_ms[int(0.95 * len(latencies_ms)) - 1]
    rss_mb = _current_rss_mb()

    # Emit structured benchmark facts (captured cleanly by pytest -s or test reports)
    metrics = {
        "rest_cold_auth_ms": round(cold_ms, 2),
        "rest_warm_p50_ms": round(p50_ms, 2),
        "rest_warm_p95_ms": round(p95_ms, 2),
        "rest_100_cpu_s": round(rest_cpu_s, 3),
        "pnl_5k_deals_ms": round(pnl_5k_ms, 2),
        "wal_200_events_eps": round(wal_eps, 1),
        "ws_replay_events": ws_recv,
        "ws_replay_eps": round(ws_eps, 1),
        "slow_consumer_backpressure_triggered": closed_slow,
        "process_rss_mb": rss_mb,
    }
    print("BENCHMARK_METRICS=" + json.dumps(metrics))
    assert p95_ms > 0.0 and wal_eps > 0.0
