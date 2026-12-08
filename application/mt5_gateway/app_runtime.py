"""Gateway composition root wiring storage, security, supervisor, services, and ASGI apps."""

from __future__ import annotations

import base64
import ipaddress
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from mt5_gateway import __version__
from mt5_gateway.core.config_schemas import ApplicationConfig
from mt5_gateway.core.errors import GatewayError
from mt5_gateway.core.models import ApiErrorEnvelope, ErrorDetail
from mt5_gateway.core.paths import GatewayPaths, harden_path_permissions
from mt5_gateway.engine.event_pipeline import EventPipeline
from mt5_gateway.engine.supervisor import WorkerSupervisor
from mt5_gateway.interfaces.admin_web import create_admin_router
from mt5_gateway.interfaces.rest_v1 import create_rest_v1_router
from mt5_gateway.interfaces.websocket_v1 import create_websocket_router
from mt5_gateway.security.admin_auth import AdminAuthManager
from mt5_gateway.security.auth import Authenticator
from mt5_gateway.security.authorization import AuthorizationService
from mt5_gateway.security.licensing import LicensePolicyHooks, OfflineLicenseVerifier
from mt5_gateway.services.admin_service import AdminService
from mt5_gateway.services.central import CentralGatewayService
from mt5_gateway.services.inspector_service import SystemInspectorService
from mt5_gateway.storage.atomic_json import AtomicJsonStore, atomic_write_bytes
from mt5_gateway.storage.audit_log import JsonlLogger
from mt5_gateway.storage.backup import BackupManager
from mt5_gateway.storage.dpapi_secrets import DpapiSecretStore
from mt5_gateway.storage.migrations import ConfigMigrationRunner

# Production Ed25519 public verification key ONLY (private signing key is stored offline outside repo/package)
_PRODUCTION_ED25519_PUBKEY_B64 = "f3AmmudIbwcw2tgEPAljyCy6WAGX1oZCSFFGOaNyjYY="
_PRODUCTION_ED25519_PUBKEY = base64.b64decode(_PRODUCTION_ED25519_PUBKEY_B64)


@dataclass
class GatewayRuntime:
    paths: GatewayPaths
    app_config: ApplicationConfig
    json_store: AtomicJsonStore
    secret_store: DpapiSecretStore
    security_logger: JsonlLogger
    app_logger: JsonlLogger
    connection_logger: JsonlLogger
    authenticator: Authenticator
    authorization: AuthorizationService
    admin_auth: AdminAuthManager
    license_verifier: OfflineLicenseVerifier
    backup_manager: BackupManager
    event_pipeline: EventPipeline
    supervisor: WorkerSupervisor
    central_service: CentralGatewayService
    admin_service: AdminService
    inspector_service: SystemInspectorService


def ensure_local_admin_tls_cert(paths: GatewayPaths, cfg: ApplicationConfig) -> tuple[Path, Path]:
    """Ensure self-signed localhost TLS cert/key exist for https://127.0.0.1:8443 admin panel."""
    cert_path = paths.home / cfg.admin_tls_cert_path
    key_path = paths.home / cfg.admin_tls_key_path
    if cert_path.exists() and key_path.exists():
        return cert_path, key_path

    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "MT5ManagerGateway Local Admin")])
    now = datetime.now(UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(private_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=3650))
        .add_extension(
            x509.SubjectAlternativeName(
                [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
            ),
            critical=False,
        )
        .sign(private_key, hashes.SHA256())
    )
    atomic_write_bytes(
        key_path,
        private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ),
    )
    harden_path_permissions(key_path)
    atomic_write_bytes(cert_path, cert.public_bytes(serialization.Encoding.PEM))
    return cert_path, key_path


def build_gateway_runtime(
    home: Path | str | None = None,
    *,
    license_public_key_bytes: bytes | None = None,
    license_policy_hooks: LicensePolicyHooks | None = None,
    dpapi_local_machine: bool = False,
) -> GatewayRuntime:
    """Assemble all gateway subsystems cleanly behind local file storage."""
    paths = GatewayPaths.from_home(home)
    paths.ensure_directories()

    json_store = AtomicJsonStore()
    backup_manager = BackupManager(paths, json_store)
    migrations = ConfigMigrationRunner()
    for cfg_name in ("application.json", "servers.json", "clients.json", "permissions.json", "admin_users.json"):
        migrations.migrate_if_needed(
            paths.config_dir / cfg_name, cfg_name, lambda lbl: backup_manager.export_backup(label=lbl)
        )

    app_cfg, _ = json_store.read_model(
        paths.config_dir / "application.json", ApplicationConfig, default_factory=ApplicationConfig
    )
    sec_log = JsonlLogger(paths.security_logs_dir, "audit")
    app_log = JsonlLogger(paths.app_logs_dir, "app")
    conn_log = JsonlLogger(paths.connection_logs_dir, "conn")

    secret_store = DpapiSecretStore(paths.secure_dir / "protected_secrets.dat", local_machine=dpapi_local_machine)
    authenticator = Authenticator(
        paths.config_dir / "clients.json",
        paths.config_dir / "permissions.json",
        json_store,
        sec_log,
        trusted_proxies=app_cfg.trusted_proxies,
    )
    authorization = AuthorizationService(sec_log)
    admin_auth = AdminAuthManager(
        paths.config_dir / "admin_users.json", json_store, sec_log, secret_store=secret_store
    )
    pub_key = license_public_key_bytes or _PRODUCTION_ED25519_PUBKEY
    license_verifier = OfflineLicenseVerifier(
        paths.config_dir / "license.lic",
        pub_key,
        sec_log,
        policy_hooks=license_policy_hooks,
    )
    event_pipeline = EventPipeline(
        paths,
        authenticator,
        authorization,
        max_events_per_server=app_cfg.event_wal_max_events_per_server,
        retention_hours=app_cfg.event_wal_retention_hours,
        max_segment_bytes=app_cfg.event_wal_max_segment_bytes,
        max_segments=app_cfg.event_wal_max_segments,
        tick_throttle_ms=app_cfg.tick_throttle_ms,
    )
    supervisor = WorkerSupervisor(paths, json_store, secret_store, license_verifier, event_pipeline, conn_log)
    supervisor._heartbeat_interval_s = app_cfg.worker_heartbeat_interval_s
    supervisor._heartbeat_timeout_s = app_cfg.worker_heartbeat_timeout_s

    central_service = CentralGatewayService(app_cfg, supervisor, authorization, license_verifier, event_pipeline)
    admin_service = AdminService(
        paths,
        json_store,
        secret_store,
        authenticator,
        supervisor,
        license_verifier,
        backup_manager,
        sec_log,
        app_log,
        event_pipeline=event_pipeline,
        admin_auth=admin_auth,
    )
    inspector_service = SystemInspectorService(
        paths=paths,
        app_config=app_cfg,
        json_store=json_store,
        secret_store=secret_store,
        authenticator=authenticator,
        authorization=authorization,
        admin_auth=admin_auth,
        license_verifier=license_verifier,
        backup_manager=backup_manager,
        event_pipeline=event_pipeline,
        supervisor=supervisor,
        central_service=central_service,
        security_logger=sec_log,
        app_logger=app_log,
        public_key_bytes=pub_key,
    )
    return GatewayRuntime(
        paths=paths,
        app_config=app_cfg,
        json_store=json_store,
        secret_store=secret_store,
        security_logger=sec_log,
        app_logger=app_log,
        connection_logger=conn_log,
        authenticator=authenticator,
        authorization=authorization,
        admin_auth=admin_auth,
        license_verifier=license_verifier,
        backup_manager=backup_manager,
        event_pipeline=event_pipeline,
        supervisor=supervisor,
        central_service=central_service,
        admin_service=admin_service,
        inspector_service=inspector_service,
    )


def _attach_common_middlewares(app: FastAPI, runtime: GatewayRuntime) -> None:
    @app.middleware("http")
    async def request_guard_middleware(request: Request, call_next):
        request.state.request_id = f"req_{uuid.uuid4().hex[:16]}"
        cl = request.headers.get("content-length")
        if cl:
            try:
                cl_int = int(cl)
            except ValueError:
                return JSONResponse(
                    status_code=400,
                    content=ApiErrorEnvelope(
                        request_id=request.state.request_id,
                        error=ErrorDetail(code="VALIDATION_ERROR", message="Invalid Content-Length header."),
                    ).model_dump(mode="json"),
                )
            if cl_int > runtime.app_config.max_request_body_bytes:
                return JSONResponse(
                    status_code=413,
                    content=ApiErrorEnvelope(
                        request_id=request.state.request_id,
                        error=ErrorDetail(code="PAYLOAD_TOO_LARGE", message="Request body exceeds configured limit."),
                    ).model_dump(mode="json"),
                )
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.exception_handler(GatewayError)
    async def gateway_error_handler(request: Request, exc: GatewayError) -> JSONResponse:
        req_id = getattr(request.state, "request_id", f"req_{uuid.uuid4().hex[:16]}")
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


def create_fastapi_app(
    runtime: GatewayRuntime,
    *,
    include_admin: bool = True,
    manage_supervisor_lifespan: bool = True,
) -> FastAPI:
    """Create the FastAPI ASGI application with strict read-only V1.0 API, WS, and optional Admin UI."""

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if manage_supervisor_lifespan:
            await runtime.supervisor.start()
        try:
            yield
        finally:
            if manage_supervisor_lifespan:
                await runtime.supervisor.stop()

    docs_url = "/api/v1/docs" if runtime.app_config.openapi_docs_enabled else None
    openapi_url = "/api/v1/openapi.json" if runtime.app_config.openapi_docs_enabled else None

    app = FastAPI(
        title="MT5 Manager Gateway (V1.0 Read-Only)",
        version=__version__,
        docs_url=docs_url,
        openapi_url=openapi_url,
        redoc_url=None,
        lifespan=lifespan,
    )

    if runtime.app_config.cors_allowed_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=runtime.app_config.cors_allowed_origins,
            allow_methods=["GET", "OPTIONS"],
            allow_headers=["Authorization", "X-API-Key", "Content-Type"],
        )

    _attach_common_middlewares(app, runtime)
    app.include_router(create_rest_v1_router(runtime.authenticator, runtime.central_service))
    app.include_router(
        create_websocket_router(
            runtime.app_config,
            runtime.authenticator,
            runtime.authorization,
            runtime.supervisor,
            runtime.event_pipeline,
        )
    )
    if include_admin:
        app.include_router(
            create_admin_router(
                runtime.app_config,
                runtime.admin_auth,
                runtime.admin_service,
                runtime.inspector_service,
            )
        )

    return app


def create_admin_app(runtime: GatewayRuntime) -> FastAPI:
    """Dedicated local Administration Panel ASGI app bound to https://127.0.0.1:8443 by default."""
    app = FastAPI(
        title="MT5 Manager Gateway — Local Admin Panel",
        version=__version__,
        docs_url=None,
        openapi_url=None,
        redoc_url=None,
    )
    _attach_common_middlewares(app, runtime)
    app.include_router(
        create_admin_router(
            runtime.app_config,
            runtime.admin_auth,
            runtime.admin_service,
            runtime.inspector_service,
        )
    )
    return app
