"""Comprehensive integration tests for the Admin Panel System Inspector (Master Task 5)."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from mt5_gateway.app_runtime import build_gateway_runtime, create_admin_app
from mt5_gateway.core.config_schemas import (
    ClientPermissionPolicy,
    InterfaceAccess,
    ServerDefinition,
    ServerScopePolicy,
)


def _setup_inspector_env(tmp_path: Path):
    """Bootstrap an isolated temporary gateway home with admin user, client, and server config."""
    runtime = build_gateway_runtime(home=tmp_path, dpapi_local_machine=False)
    runtime.app_config.admin_tls_enabled = False
    runtime.app_config.tls_enabled = False
    runtime.json_store.write_model(runtime.paths.config_dir / "application.json", runtime.app_config)

    # Rebuild runtime so app_config flags take effect cleanly
    runtime = build_gateway_runtime(home=tmp_path, dpapi_local_machine=False)
    runtime.admin_auth.bootstrap_admin("insp_admin", "InspectorPass#2026!")

    created = runtime.admin_service.create_client(
        "insp_admin",
        client_id="insp_client",
        name="Inspector Test Client",
        ip_allowlist=["127.0.0.1/32", "testclient"],
    )
    runtime.admin_service.set_client_permissions(
        "insp_admin",
        ClientPermissionPolicy(
            client_id="insp_client",
            interfaces=InterfaceAccess(rest=True, websocket=True, mcp=True),
            capabilities=["servers:read", "accounts:read", "events:read", "prices:read"],
            servers={
                "srv_probe": ServerScopePolicy(allowed=True, allowed_groups=["*"], denied_groups=[], allowed_symbols=["*"])
            },
        ),
    )

    # Add one disabled server definition so MT5 diagnostics can inspect real config without live MT5
    runtime.secret_store.set_secret("srv_probe_pwd", "SuperSecretMT5Password123!")
    srv_def = ServerDefinition(
        server_id="srv_probe",
        display_name="Probe MT5 Server",
        address="127.0.0.1:19999",
        manager_login=9001,
        password_secret_id="srv_probe_pwd",
        enabled=False,
    )
    from mt5_gateway.core.config_schemas import ServersConfig

    runtime.json_store.write_model(
        runtime.paths.config_dir / "servers.json",
        ServersConfig(servers=[srv_def]),
    )
    app = create_admin_app(runtime)
    return runtime, app, created["api_key_once"]


def test_inspector_requires_admin_session_and_csrf(tmp_path: Path) -> None:
    """Unauthenticated GET, missing CSRF on POST, and remote IP must all fail closed."""
    _, app, _ = _setup_inspector_env(tmp_path)
    # Non-loopback client host -> 403
    with TestClient(app) as tc_remote:
        assert tc_remote.get("/admin/api/inspector/overview").status_code == 403

    with TestClient(app, client=("127.0.0.1", 50000)) as tc:
        # Unauthenticated GET -> 401
        r_unauth = tc.get("/admin/api/inspector/overview")
        assert r_unauth.status_code == 401

        # HTML shell serves on both /admin and /admin/inspector with strict CSP
        r_html = tc.get("/admin/inspector")
        assert r_html.status_code == 200
        assert "System Inspector" in r_html.text
        assert "frame-ancestors 'none'" in r_html.headers.get("content-security-policy", "")

        # Login to get session cookie & CSRF
        r_login = tc.post("/admin/api/login", json={"username": "insp_admin", "password": "InspectorPass#2026!"})
        assert r_login.status_code == 200
        csrf = r_login.json()["csrf_token"]

        # POST without CSRF token -> rejected
        r_no_csrf = tc.post("/admin/api/inspector/security")
        assert r_no_csrf.status_code in (401, 403)

        # POST with CSRF token -> succeeds
        r_sec = tc.post("/admin/api/inspector/security", headers={"X-CSRF-Token": csrf})
        assert r_sec.status_code == 200
        assert r_sec.json()["status"] in ("PASS", "WARN")


def test_inspector_all_12_sections_and_persistence(tmp_path: Path) -> None:
    """Exercise all 12 System Inspector sections end-to-end and verify secret scrubbing + persistence."""
    runtime, app, client_key = _setup_inspector_env(tmp_path)

    with TestClient(app, client=("127.0.0.1", 50000)) as tc:
        r_login = tc.post("/admin/api/login", json={"username": "insp_admin", "password": "InspectorPass#2026!"})
        assert r_login.status_code == 200
        headers = {"X-CSRF-Token": r_login.json()["csrf_token"]}

        # 1. Overview (honestly reports degraded when unlicensed)
        ov = tc.get("/admin/api/inspector/overview").json()
        assert ov["gateway_mode"] == "read_only"
        assert ov["overall_status"] == "DEGRADED"
        assert ov["license"]["degraded_mode"] is True

        # 2. Build Inventory
        inv = tc.get("/admin/api/inspector/inventory").json()
        assert inv["interfaces"]["rest_v1"]["strict_get_only"] is True
        assert inv["interfaces"]["rest_v1"]["route_count"] >= 15
        assert inv["interfaces"]["mcp_stdio"]["strict_read_only"] is True

        # 3. MT5 Server Diagnostics (reports honest FAIL/BLOCKED without leaking secret)
        mt5_list = tc.get("/admin/api/inspector/mt5").json()
        assert len(mt5_list["servers"]) == 1
        assert mt5_list["servers"][0]["has_credential"] is True
        mt5_diag = tc.post("/admin/api/inspector/mt5/srv_probe/diagnose", headers=headers).json()
        assert mt5_diag["status"] in ("FAIL", "BLOCKED")
        assert "SuperSecretMT5Password123!" not in json.dumps(mt5_diag)

        # 4. REST API Explorer
        catalog = tc.get("/admin/api/inspector/rest/catalog").json()
        assert catalog["strict_get_only"] is True
        probe_health = tc.post(
            "/admin/api/inspector/rest/probe",
            headers=headers,
            json={"method": "GET", "path": "/api/v1/health"},
        ).json()
        assert probe_health["status_code"] == 200
        assert probe_health["body"]["data"]["mode"] == "read_only"

        probe_unauth = tc.post(
            "/admin/api/inspector/rest/probe",
            headers=headers,
            json={"method": "GET", "path": "/api/v1/servers"},
        ).json()
        assert probe_unauth["status_code"] == 401

        probe_auth = tc.post(
            "/admin/api/inspector/rest/probe",
            headers=headers,
            json={"method": "GET", "path": "/api/v1/client/me", "client_api_key": client_key},
        ).json()
        assert probe_auth["status_code"] == 200
        assert client_key not in json.dumps(probe_auth)

        # Non-GET must be blocked strictly
        probe_post = tc.post(
            "/admin/api/inspector/rest/probe",
            headers=headers,
            json={"method": "POST", "path": "/api/v1/health"},
        )
        assert probe_post.status_code == 422

        # 5. WebSocket Tester (security + live channel subscribe)
        ws_info = tc.get("/admin/api/inspector/ws").json()
        assert "server" in ws_info["verified_channels"]
        ws_test = tc.post(
            "/admin/api/inspector/ws/test",
            headers=headers,
            json={"channel": "server", "client_api_key": client_key},
        ).json()
        assert ws_test["status"] == "PASS"
        assert client_key not in json.dumps(ws_test)

        # 6. MCP Inspector
        mcp_info = tc.get("/admin/api/inspector/mcp").json()
        assert mcp_info["strict_read_only"] is True
        assert mcp_info["tool_count"] >= 15
        mcp_test = tc.post(
            "/admin/api/inspector/mcp/test",
            headers=headers,
            json={"tool_name": "mt5_health_check", "arguments": {}, "client_api_key": client_key},
        ).json()
        assert mcp_test["status"] == "PASS"
        assert client_key not in json.dumps(mcp_test)

        # 7. License Inspector
        lic_info = tc.get("/admin/api/inspector/license").json()
        assert lic_info["policy"]["perpetual_non_expiring"] is True
        assert len(lic_info["embedded_public_key_fingerprint"]) == 16
        lic_probe = tc.post("/admin/api/inspector/license/probe", headers=headers).json()
        assert lic_probe["status"] == "PASS"

        # 8. Security Check Center
        sec = tc.post("/admin/api/inspector/security", headers=headers).json()
        check_names = {c["name"]: c["status"] for c in sec["checks"]}
        assert check_names["V1.0 Read-Only Surface Invariant"] == "PASS"
        assert check_names["REST Fail-Closed Authentication"] == "PASS"
        assert check_names["Log & Payload Secret Scrubbing"] == "PASS"

        # 9. Storage & Recovery
        st_info = tc.get("/admin/api/inspector/storage").json()
        assert Path(st_info["home_dir"]) == tmp_path
        st_test = tc.post("/admin/api/inspector/storage/test", headers=headers).json()
        assert st_test["status"] == "PASS"

        # 10. Test Center + Complete Safe Diagnostic
        cat = tc.get("/admin/api/inspector/tests/catalog").json()
        assert len(cat["categories"]) == 8
        full_run = tc.post("/admin/api/inspector/tests/run-all", headers=headers).json()
        assert full_run["category"] == "complete_safe_diagnostic"
        assert len(full_run["suites"]) == 8
        assert "SuperSecretMT5Password123!" not in json.dumps(full_run)
        assert client_key not in json.dumps(full_run)

        # 11. Test History
        hist = tc.get("/admin/api/inspector/tests/history?limit=20").json()
        assert len(hist["entries"]) >= 5
        assert hist["entries"][0]["category"] == "complete_safe_diagnostic"

        # 12. Release Readiness
        ready = tc.get("/admin/api/inspector/readiness").json()
        assert ready["verdict"] in ("PILOT_READY_PENDING_ENV_OR_LICENSE", "ACTION_REQUIRED", "PILOT_READY_WITH_WARNINGS")

    # Verify history persists across fresh runtime construction
    runtime2 = build_gateway_runtime(home=tmp_path, dpapi_local_machine=False)
    persisted = runtime2.inspector_service.list_test_history(limit=20)
    assert len(persisted) >= 5
    assert persisted[0]["category"] == "complete_safe_diagnostic"
