"""Local Web Administration Panel (/admin UI + /admin/api/*), https://127.0.0.1:8443 by default."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Cookie, Header, Request, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from mt5_gateway.core.config_schemas import ApplicationConfig, ClientPermissionPolicy, ServerDefinition
from mt5_gateway.core.errors import AuthenticationError, AuthorizationError
from mt5_gateway.security.admin_auth import AdminAuthManager
from mt5_gateway.security.auth import ip_in_cidrs, resolve_client_ip
from mt5_gateway.services.admin_service import AdminService

_ADMIN_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>MT5 Manager Gateway — Local Admin Panel (V1.0 Read-Only)</title>
<style>
  body { font-family: Segoe UI, system-ui, sans-serif; margin: 0; background: #0f172a; color: #e2e8f0; }
  header { background: #1e293b; padding: 14px 24px; display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #334155; }
  .badge { background: #065f46; color: #a7f3d0; padding: 4px 10px; border-radius: 12px; font-size: 12px; }
  nav { background: #111827; padding: 8px 24px; display: flex; gap: 8px; flex-wrap: wrap; border-bottom: 1px solid #1f2937; }
  nav button { background: #1f2937; color: #cbd5e1; border: 1px solid #374151; padding: 6px 12px; border-radius: 6px; cursor: pointer; }
  nav button.active { background: #2563eb; color: #fff; border-color: #3b82f6; }
  main { padding: 20px 24px; max-width: 1100px; }
  .card { background: #1e293b; border: 1px solid #334155; border-radius: 8px; padding: 16px; margin-bottom: 16px; }
  input, textarea, select { background: #0f172a; color: #e2e8f0; border: 1px solid #475569; border-radius: 4px; padding: 6px 8px; width: 100%; box-sizing: border-box; margin: 4px 0 10px; }
  button.primary { background: #2563eb; color: #fff; border: none; padding: 8px 14px; border-radius: 6px; cursor: pointer; margin-right: 8px; }
  pre { background: #020617; padding: 12px; border-radius: 6px; overflow: auto; max-height: 360px; font-size: 12px; }
</style>
</head>
<body>
<header>
  <div><strong>MT5 Manager Gateway</strong> — Local Administration</div>
  <span class="badge">V1.0 READ-ONLY BOUNDARY</span>
</header>
<nav id="tabs">
  <button onclick="show('dashboard')" class="active">Dashboard</button>
  <button onclick="show('servers')">MT5 Servers</button>
  <button onclick="show('connections')">Connection Status</button>
  <button onclick="show('clients')">API Clients</button>
  <button onclick="show('permissions')">Permissions</button>
  <button onclick="show('events')">Subscriptions &amp; Events</button>
  <button onclick="show('license')">License</button>
  <button onclick="show('settings')">Settings</button>
  <button onclick="show('seclogs')">Security Logs</button>
  <button onclick="show('applogs')">App Logs</button>
  <button onclick="show('backup')">Backup &amp; Recovery</button>
</nav>
<main>
  <div id="loginBox" class="card">
    <h3>Administrator Sign-In</h3>
    <input id="u" placeholder="Admin Username"/>
    <input id="p" type="password" placeholder="Admin Password"/>
    <input id="totp" placeholder="6-digit TOTP Code (if enabled)"/>
    <button class="primary" onclick="doLogin()">Sign In</button>
    <div id="loginMsg"></div>
  </div>
  <div id="panel" class="card" style="display:none">
    <h3 id="secTitle">Dashboard</h3>
    <div id="actions" style="margin-bottom:12px"></div>
    <pre id="out">Loading...</pre>
  </div>
</main>
<script>
let csrf = "";
async function api(path, method="GET", body=null) {
  const opts = { method, headers: { "Content-Type": "application/json" } };
  if (csrf) opts.headers["X-CSRF-Token"] = csrf;
  if (body) opts.body = JSON.stringify(body);
  const r = await fetch(path, opts);
  const data = await r.json();
  if (!r.ok) throw new Error(data.error?.message || r.statusText);
  return data;
}
async function doLogin() {
  try {
    const res = await api("/admin/api/login", "POST", { username: u.value, password: p.value, totp_code: totp.value || null });
    csrf = res.csrf_token;
    loginBox.style.display = "none";
    panel.style.display = "block";
    show("dashboard");
  } catch (e) { loginMsg.textContent = e.message; }
}
async function createClientQuick() {
  const cid = prompt("Client ID (e.g. crm_01):");
  const cname = prompt("Client Name:");
  if (!cid || !cname) return;
  const res = await api("/admin/api/clients", "POST", { client_id: cid, name: cname });
  alert("Save this API key now (shown once):\\n" + res.api_key_once);
  show("clients");
}
async function deactivateLicense() {
  if (!confirm("Deactivate local license and generate offline transfer receipt?")) return;
  const res = await api("/admin/api/license/deactivate", "POST", {});
  out.textContent = JSON.stringify(res, null, 2);
}
async function exportBackup() {
  const res = await api("/admin/api/backup/export", "POST", { include_secrets: false });
  alert("Backup written: " + res.filename);
}
async function provisionTotp() {
  const res = await api("/admin/api/totp/provision", "POST", {});
  out.textContent = JSON.stringify(res, null, 2);
}
async function show(sec) {
  const map = {
    dashboard: "/admin/api/dashboard",
    servers: "/admin/api/servers",
    connections: "/admin/api/logs/connection",
    clients: "/admin/api/clients",
    permissions: "/admin/api/permissions",
    events: "/admin/api/events",
    license: "/admin/api/license",
    settings: "/admin/api/settings",
    seclogs: "/admin/api/logs/security",
    applogs: "/admin/api/logs/application",
    backup: "/admin/api/diagnostics"
  };
  secTitle.textContent = sec.toUpperCase();
  actions.innerHTML = "";
  if (sec === "clients") actions.innerHTML = '<button class="primary" onclick="createClientQuick()">+ Create API Client</button>';
  if (sec === "license") actions.innerHTML = '<button class="primary" onclick="deactivateLicense()">Deactivate for Offline Transfer</button>';
  if (sec === "backup") actions.innerHTML = '<button class="primary" onclick="exportBackup()">Export Config Backup</button><button class="primary" onclick="provisionTotp()">Enable/Rotate Admin TOTP</button>';
  out.textContent = JSON.stringify(await api(map[sec]), null, 2);
}
</script>
</body>
</html>
"""


class AdminLoginBody(BaseModel):
    username: str
    password: str
    totp_code: str | None = None


class ServerUpsertBody(BaseModel):
    definition: ServerDefinition
    password: str | None = None


class ClientCreateBody(BaseModel):
    client_id: str
    name: str
    ip_allowlist: list[str] | None = None
    expires_days: int | None = None


class ClientStatusBody(BaseModel):
    status: str


class LicenseActivateBody(BaseModel):
    license_json: str


class BackupExportBody(BaseModel):
    include_secrets: bool = False
    passphrase: str | None = None


class BackupRestoreBody(BaseModel):
    filename: str
    passphrase: str | None = None


def create_admin_router(
    app_config: ApplicationConfig,
    admin_auth: AdminAuthManager,
    admin_service: AdminService,
) -> APIRouter:
    """Create loopback-restricted Admin UI + JSON API router."""
    router = APIRouter(prefix="/admin", tags=["Local Administration"])

    def _assert_admin_network(request: Request) -> str:
        peer_ip = request.client.host if request.client else "0.0.0.0"
        resolved = resolve_client_ip(peer_ip, request.headers.get("x-forwarded-for"), app_config.trusted_proxies)
        if not app_config.admin_allow_remote:
            if resolved not in ("127.0.0.1", "::1"):
                raise AuthorizationError("Remote admin access is disabled.")
        elif not ip_in_cidrs(resolved, app_config.admin_ip_allowlist):
            raise AuthorizationError("Source IP not permitted for remote admin.")
        return resolved

    def _require_session(
        request: Request,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> str:
        _assert_admin_network(request)
        require_csrf = request.method not in ("GET", "HEAD", "OPTIONS")
        sess = admin_auth.validate_session(mt5gw_admin_sess, csrf_token=x_csrf_token, require_csrf=require_csrf)
        return sess.username

    @router.get("", response_class=HTMLResponse)
    def admin_index(request: Request) -> HTMLResponse:
        _assert_admin_network(request)
        return HTMLResponse(
            _ADMIN_HTML,
            headers={
                "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none';",
                "X-Frame-Options": "DENY",
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "no-store",
            },
        )

    @router.post("/api/login")
    def admin_login(request: Request, response: Response, body: AdminLoginBody) -> dict[str, Any]:
        ip = _assert_admin_network(request)
        if not admin_auth.has_any_admin():
            raise AuthenticationError("No admin user configured. Run bootstrap-admin CLI first.")
        sess = admin_auth.login(body.username, body.password, totp_code=body.totp_code, peer_ip=ip)
        response.set_cookie(
            key="mt5gw_admin_sess",
            value=sess.session_id,
            path="/admin",
            max_age=3600,
            httponly=True,
            samesite="strict",
            secure=app_config.admin_tls_enabled or app_config.tls_enabled,
        )
        return {"ok": True, "username": sess.username, "csrf_token": sess.csrf_token}

    @router.post("/api/logout")
    def admin_logout(
        request: Request, response: Response, mt5gw_admin_sess: str | None = Cookie(default=None)
    ) -> dict[str, bool]:
        _assert_admin_network(request)
        admin_auth.logout(mt5gw_admin_sess)
        response.delete_cookie("mt5gw_admin_sess", path="/admin")
        return {"ok": True}

    @router.post("/api/totp/provision")
    def provision_totp(
        request: Request,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, str]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        return admin_service.provision_totp(user)

    @router.get("/api/dashboard")
    def get_dashboard(
        request: Request,
        mt5gw_admin_sess: str | None = Cookie(default=None),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return admin_service.dashboard_summary(user)

    @router.get("/api/diagnostics")
    def get_diagnostics(
        request: Request,
        mt5gw_admin_sess: str | None = Cookie(default=None),
    ) -> dict[str, Any]:
        _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return admin_service.get_diagnostics()

    @router.get("/api/events")
    def get_events(
        request: Request,
        server_id: str | None = None,
        limit: int = 50,
        mt5gw_admin_sess: str | None = Cookie(default=None),
    ) -> dict[str, Any]:
        _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return {"events": admin_service.list_recent_events(server_id=server_id, limit=min(limit, 200))}

    @router.get("/api/servers")
    def get_servers(request: Request, mt5gw_admin_sess: str | None = Cookie(default=None)) -> dict[str, Any]:
        _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return {"servers": admin_service.list_servers_masked()}

    @router.post("/api/servers")
    async def upsert_server(
        request: Request,
        body: ServerUpsertBody,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        await admin_service.upsert_server(user, body.definition, body.password)
        return {"ok": True, "server_id": body.definition.server_id}

    @router.delete("/api/servers/{server_id}")
    async def delete_server(
        request: Request,
        server_id: str,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        await admin_service.delete_server(user, server_id)
        return {"ok": True}

    @router.post("/api/servers/{server_id}/reconnect")
    async def reconnect_server(
        request: Request,
        server_id: str,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        await admin_service.reconnect_server(user, server_id)
        return {"ok": True, "server_id": server_id}

    @router.get("/api/clients")
    def get_clients(request: Request, mt5gw_admin_sess: str | None = Cookie(default=None)) -> dict[str, Any]:
        _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return {"clients": admin_service.list_clients()}

    @router.post("/api/clients")
    def create_client(
        request: Request,
        body: ClientCreateBody,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        return admin_service.create_client(
            user, client_id=body.client_id, name=body.name, ip_allowlist=body.ip_allowlist, expires_days=body.expires_days
        )

    @router.post("/api/clients/{client_id}/rotate")
    def rotate_client(
        request: Request,
        client_id: str,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        return admin_service.rotate_client_key(user, client_id)

    @router.post("/api/clients/{client_id}/status")
    def set_client_status(
        request: Request,
        client_id: str,
        body: ClientStatusBody,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        admin_service.set_client_status(user, client_id, body.status)
        return {"ok": True}

    @router.get("/api/permissions")
    def get_permissions(request: Request, mt5gw_admin_sess: str | None = Cookie(default=None)) -> dict[str, Any]:
        _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return {"permissions": admin_service.get_permissions()}

    @router.put("/api/permissions")
    def set_permissions(
        request: Request,
        body: ClientPermissionPolicy,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        admin_service.set_client_permissions(user, body)
        return {"ok": True}

    @router.get("/api/license")
    def get_license(request: Request, mt5gw_admin_sess: str | None = Cookie(default=None)) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return admin_service.dashboard_summary(user)["license"]

    @router.post("/api/license/activate")
    async def activate_license(
        request: Request,
        body: LicenseActivateBody,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        res = admin_service.activate_license(user, body.license_json)
        await admin_service._sup.reload_servers()
        return res

    @router.post("/api/license/deactivate")
    async def deactivate_license(
        request: Request,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        res = admin_service.deactivate_license_for_transfer(user)
        await admin_service._sup.reload_servers()
        return res

    @router.get("/api/settings")
    def get_settings(request: Request, mt5gw_admin_sess: str | None = Cookie(default=None)) -> dict[str, Any]:
        _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return admin_service.get_app_settings()

    @router.put("/api/settings")
    def update_settings(
        request: Request,
        body: ApplicationConfig,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        return admin_service.update_app_settings(user, body)

    @router.get("/api/logs/security")
    def get_security_logs(
        request: Request, limit: int = 100, mt5gw_admin_sess: str | None = Cookie(default=None)
    ) -> dict[str, Any]:
        _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return {"entries": admin_service.tail_security_logs(min(limit, 500))}

    @router.get("/api/logs/application")
    def get_app_logs(
        request: Request, limit: int = 100, mt5gw_admin_sess: str | None = Cookie(default=None)
    ) -> dict[str, Any]:
        _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return {"entries": admin_service.tail_application_logs(min(limit, 500))}

    @router.get("/api/logs/connection")
    def get_connection_logs(
        request: Request, limit: int = 100, mt5gw_admin_sess: str | None = Cookie(default=None)
    ) -> dict[str, Any]:
        _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return {"entries": admin_service.tail_connection_logs(min(limit, 500))}

    @router.post("/api/backup/export")
    def export_backup(
        request: Request,
        body: BackupExportBody,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        fname = admin_service.export_backup(user, include_secrets=body.include_secrets, passphrase=body.passphrase)
        return {"ok": True, "filename": fname}

    @router.post("/api/backup/restore")
    def restore_backup(
        request: Request,
        body: BackupRestoreBody,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        restored = admin_service.restore_backup(user, body.filename, passphrase=body.passphrase)
        return {"ok": True, "restored": restored}

    return router
