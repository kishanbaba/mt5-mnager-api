"""CLI entrypoint for MT5 Manager Gateway (serve, mcp-stdio, bootstrap-admin, doctor)."""

from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import sys

import uvicorn

from mt5_gateway.app_runtime import (
    GatewayRuntime,
    build_gateway_runtime,
    create_admin_app,
    create_fastapi_app,
    ensure_local_admin_tls_cert,
)


async def _serve_dual(runtime: GatewayRuntime) -> None:
    api_app = create_fastapi_app(runtime, include_admin=False, manage_supervisor_lifespan=True)
    admin_app = create_admin_app(runtime)

    api_ssl: dict[str, str] = {}
    if runtime.app_config.tls_enabled:
        api_ssl["ssl_certfile"] = str(runtime.paths.home / runtime.app_config.tls_cert_path)
        api_ssl["ssl_keyfile"] = str(runtime.paths.home / runtime.app_config.tls_key_path)

    admin_ssl: dict[str, str] = {}
    if runtime.app_config.admin_tls_enabled:
        cert_p, key_p = ensure_local_admin_tls_cert(runtime.paths, runtime.app_config)
        admin_ssl["ssl_certfile"] = str(cert_p)
        admin_ssl["ssl_keyfile"] = str(key_p)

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

    args = parser.parse_args(argv)
    runtime = build_gateway_runtime(args.home)

    if args.cmd == "doctor":
        diag = runtime.admin_service.get_diagnostics()
        print(json.dumps(diag, indent=2, default=str))
        return 0 if diag["mt5manager_loaded"] else 2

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
