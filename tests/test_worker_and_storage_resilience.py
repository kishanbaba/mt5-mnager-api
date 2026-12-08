"""Multi-worker subprocess IPC resilience, crash/restart, token replay, timeout, and storage recovery tests."""

from __future__ import annotations

import asyncio
import base64
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from mt5_gateway.app_runtime import build_gateway_runtime
from mt5_gateway.core.config_schemas import ApplicationConfig, ServerDefinition
from mt5_gateway.core.errors import ServerUnavailableError
from mt5_gateway.core.models import EventScope, GatewayEvent
from mt5_gateway.security.licensing import LicensePayload, canonical_license_bytes
from mt5_gateway.storage.atomic_json import AtomicJsonStore
from mt5_gateway.storage.event_wal import EventRecoveryWal

_MOCK_MT5MANAGER_PY = '''
from enum import IntEnum
from pathlib import Path

class EnMTAPIRetcode(IntEnum):
    MT_RET_OK = 0
    MT_RET_ERR_NETWORK = 7
    MT_RET_ERR_CONNECTION = 8
    MT_RET_ERR_NOTFOUND = 13

class ManagerAPI:
    class EnPumpModes(IntEnum):
        PUMP_MODE_NONE = 0
        PUMP_MODE_SYMBOLS = 2
    def __init__(self, data_path):
        self.data_path = Path(data_path)
        (self.data_path / "logs").mkdir(parents=True, exist_ok=True)
        self._sinks = []
    def Subscribe(self, s): self._sinks.append(s); return True
    def Unsubscribe(self, s): return True
    def TickSubscribe(self, s): return True
    def TickUnsubscribe(self, s): return True
    def SelectedAddAll(self): return True
    def SelectedAddBatch(self, syms): return True
    def BookSubscribe(self, sym, s): return True
    def BookUnsubscribe(self, sym, s): return True
    def Connect(self, addr, login, pwd, pump, timeout): return True
    def Disconnect(self): return True
    def NetworkBytesRead(self): return 123
    def NetworkBytesSent(self): return 45
    def TimeServer(self): return 1796681352
    def GroupRequestArray(self, mask):
        if mask == "__CRASH_NOW__":
            import os
            os._exit(137)
        if mask == "__SLEEP_TIMEOUT__":
            import time
            time.sleep(2.5)
        g = type("G", (), {"Group": f"grp_{self.data_path.parent.name}", "Currency": "USD", "CurrencyDigits": 2, "MarginCall": 50.0, "MarginStopOut": 20.0, "MarginMode": 0, "DemoLeverage": 100, "PermissionsFlags": 0, "TradeFlags": 0})()
        return [g]

def LastError():
    return (0, EnMTAPIRetcode.MT_RET_OK, "")
'''


async def _wait_connected(rt, server_id: str, timeout_s: float = 10.0) -> None:
    deadline = asyncio.get_running_loop().time() + timeout_s
    while asyncio.get_running_loop().time() < deadline:
        st = {s.server_id: s.state for s in rt.supervisor.list_server_statuses()}
        if st.get(server_id) == "connected":
            return
        await asyncio.sleep(0.1)
    raise AssertionError(f"Worker {server_id} did not become connected within {timeout_s}s")


async def test_multi_worker_crash_restart_isolation_and_ipc_security(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    mock_dir = tmp_path / "mock_sdk"
    mock_dir.mkdir(parents=True, exist_ok=True)
    (mock_dir / "MT5Manager.py").write_text(_MOCK_MT5MANAGER_PY, encoding="utf-8")
    old_pp = os.environ.get("PYTHONPATH", "")
    monkeypatch.setenv("PYTHONPATH", f"{mock_dir}{os.pathsep}{old_pp}" if old_pp else str(mock_dir))

    gw_home = tmp_path / "gw"
    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key().public_bytes_raw()
    rt = build_gateway_runtime(gw_home, license_public_key_bytes=pub)

    payload = LicensePayload(
        license_id="lic_wk_test",
        customer_name="Worker QA",
        issued_at_utc=datetime.now(UTC) - timedelta(days=1),
        perpetual=True,
        max_mt5_servers=5,
        binding={"machine_guids": []},
    )
    rt._license_hooks = None  # default verifier already bound or empty machine_guids passes cleanly
    sig = base64.b64encode(priv.sign(canonical_license_bytes(payload))).decode("ascii")
    rt.license_verifier.activate(
        json.dumps({"payload": payload.model_dump(mode="json"), "signature_alg": "Ed25519", "signature_b64": sig})
    )
    rt.admin_auth.bootstrap_admin("admin", "StrongAdminPass!2026")
    await rt.admin_service.upsert_server(
        "admin",
        ServerDefinition(
            server_id="srv_a", display_name="Server A", address="127.0.0.1:443",
            manager_login=1001, password_secret_id="p_a", enabled=True, reconnect_min_delay_s=0.5,
        ),
        password="SecretA!123",
    )
    await rt.admin_service.upsert_server(
        "admin",
        ServerDefinition(
            server_id="srv_b", display_name="Server B", address="127.0.0.1:444",
            manager_login=1002, password_secret_id="p_b", enabled=True, reconnect_min_delay_s=0.5,
        ),
        password="SecretB!123",
    )

    await rt.supervisor.start()
    try:
        await asyncio.gather(_wait_connected(rt, "srv_a"), _wait_connected(rt, "srv_b"))

        # Verify distinct isolated data_path folders created
        assert (gw_home / "data" / "servers" / "srv_a" / "mt5_api" / "logs").is_dir()
        assert (gw_home / "data" / "servers" / "srv_b" / "mt5_api" / "logs").is_dir()

        ga = await rt.supervisor.call("srv_a", "list_groups", {"mask": "*"})
        gb = await rt.supervisor.call("srv_b", "list_groups", {"mask": "*"})
        assert ga[0]["group"] == "grp_srv_a"
        assert gb[0]["group"] == "grp_srv_b"

        # Consumed ipc_token cannot be replayed by a rogue local socket (use async reader/writer so event loop yields)
        assert rt.supervisor._workers["srv_a"].ipc_token == ""
        rogue_r, rogue_w = await asyncio.open_connection("127.0.0.1", rt.supervisor._ipc_port)
        try:
            rogue_w.write(
                json.dumps({"kind": "hello", "server_id": "srv_a", "ipc_auth_token": "", "pid": 99999}).encode("utf-8")
                + b"\n"
            )
            await rogue_w.drain()
            data = await asyncio.wait_for(rogue_r.read(1024), timeout=3.0)
            assert data == b""  # Supervisor closed rogue connection immediately
        finally:
            rogue_w.close()

        # Request timeout triggers ServerUnavailableError / TimeoutError cleanly
        with pytest.raises((TimeoutError, asyncio.TimeoutError)):
            await rt.supervisor.call("srv_b", "list_groups", {"mask": "__SLEEP_TIMEOUT__"}, timeout_s=0.3)

        # Crash srv_a intentionally while srv_b stays completely operational
        with pytest.raises(ServerUnavailableError):
            await rt.supervisor.call("srv_a", "list_groups", {"mask": "__CRASH_NOW__"})
        gb_after = await rt.supervisor.call("srv_b", "list_groups", {"mask": "*"})
        assert gb_after[0]["group"] == "grp_srv_b"

        # Measure actual subprocess IPC latency over 50 sequential RPC round-trips on srv_b
        import statistics
        import time

        ipc_times_ms: list[float] = []
        for _ in range(50):
            t0 = time.perf_counter()
            await rt.supervisor.call("srv_b", "ping")
            ipc_times_ms.append((time.perf_counter() - t0) * 1000.0)
        ipc_times_ms.sort()
        print(
            f"IPC_METRICS={json.dumps({'ipc_ping_p50_ms': round(statistics.median(ipc_times_ms), 3), 'ipc_ping_p95_ms': round(ipc_times_ms[47], 3)})}"
        )

        # Wait for supervisor bounded backoff restart of srv_a
        await _wait_connected(rt, "srv_a", timeout_s=10.0)
        ga_recovered = await rt.supervisor.call("srv_a", "list_groups", {"mask": "*"})
        assert ga_recovered[0]["group"] == "grp_srv_a"
    finally:
        await rt.supervisor.stop()


def test_storage_bak2_fallback_and_wal_segment_pruning(tmp_path: Path) -> None:
    store = AtomicJsonStore()
    cfg_path = tmp_path / "config" / "application.json"
    store.write_model(cfg_path, ApplicationConfig(api_port=8101))
    store.write_model(cfg_path, ApplicationConfig(api_port=8102))
    store.write_model(cfg_path, ApplicationConfig(api_port=8103))

    # Corrupt BOTH primary and .bak1 -> must fall back to .bak2 (port 8101)
    cfg_path.write_text("{bad-primary", encoding="utf-8")
    cfg_path.with_name("application.json.bak1").write_text("{bad-bak1", encoding="utf-8")
    loaded, recovered = store.read_model(cfg_path, ApplicationConfig)
    assert recovered is True and loaded.api_port == 8101

    # Verify WAL max_segments pruning keeps _total_events accurate without drift
    wal = EventRecoveryWal(tmp_path / "wal", "srv_seg", max_events=100, max_segment_bytes=120, max_segments=2)
    for seq in range(1, 12):
        wal.append(
            GatewayEvent(
                event_id=f"e_{seq}",
                server_id="srv_seg",
                seq=seq,
                ts_utc=datetime.now(UTC),
                channel="server",
                event_type="server.connected",
                scope=EventScope(),
                data={"n": seq},
            )
        )
    segs = list((tmp_path / "wal" / "srv_seg").glob("seg_*.jsonl"))
    assert len(segs) <= 2
    assert wal._total_events <= 11 and wal._total_events > 0
