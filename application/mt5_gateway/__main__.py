"""CLI entrypoint for MT5 Manager Gateway (serve, mcp-stdio, bootstrap-admin, doctor)."""

from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import os
import ssl
import sys
from pathlib import Path
from typing import Any

import uvicorn

from mt5_gateway.app_runtime import (
    GatewayRuntime,
    build_gateway_runtime,
    create_admin_app,
    create_fastapi_app,
    ensure_local_admin_tls_cert,
)
from mt5_gateway.core.config_schemas import (
    ClientPermissionPolicy,
    InterfaceAccess,
    ServerDefinition,
    ServersConfig,
    ServerScopePolicy,
)
from mt5_gateway.core.errors import GatewayError


async def _serve_dual(runtime: GatewayRuntime) -> None:
    api_app = create_fastapi_app(runtime, include_admin=False, manage_supervisor_lifespan=True)
    admin_app = create_admin_app(runtime)

    api_ssl: dict[str, Any] = {}
    if runtime.app_config.tls_enabled:
        api_ssl["ssl_certfile"] = str(runtime.paths.home / runtime.app_config.tls_cert_path)
        api_ssl["ssl_keyfile"] = str(runtime.paths.home / runtime.app_config.tls_key_path)
        api_ssl["ssl_version"] = ssl.PROTOCOL_TLS_SERVER
        api_ssl["ssl_ciphers"] = "ECDHE+AESGCM:ECDHE+CHACHA20:DHE+AESGCM:DHE+CHACHA20:!aNULL:!MD5:!DSS"

    admin_ssl: dict[str, Any] = {}
    if runtime.app_config.admin_tls_enabled:
        cert_p, key_p = ensure_local_admin_tls_cert(runtime.paths, runtime.app_config)
        admin_ssl["ssl_certfile"] = str(cert_p)
        admin_ssl["ssl_keyfile"] = str(key_p)
        admin_ssl["ssl_version"] = ssl.PROTOCOL_TLS_SERVER
        admin_ssl["ssl_ciphers"] = "ECDHE+AESGCM:ECDHE+CHACHA20:DHE+AESGCM:DHE+CHACHA20:!aNULL:!MD5:!DSS"

    api_srv = uvicorn.Server(
        uvicorn.Config(
            api_app,
            host=runtime.app_config.api_host,
            port=runtime.app_config.api_port,
            log_level="info",
            **api_ssl,
        )
    )
    admin_srv = uvicorn.Server(
        uvicorn.Config(
            admin_app,
            host=runtime.app_config.admin_host,
            port=runtime.app_config.admin_port,
            log_level="info",
            **admin_ssl,
        )
    )
    await asyncio.gather(api_srv.serve(), admin_srv.serve())


def _cmd_verify_license(runtime: GatewayRuntime, file_path: str | None) -> int:
    try:
        if file_path:
            p = Path(file_path)
            if not p.exists():
                print(f"[ERROR] License file not found: {p}")
                return 2
            payload = runtime.license_verifier.activate(p.read_text(encoding="utf-8"))
            print(
                f"[OK] Activated perpetual license '{payload.license_id}' "
                f"(edition={payload.edition}, max_mt5_servers={payload.max_mt5_servers})."
            )
            return 0
        st = runtime.license_verifier.get_status()
        print(json.dumps(st, indent=2, default=str))
        if not st["valid"]:
            print(
                f"[WARN] License invalid/not activated ({st.get('reason')}). "
                "Gateway is in read-only degraded mode (0 new MT5 connections allowed)."
            )
            return 3
        return 0
    except GatewayError as exc:
        print(f"[ERROR] License check failed ({exc.error_code}): {exc.message}")
        return 3
    except Exception as exc:
        print(f"[ERROR] Malformed license file or validation failure: {exc}")
        return 3


def _cmd_verify_connectivity(runtime: GatewayRuntime, server_id: str) -> int:
    diag = runtime.admin_service.get_diagnostics()
    if not diag["mt5manager_loaded"]:
        print(
            "[ERROR] Customer-provided MT5Manager SDK is not loaded. "
            "Place the MetaQuotes MT5Manager package in vendor\\mt5_sdk\\ and run install_mt5_sdk.bat."
        )
        return 2
    cfg, _ = runtime.json_store.read_model(
        runtime.paths.config_dir / "servers.json", ServersConfig, default_factory=ServersConfig
    )
    target = next((s for s in cfg.servers if s.server_id == server_id), None)
    if target is None:
        print(f"[ERROR] Server '{server_id}' is not configured in config/servers.json.")
        return 4
    pwd = runtime.secret_store.get_secret(target.password_secret_id)
    if not pwd:
        print(f"[ERROR] Missing DPAPI password secret '{target.password_secret_id}' for server '{server_id}'.")
        return 5

    import MT5Manager

    data_path = str(runtime.paths.server_mt5_data_path(server_id))
    mgr = MT5Manager.ManagerAPI(data_path)
    ok = mgr.Connect(target.address, target.manager_login, pwd, 0, target.connect_timeout_ms)
    if ok is False:
        _, ret, desc = MT5Manager.LastError()
        print(f"[ERROR] MT5 Connect failed for '{server_id}' ({target.address}): retcode={int(ret)} ({desc})")
        return 6
    server_time = int(mgr.TimeServer())
    mgr.Disconnect()
    print(f"[OK] Connected & verified read-only ManagerAPI session to '{server_id}' (server_time={server_time}).")
    return 0


def _cmd_setup_wizard(runtime: GatewayRuntime, args: argparse.Namespace) -> int:
    print("=== MT5 Manager Gateway V1.0 — First-Run Setup Wizard ===")
    diag = runtime.admin_service.get_diagnostics()
    print(f"[1/6] Diagnostics: Host MachineGuid = {diag['machine_guid']}")
    if not diag["mt5manager_loaded"]:
        print(
            "[STEP FAILED] MT5Manager SDK is missing.\n"
            "  Action: Place mt5manager-5.0.5735-cp314-cp314-win_amd64.whl or MT5Manager/ in vendor\\mt5_sdk\\,\n"
            "          run install_mt5_sdk.bat, then re-run setup."
        )
        return 2
    print("[2/6] MT5Manager SDK loaded OK.")

    # Step 3: Admin bootstrap
    if not runtime.admin_auth.has_any_admin():
        admin_user = args.admin_user or (input("Admin username [admin]: ").strip() or "admin")
        admin_pwd = os.environ.get("MT5GW_SETUP_ADMIN_PASS") or getpass.getpass("Admin password (>= 12 chars): ")
        if len(admin_pwd) < 12:
            print("[STEP FAILED] Admin password must be at least 12 characters.")
            return 10
        totp = runtime.admin_auth.bootstrap_admin(admin_user, admin_pwd, enable_totp=not args.no_totp)
        print(f"[3/6] Bootstrapped admin '{admin_user}'.")
        if totp:
            print(f"      Save TOTP secret in authenticator app: {totp['secret']}")
    else:
        print("[3/6] Local administrator already configured.")

    # Step 4: License activation
    lic_file = args.license_file
    if lic_file is None and not args.non_interactive and not runtime.license_verifier.get_status()["valid"]:
        lic_file = input("Path to signed license.lic (leave blank to skip/degraded): ").strip() or None
    if lic_file:
        rc = _cmd_verify_license(runtime, lic_file)
        if rc != 0:
            print("[STEP FAILED] License activation failed; new MT5 connections remain disabled.")
            return rc
    else:
        st = runtime.license_verifier.get_status()
        if st["valid"]:
            print(f"[4/6] Active perpetual license '{st.get('license_id')}' verified.")
        else:
            print("[4/6] License not activated -> Gateway remains in read-only degraded mode (0 new connections).")

    # Step 5: Optional MT5 server + API client creation when passed non-interactively or interactively
    srv_id = args.server_id
    if srv_id is None and not args.non_interactive:
        srv_id = input("Configure MT5 server_id (e.g. prod_srv, blank to skip): ").strip() or None
    if srv_id:
        addr = args.server_address or input("MT5 Server host:port: ").strip()
        login_s = str(args.server_login or input("MT5 Manager login: ").strip())
        srv_pwd = os.environ.get("MT5GW_SETUP_SERVER_PASS") or getpass.getpass("MT5 Manager password: ")
        if not addr or not login_s.isdigit() or not srv_pwd:
            print("[STEP FAILED] Valid server_address, numeric server_login, and password are required.")
            return 11
        try:
            sdef = ServerDefinition(
                server_id=srv_id,
                display_name=args.server_name or srv_id,
                address=addr,
                manager_login=int(login_s),
                password_secret_id=f"mt5_srv_{srv_id}_pwd",
                enabled=bool(runtime.license_verifier.get_status()["valid"]),
            )
            asyncio.run(runtime.admin_service.upsert_server("setup_wizard", sdef, srv_pwd))
            print(f"[5/6] Configured MT5 server '{srv_id}' (password stored in DPAPI vault).")
        except GatewayError as exc:
            print(f"[STEP FAILED] Failed configuring server '{srv_id}': {exc.message}")
            return 12
    else:
        print("[5/6] MT5 server setup skipped (configure later in Admin Panel or setup CLI).")

    # Step 6: Optional API client & scope
    cid = args.client_id
    if cid is None and not args.non_interactive:
        cid = input("Create API client_id (e.g. crm_01, blank to skip): ").strip() or None
    if cid:
        try:
            created = runtime.admin_service.create_client("setup_wizard", client_id=cid, name=args.client_name or cid)
            scope_srv = srv_id or "demo_server_1"
            runtime.admin_service.set_client_permissions(
                "setup_wizard",
                ClientPermissionPolicy(
                    client_id=cid,
                    interfaces=InterfaceAccess(rest=True, websocket=True, mcp=True),
                    capabilities=[
                        "servers:read", "users:read", "accounts:read", "groups:read",
                        "positions:read", "orders:read", "deals:read", "symbols:read",
                        "prices:read", "reports:read", "events:read",
                    ],
                    server_scopes={scope_srv: ServerScopePolicy(allowed_groups=["*"])},
                ),
            )
            print(f"[6/6] Created API client '{cid}'. Save token once: {created['api_key_once']}")
        except GatewayError as exc:
            print(f"[STEP FAILED] Failed creating client '{cid}': {exc.message}")
            return 13
    else:
        print("[6/6] API client creation skipped.")

    print("Setup complete. Start the gateway with: start_gateway.bat (or mt5-gateway serve)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mt5-gateway", description="MT5 Manager Gateway V1.0 (Read-Only)")
    parser.add_argument(
        "--home", default=None, help="Portable gateway home directory (defaults to MT5_GATEWAY_HOME or cwd)"
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("serve", help="Run REST/WebSocket API and https://127.0.0.1:8443 Local Admin Panel")
    sub.add_parser("mcp-stdio", help="Run read-only MCP server over stdio transport")
    sub.add_parser("doctor", help="Run local diagnostics (Python, MT5Manager SDK, DPAPI, License)")
    boot = sub.add_parser("bootstrap-admin", help="Create initial local administrator account")
    boot.add_argument("--username", required=True)
    boot.add_argument("--enable-totp", action="store_true", help="Provision RFC 6238 TOTP MFA secret")

    vlic = sub.add_parser("verify-license", help="Inspect or activate an offline signed license.lic")
    vlic.add_argument("--file", default=None, help="Optional license.lic path to validate and activate")

    vconn = sub.add_parser("verify-connectivity", help="Verify read-only ManagerAPI connection to a configured server")
    vconn.add_argument("--server-id", required=True)

    wiz = sub.add_parser("setup", help="Guided first-run deployment wizard")
    wiz.add_argument("--non-interactive", action="store_true")
    wiz.add_argument("--admin-user", default=None)
    wiz.add_argument("--no-totp", action="store_true")
    wiz.add_argument("--license-file", default=None)
    wiz.add_argument("--server-id", default=None)
    wiz.add_argument("--server-name", default=None)
    wiz.add_argument("--server-address", default=None)
    wiz.add_argument("--server-login", type=int, default=None)
    wiz.add_argument("--client-id", default=None)
    wiz.add_argument("--client-name", default=None)

    args = parser.parse_args(argv)
    runtime = build_gateway_runtime(args.home)

    if args.cmd == "doctor":
        diag = runtime.admin_service.get_diagnostics()
        print(json.dumps(diag, indent=2, default=str))
        return 0 if diag["mt5manager_loaded"] else 2

    if args.cmd == "verify-license":
        return _cmd_verify_license(runtime, args.file)

    if args.cmd == "verify-connectivity":
        return _cmd_verify_connectivity(runtime, args.server_id)

    if args.cmd == "setup":
        return _cmd_setup_wizard(runtime, args)

    if args.cmd == "bootstrap-admin":
        pwd = getpass.getpass("Enter new admin password (>= 12 chars): ")
        totp = runtime.admin_auth.bootstrap_admin(args.username, pwd, enable_totp=args.enable_totp)
        print(f"Bootstrapped local admin '{args.username}'.")
        if totp:
            print(f"TOTP Secret (save in authenticator app once): {totp['secret']}")
            print(f"otpauth URI: {totp['otpauth_uri']}")
        return 0

    if args.cmd == "mcp-stdio":
        from mt5_gateway.interfaces.mcp_server import build_mcp_server, default_env_api_key_provider

        mcp = build_mcp_server(runtime.authenticator, runtime.central_service, default_env_api_key_provider)
        mcp.run(transport="stdio")
        return 0

    if args.cmd == "serve":
        asyncio.run(_serve_dual(runtime))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
