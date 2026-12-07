"""Optional live read-only worker smoke test against owner's test MT5 server (.env)."""

from __future__ import annotations

import base64
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from dotenv import dotenv_values

from mt5_gateway.app_runtime import build_gateway_runtime
from mt5_gateway.core.config_schemas import ServerDefinition
from mt5_gateway.security.licensing import LicensePayload, canonical_license_bytes

_ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
_ENV = dotenv_values(_ENV_PATH) if _ENV_PATH.exists() else {}
_HAS_TEST_SERVER = bool(_ENV.get("MT5_TEST_SERVER", "").strip() and _ENV.get("MT5_TEST_PASSWORD", "").strip())


@pytest.mark.skipif(not _HAS_TEST_SERVER, reason="Local .env test MT5 server not configured")
async def test_live_worker_subprocess_read_only_smoke(tmp_path: Path) -> None:
    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key().public_bytes_raw()
    rt = build_gateway_runtime(tmp_path, license_public_key_bytes=pub)

    payload = LicensePayload(
        license_id="lic_live_smoke",
        customer_name="Live Smoke",
        issued_at_utc=datetime.now(UTC) - timedelta(days=1),
        expires_at_utc=datetime.now(UTC) + timedelta(days=1),
        max_mt5_servers=2,
    )
    sig = base64.b64encode(priv.sign(canonical_license_bytes(payload))).decode("ascii")
    rt.license_verifier.activate(
        json.dumps({"payload": payload.model_dump(mode="json"), "signature_alg": "Ed25519", "signature_b64": sig})
    )

    rt.admin_auth.bootstrap_admin("admin", "AdminSecretPass!2026")
    await rt.admin_service.upsert_server(
        "admin",
        ServerDefinition(
            server_id="test_srv",
            display_name="Owner Test Server",
            address=_ENV["MT5_TEST_SERVER"].strip(),
            manager_login=int(_ENV["MT5_TEST_LOGIN"].strip()),
            password_secret_id="pwd_test_srv",
            enabled=True,
            pump_mode=0,
        ),
        password=_ENV["MT5_TEST_PASSWORD"].strip(),
    )

    await rt.supervisor.start()
    try:
        # Wait up to 15s for worker IPC handshake & MT5 connect
        import asyncio

        for _ in range(30):
            statuses = rt.supervisor.list_server_statuses()
            if statuses and statuses[0].state == "connected":
                break
            await asyncio.sleep(0.5)

        groups = await rt.supervisor.call("test_srv", "list_groups", {"mask": "*"})
        symbols = await rt.supervisor.call("test_srv", "list_symbols", {"mask": "*"})
        assert len(groups) > 0
        assert len(symbols) > 0
    finally:
        await rt.supervisor.stop()
