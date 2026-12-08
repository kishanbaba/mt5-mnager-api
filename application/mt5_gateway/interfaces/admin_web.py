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
from mt5_gateway.services.inspector_service import SystemInspectorService

_ADMIN_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>MT5 Manager Gateway — Admin &amp; System Inspector (V1.0 Read-Only)</title>
<style>
  :root { --bg: #0b1120; --panel: #111827; --card: #1e293b; --border: #334155; --text: #e2e8f0; --muted: #94a3b8; --blue: #2563eb; --green: #059669; --amber: #d97706; --red: #dc2626; }
  * { box-sizing: border-box; }
  body { font-family: Segoe UI, system-ui, -apple-system, sans-serif; margin: 0; background: var(--bg); color: var(--text); }
  header { background: #1e293b; padding: 14px 24px; display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid var(--border); gap: 12px; flex-wrap: wrap; }
  .header-right { display: flex; gap: 10px; align-items: center; }
  .badge { background: #065f46; color: #a7f3d0; padding: 4px 10px; border-radius: 12px; font-size: 12px; font-weight: 600; }
  .mode-switch { background: #0f172a; border-bottom: 1px solid var(--border); padding: 10px 24px; display: flex; gap: 10px; align-items: center; }
  .mode-btn { background: #1e293b; color: #cbd5e1; border: 1px solid var(--border); padding: 8px 14px; border-radius: 6px; cursor: pointer; font-weight: 600; }
  .mode-btn.active { background: var(--blue); color: #fff; border-color: #3b82f6; }
  nav { background: var(--panel); padding: 8px 24px; display: flex; gap: 6px; flex-wrap: wrap; border-bottom: 1px solid #1f2937; }
  nav button { background: #1f2937; color: #cbd5e1; border: 1px solid #374151; padding: 6px 11px; border-radius: 6px; cursor: pointer; font-size: 13px; }
  nav button.active { background: var(--blue); color: #fff; border-color: #3b82f6; }
  main { padding: 20px 24px; max-width: 1280px; margin: 0 auto; }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 16px; margin-bottom: 16px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin-bottom: 16px; }
  .stat-card { background: #0f172a; border: 1px solid var(--border); border-radius: 8px; padding: 14px; }
  .stat-label { font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; }
  .stat-val { font-size: 22px; font-weight: 700; margin-top: 6px; }
  .pill { display: inline-block; padding: 2px 9px; border-radius: 10px; font-size: 11px; font-weight: 700; letter-spacing: .03em; }
  .pill-PASS, .pill-HEALTHY, .pill-READY_FOR_CONTROLLED_PILOT { background: #064e3b; color: #6ee7b7; }
  .pill-WARN, .pill-ATTENTION_REQUIRED, .pill-PILOT_READY_WITH_WARNINGS { background: #78350f; color: #fcd34d; }
  .pill-BLOCKED, .pill-DEGRADED, .pill-PILOT_READY_PENDING_ENV_OR_LICENSE { background: #7c2d12; color: #fdba74; }
  .pill-FAIL, .pill-ACTION_REQUIRED { background: #7f1d1d; color: #fca5a5; }
  .pill-SKIPPED { background: #334155; color: #cbd5e1; }
  .explain-box { background: #0f172a; border-left: 3px solid var(--blue); padding: 10px 14px; border-radius: 4px; margin-bottom: 14px; font-size: 13px; color: #cbd5e1; }
  input, textarea, select { background: #0f172a; color: var(--text); border: 1px solid #475569; border-radius: 4px; padding: 7px 10px; width: 100%; margin: 4px 0 10px; font-family: inherit; }
  button.primary { background: var(--blue); color: #fff; border: none; padding: 8px 14px; border-radius: 6px; cursor: pointer; margin-right: 8px; font-weight: 600; }
  button.success { background: var(--green); color: #fff; border: none; padding: 9px 16px; border-radius: 6px; cursor: pointer; font-weight: 600; }
  button.secondary { background: #334155; color: #fff; border: none; padding: 7px 12px; border-radius: 6px; cursor: pointer; margin-right: 6px; }
  table { width: 100%; border-collapse: collapse; margin-top: 8px; font-size: 13px; }
  th, td { border-bottom: 1px solid var(--border); padding: 8px 10px; text-align: left; vertical-align: top; }
  th { color: var(--muted); font-weight: 600; }
  pre { background: #020617; padding: 12px; border-radius: 6px; overflow: auto; max-height: 420px; font-size: 12px; border: 1px solid #1e293b; }
  .row { display: flex; gap: 10px; flex-wrap: wrap; align-items: end; }
  .col { flex: 1; min-width: 200px; }
</style>
</head>
<body>
<header>
  <div><strong>MT5 Manager Gateway</strong> — Local Administration &amp; System Inspector</div>
  <div class="header-right">
    <span class="badge">V1.0 READ-ONLY BOUNDARY</span>
    <button id="logoutBtn" class="secondary" style="display:none" onclick="doLogout()">Sign Out</button>
  </div>
</header>
<div id="workspaceBar" class="mode-switch" style="display:none">
  <button id="wsAdminBtn" class="mode-btn active" onclick="switchWorkspace('admin')">Operations &amp; Config</button>
  <button id="wsInspBtn" class="mode-btn" onclick="switchWorkspace('inspector')">System Inspector &amp; Diagnostics</button>
</div>
<nav id="adminTabs" style="display:none">
  <button onclick="showAdmin('dashboard', this)" class="active">Dashboard</button>
  <button onclick="showAdmin('servers', this)">MT5 Servers</button>
  <button onclick="showAdmin('connections', this)">Connection Status</button>
  <button onclick="showAdmin('clients', this)">API Clients</button>
  <button onclick="showAdmin('permissions', this)">Permissions</button>
  <button onclick="showAdmin('events', this)">Subscriptions &amp; Events</button>
  <button onclick="showAdmin('license', this)">License</button>
  <button onclick="showAdmin('settings', this)">Settings</button>
  <button onclick="showAdmin('seclogs', this)">Security Logs</button>
  <button onclick="showAdmin('applogs', this)">App Logs</button>
  <button onclick="showAdmin('backup', this)">Backup &amp; Recovery</button>
</nav>
<nav id="inspTabs" style="display:none">
  <button onclick="showInsp('overview', this)" class="active">1. Overview</button>
  <button onclick="showInsp('inventory', this)">2. Build Inventory</button>
  <button onclick="showInsp('mt5', this)">3. MT5 Diagnostics</button>
  <button onclick="showInsp('rest', this)">4. REST Explorer</button>
  <button onclick="showInsp('ws', this)">5. WebSocket Tester</button>
  <button onclick="showInsp('mcp', this)">6. MCP Inspector</button>
  <button onclick="showInsp('lic', this)">7. License Inspector</button>
  <button onclick="showInsp('sec', this)">8. Security Checks</button>
  <button onclick="showInsp('storage', this)">9. Storage &amp; Recovery</button>
  <button onclick="showInsp('tests', this)">10. Test Center</button>
  <button onclick="showInsp('history', this)">11. Test History</button>
  <button onclick="showInsp('readiness', this)">12. Release Readiness</button>
</nav>
<main>
  <div id="loginBox" class="card">
    <h3>Administrator Sign-In</h3>
    <p style="color:#94a3b8;font-size:13px">Sign in with your local gateway administrator credentials to inspect live state, run non-destructive diagnostics, or manage configuration.</p>
    <input id="u" placeholder="Admin Username"/>
    <input id="p" type="password" placeholder="Admin Password"/>
    <input id="totp" placeholder="6-digit TOTP Code (if enabled)"/>
    <button class="primary" onclick="doLogin()">Sign In</button>
    <div id="loginMsg" style="color:#fca5a5;margin-top:8px"></div>
  </div>

  <div id="adminPanel" class="card" style="display:none">
    <h3 id="secTitle">Dashboard</h3>
    <div id="actions" style="margin-bottom:12px"></div>
    <pre id="out">Loading...</pre>
  </div>

  <div id="inspPanel" style="display:none">
    <div id="inspContent" class="card">Loading System Inspector...</div>
  </div>
</main>
<script>
let csrf = "";
let currentWorkspace = window.location.pathname.endsWith("/inspector") ? "inspector" : "admin";

function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;","\\"":"&quot;","'":"&#39;"}[c]));
}
function pill(status) {
  const s = esc(status || "UNKNOWN");
  return '<span class="pill pill-' + s + '">' + s + '</span>';
}
async function api(path, method="GET", body=null) {
  const opts = { method, headers: { "Content-Type": "application/json" } };
  if (csrf) opts.headers["X-CSRF-Token"] = csrf;
  if (body !== null) opts.body = JSON.stringify(body);
  const r = await fetch(path, opts);
  const data = await r.json();
  if (!r.ok) throw new Error(data.error?.message || r.statusText);
  return data;
}
function setNavActive(containerId, btn) {
  if (!btn) return;
  document.querySelectorAll("#" + containerId + " button").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
}
function switchWorkspace(ws) {
  currentWorkspace = ws;
  wsAdminBtn.classList.toggle("active", ws === "admin");
  wsInspBtn.classList.toggle("active", ws === "inspector");
  adminTabs.style.display = ws === "admin" ? "flex" : "none";
  inspTabs.style.display = ws === "inspector" ? "flex" : "none";
  adminPanel.style.display = ws === "admin" ? "block" : "none";
  inspPanel.style.display = ws === "inspector" ? "block" : "none";
  if (ws === "admin") showAdmin("dashboard", adminTabs.querySelector("button"));
  else showInsp("overview", inspTabs.querySelector("button"));
}
async function doLogin() {
  try {
    const res = await api("/admin/api/login", "POST", { username: u.value, password: p.value, totp_code: totp.value || null });
    csrf = res.csrf_token;
    loginBox.style.display = "none";
    workspaceBar.style.display = "flex";
    logoutBtn.style.display = "inline-block";
    switchWorkspace(currentWorkspace);
  } catch (e) { loginMsg.textContent = e.message; }
}
async function doLogout() {
  try { await api("/admin/api/logout", "POST", {}); } catch (_) {}
  csrf = "";
  loginBox.style.display = "block";
  workspaceBar.style.display = "none";
  adminTabs.style.display = "none";
  inspTabs.style.display = "none";
  adminPanel.style.display = "none";
  inspPanel.style.display = "none";
  logoutBtn.style.display = "none";
}

/* --- Operations & Config Tabs --- */
async function createClientQuick() {
  const cid = prompt("Client ID (e.g. crm_01):");
  const cname = prompt("Client Name:");
  if (!cid || !cname) return;
  const res = await api("/admin/api/clients", "POST", { client_id: cid, name: cname });
  alert("Save this API key now (shown once):\\n" + res.api_key_once);
  showAdmin("clients");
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
async function showAdmin(sec, btn) {
  setNavActive("adminTabs", btn);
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

/* --- System Inspector & Safe Diagnostics (12 Sections) --- */
function renderChecksTable(checks) {
  if (!checks || !checks.length) return "<p>No checks recorded.</p>";
  let html = "<table><thead><tr><th>Check</th><th>Status</th><th>Detail / Remediation</th></tr></thead><tbody>";
  for (const c of checks) {
    html += "<tr><td><strong>" + esc(c.name) + "</strong>" + (c.latency_ms != null ? " <span style='color:#94a3b8'>(" + esc(c.latency_ms) + " ms)</span>" : "") + "</td>";
    html += "<td>" + pill(c.status) + "</td>";
    html += "<td>" + esc(c.detail);
    if (c.remediation) html += "<br/><span style='color:#fcd34d'>Action: " + esc(c.remediation) + "</span>";
    html += "</td></tr>";
  }
  return html + "</tbody></table>";
}

async function runCompleteDiagnostic() {
  inspContent.innerHTML = "<h3>Running Complete Safe Diagnostic...</h3><p>Testing environment, security, licensing, REST, WebSocket, MCP, storage, and configured MT5 servers (strictly read-only)...</p>";
  const res = await api("/admin/api/inspector/tests/run-all", "POST", {});
  let html = "<div class='row'><div class='col'><h3>Complete Safe Diagnostic Result " + pill(res.status) + "</h3><p>" + esc(res.summary) + "</p></div>";
  html += "<div><button class='primary' onclick='showInsp(\"history\")'>View Test History</button><button class='secondary' onclick='runCompleteDiagnostic()'>Re-Run</button></div></div>";
  html += renderChecksTable(res.checks);
  inspContent.innerHTML = html;
}

async function runCategoryDiagnostic(cat) {
  const outBox = document.getElementById("catResult");
  if (outBox) outBox.innerHTML = "<p>Running diagnostic...</p>";
  const res = await api("/admin/api/inspector/tests/run", "POST", { category: cat });
  if (outBox) outBox.innerHTML = "<h4>Result " + pill(res.status) + "</h4><p>" + esc(res.summary) + "</p>" + renderChecksTable(res.checks);
}

async function runServerDiagnostic(sid) {
  const box = document.getElementById("srvDiagOut");
  if (box) box.innerHTML = "<p>Running read-only diagnostic for " + esc(sid) + "...</p>";
  const res = await api("/admin/api/inspector/mt5/" + encodeURIComponent(sid) + "/diagnose", "POST", {});
  if (box) box.innerHTML = "<h4>Server " + esc(sid) + " " + pill(res.status) + "</h4>" + renderChecksTable(res.checks);
}

async function runRestProbe() {
  const path = document.getElementById("restPath").value;
  const key = document.getElementById("restKey").value;
  const box = document.getElementById("restOut");
  box.innerHTML = "<p>Executing HTTP GET " + esc(path) + "...</p>";
  const res = await api("/admin/api/inspector/rest/probe", "POST", { method: "GET", path, client_api_key: key || null });
  box.innerHTML = "<p>" + pill(res.status) + " HTTP " + esc(res.status_code) + " (" + esc(res.latency_ms) + " ms)</p><pre>" + esc(JSON.stringify(res.body, null, 2)) + "</pre>";
}

async function runWsTest() {
  const ch = document.getElementById("wsChannel").value;
  const key = document.getElementById("wsKey").value;
  const box = document.getElementById("wsOut");
  box.innerHTML = "<p>Running WebSocket protocol &amp; security checks...</p>";
  const res = await api("/admin/api/inspector/ws/test", "POST", { channel: ch, client_api_key: key || null });
  box.innerHTML = "<h4>WebSocket Result " + pill(res.status) + "</h4>" + renderChecksTable(res.checks);
}

async function runMcpTest() {
  const tool = document.getElementById("mcpTool").value;
  const key = document.getElementById("mcpKey").value;
  const rawArgs = document.getElementById("mcpArgs").value.trim();
  const args = rawArgs ? JSON.parse(rawArgs) : {};
  const box = document.getElementById("mcpOut");
  box.innerHTML = "<p>Running MCP read-only safety &amp; tool probe...</p>";
  const res = await api("/admin/api/inspector/mcp/test", "POST", { tool_name: tool, arguments: args, client_api_key: key || null });
  box.innerHTML = "<h4>MCP Result " + pill(res.status) + "</h4>" + renderChecksTable(res.checks) + "<pre>" + esc(JSON.stringify(res.checks, null, 2)) + "</pre>";
}

async function showInsp(sec, btn) {
  setNavActive("inspTabs", btn);
  inspContent.innerHTML = "<p>Loading...</p>";

  if (sec === "overview") {
    const d = await api("/admin/api/inspector/overview");
    let html = "<div class='row'><div class='col'><h3>1. System Inspector Overview " + pill(d.overall_status) + "</h3><p>" + esc(d.headline) + "</p></div>";
    html += "<div><button class='success' onclick='runCompleteDiagnostic()'>Run Complete Safe Diagnostic</button></div></div>";
    html += "<div class='explain-box'><strong>What this shows:</strong> Live operational health of your read-only MT5 Manager Gateway, license entitlement, SDK state, and configured server fleet. Nothing here is simulated.</div>";
    html += "<div class='grid'>";
    html += "<div class='stat-card'><div class='stat-label'>Gateway Mode</div><div class='stat-val'>v" + esc(d.gateway_version) + " (" + esc(d.gateway_mode) + ")</div></div>";
    html += "<div class='stat-card'><div class='stat-label'>MT5Manager SDK</div><div class='stat-val'>" + (d.sdk.loaded ? "Loaded" : "Not Loaded") + "</div></div>";
    html += "<div class='stat-card'><div class='stat-label'>License</div><div class='stat-val'>" + esc(d.license.mode) + "</div></div>";
    html += "<div class='stat-card'><div class='stat-label'>MT5 Servers</div><div class='stat-val'>" + esc(d.servers_summary.connected) + " / " + esc(d.servers_summary.total) + " connected</div></div>";
    html += "<div class='stat-card'><div class='stat-label'>Active API Clients</div><div class='stat-val'>" + esc(d.clients_summary.active) + "</div></div>";
    html += "<div class='stat-card'><div class='stat-label'>Uptime</div><div class='stat-val'>" + esc(d.uptime_seconds) + " s</div></div>";
    html += "</div>";
    if (d.last_diagnostic_run) {
      html += "<h4>Last Safe Diagnostic Run " + pill(d.last_diagnostic_run.status) + "</h4><p>" + esc(d.last_diagnostic_run.ts_utc) + " — " + esc(d.last_diagnostic_run.summary) + "</p>";
    }
    inspContent.innerHTML = html;
  } else if (sec === "inventory") {
    const d = await api("/admin/api/inspector/inventory");
    let html = "<h3>2. Build Inventory &amp; Module Status</h3>";
    html += "<div class='explain-box'><strong>What this does:</strong> Inspects all live gateway modules, interface route/tool counts, and installed Python dependencies.</div>";
    html += "<div class='grid'>";
    html += "<div class='stat-card'><div class='stat-label'>REST v1 Routes</div><div class='stat-val'>" + esc(d.interfaces.rest_v1.route_count) + " GET-only</div></div>";
    html += "<div class='stat-card'><div class='stat-label'>WS Verified Channels</div><div class='stat-val'>" + esc(d.interfaces.websocket_v1.verified_channels.join(", ")) + "</div></div>";
    html += "<div class='stat-card'><div class='stat-label'>MCP Stdio Tools</div><div class='stat-val'>" + esc(d.interfaces.mcp_stdio.tool_count) + " Read-Only</div></div>";
    html += "</div><h4>Modules</h4><table><thead><tr><th>Module</th><th>Purpose &amp; How to Test</th><th>Verification</th></tr></thead><tbody>";
    for (const m of d.modules) {
      html += "<tr><td><code>" + esc(m.module) + "</code></td><td>" + esc(m.purpose) + "<br/><span style='color:#94a3b8'>Test: " + esc(m.how_to_test) + "</span></td><td>" + pill(m.verification === "VERIFIED" ? "PASS" : "WARN") + "</td></tr>";
    }
    html += "</tbody></table><h4>Key Dependencies</h4><pre>" + esc(JSON.stringify(d.dependencies, null, 2)) + "</pre>";
    inspContent.innerHTML = html;
  } else if (sec === "mt5") {
    const d = await api("/admin/api/inspector/mt5");
    let html = "<h3>3. MT5 Server Diagnostics</h3>";
    html += "<div class='explain-box'><strong>How to test:</strong> Checks DPAPI credentials, license entitlement, MT5Manager SDK, TCP host:port reachability, and read-only worker RPC status without writing to MT5.</div>";
    if (!d.servers.length) html += "<p>No MT5 servers configured yet. Add one under Operations &amp; Config -> MT5 Servers.</p>";
    else {
      html += "<table><thead><tr><th>Server ID</th><th>Address</th><th>State</th><th>DPAPI Secret</th><th>Diagnostic</th></tr></thead><tbody>";
      for (const s of d.servers) {
        html += "<tr><td><strong>" + esc(s.server_id) + "</strong></td><td>" + esc(s.address) + "</td><td>" + pill(s.runtime_state === "connected" ? "PASS" : "BLOCKED") + " " + esc(s.runtime_state) + "</td>";
        html += "<td>" + (s.has_credential ? "Present" : "Missing") + "</td>";
        html += "<td><button class='primary' onclick='runServerDiagnostic(" + JSON.stringify(s.server_id) + ")'>Run Safe Diagnostic</button></td></tr>";
      }
      html += "</tbody></table>";
    }
    html += "<div id='srvDiagOut' style='margin-top:12px'></div>";
    inspContent.innerHTML = html;
  } else if (sec === "rest") {
    const d = await api("/admin/api/inspector/rest/catalog");
    let opts = d.routes.map(r => "<option value='" + esc(r.path) + "'>" + esc(r.path) + " — " + esc(r.description) + "</option>").join("");
    let html = "<h3>4. REST API Explorer (Strictly HTTP GET) " + pill(d.strict_get_only ? "PASS" : "FAIL") + "</h3>";
    html += "<div class='explain-box'><strong>What this does:</strong> Probes live <code>/api/v1/*</code> read-only routes. Leave API key blank to verify unauthenticated 401 enforcement, or supply a client API key to inspect authorized responses.</div>";
    html += "<div class='row'><div class='col'><label>Select Route Catalog (" + esc(d.total_routes) + " routes)</label><select onchange='restPath.value=this.value'>" + opts + "</select></div>";
    html += "<div class='col'><label>Request Path (GET only)</label><input id='restPath' value='/api/v1/health'/></div>";
    html += "<div class='col'><label>Optional Client X-API-Key</label><input id='restKey' type='password' placeholder='Optional mt5gw_... key'/></div></div>";
    html += "<button class='primary' onclick='runRestProbe()'>Send Read-Only GET Probe</button><div id='restOut' style='margin-top:12px'></div>";
    inspContent.innerHTML = html;
  } else if (sec === "ws") {
    const d = await api("/admin/api/inspector/ws");
    let html = "<h3>5. WebSocket Tester</h3>";
    html += "<div class='explain-box'><strong>How it tests:</strong> Verifies query-string keys are rejected (close 4401), invalid auth fails closed, and optionally subscribes with a client key to a verified read-only channel.</div>";
    html += "<p><strong>Endpoint:</strong> <code>" + esc(d.endpoint) + "</code> | <strong>Verified Channels:</strong> " + esc(d.verified_channels.join(", ")) + "</p>";
    html += "<div class='row'><div class='col'><label>Channel</label><select id='wsChannel'><option value='server'>server</option><option value='ticks'>ticks</option><option value='book'>book</option></select></div>";
    html += "<div class='col'><label>Optional Client X-API-Key</label><input id='wsKey' type='password' placeholder='Optional mt5gw_... key'/></div></div>";
    html += "<button class='primary' onclick='runWsTest()'>Run WebSocket Self-Test</button><div id='wsOut' style='margin-top:12px'></div>";
    inspContent.innerHTML = html;
  } else if (sec === "mcp") {
    const d = await api("/admin/api/inspector/mcp");
    let opts = d.tools.map(t => "<option value='" + esc(t.name) + "'>" + esc(t.name) + " — " + esc(t.description) + "</option>").join("");
    let html = "<h3>6. MCP Inspector (" + esc(d.tool_count) + " Tools) " + pill(d.strict_read_only ? "PASS" : "FAIL") + "</h3>";
    html += "<div class='explain-box'><strong>What this does:</strong> Audits MCP tool annotations (<code>readOnlyHint=True</code>, <code>destructiveHint=False</code>) and runs a safe live tool call.</div>";
    html += "<div class='row'><div class='col'><label>Tool</label><select id='mcpTool'>" + opts + "</select></div>";
    html += "<div class='col'><label>JSON Arguments</label><input id='mcpArgs' value='{}'/></div>";
    html += "<div class='col'><label>Optional Client API Key</label><input id='mcpKey' type='password' placeholder='Optional mt5gw_... key'/></div></div>";
    html += "<button class='primary' onclick='runMcpTest()'>Run MCP Safety &amp; Tool Probe</button><div id='mcpOut' style='margin-top:12px'></div>";
    inspContent.innerHTML = html;
  } else if (sec === "lic") {
    const d = await api("/admin/api/inspector/license");
    let html = "<h3>7. License Inspector " + pill(d.status.degraded_mode ? "DEGRADED" : "PASS") + "</h3>";
    html += "<div class='explain-box'><strong>OD-06 Offline Perpetual Policy:</strong> Ed25519 signature verification runs 100% offline against the embedded production public key (fingerprint <code>" + esc(d.embedded_public_key_fingerprint) + "</code>).</div>";
    html += "<button class='primary' onclick='probeLicense()'>Run Safe Ed25519 Forgery &amp; State Probe</button>";
    html += "<pre style='margin-top:12px'>" + esc(JSON.stringify(d, null, 2)) + "</pre><div id='licOut'></div>";
    inspContent.innerHTML = html;
  } else if (sec === "sec") {
    const d = await api("/admin/api/inspector/security", "POST", {});
    let html = "<h3>8. Security Check Center " + pill(d.status) + "</h3>";
    html += "<div class='explain-box'><strong>What this verifies:</strong> Read-only surface invariant, TLS &amp; loopback admin isolation, zero plaintext secrets, DPAPI roundtrip, fail-closed auth, and log scrubbing.</div>";
    html += "<p>" + esc(d.summary) + "</p>" + renderChecksTable(d.checks);
    inspContent.innerHTML = html;
  } else if (sec === "storage") {
    const d = await api("/admin/api/inspector/storage");
    let html = "<h3>9. Storage &amp; Recovery</h3>";
    html += "<div class='explain-box'><strong>How it tests:</strong> Runs non-destructive AtomicJsonStore, WAL crash-tail truncation recovery, and BackupManager SHA-256 roundtrip tests in an isolated temp folder.</div>";
    html += "<button class='primary' onclick='runStorageProbe()'>Run Storage, WAL &amp; Backup Self-Test</button>";
    html += "<div id='storageOut' style='margin-top:12px'></div><pre style='margin-top:12px'>" + esc(JSON.stringify(d, null, 2)) + "</pre>";
    inspContent.innerHTML = html;
  } else if (sec === "tests") {
    const d = await api("/admin/api/inspector/tests/catalog");
    let html = "<div class='row'><div class='col'><h3>10. Test Center</h3><p>Execute guided read-only diagnostics or individual category checks with plain-language results.</p></div>";
    html += "<div><button class='success' onclick='runCompleteDiagnostic()'>Run Complete Safe Diagnostic</button></div></div>";
    html += "<table><thead><tr><th>Suite</th><th>What It Checks &amp; Expected Result</th><th>Action</th></tr></thead><tbody>";
    for (const c of d.categories) {
      html += "<tr><td><strong>" + esc(c.title) + "</strong></td><td>" + esc(c.description) + "<br/><span style='color:#94a3b8'>Expected: " + esc(c.expected) + "</span></td>";
      html += "<td><button class='primary' onclick='runCategoryDiagnostic(" + JSON.stringify(c.id) + ")'>Run Check</button></td></tr>";
    }
    html += "</tbody></table><div id='catResult' style='margin-top:14px'></div>";
    inspContent.innerHTML = html;
  } else if (sec === "history") {
    const d = await api("/admin/api/inspector/tests/history?limit=30");
    let html = "<h3>11. Persistent Test History</h3><p>Sanitized diagnostic runs persisted to <code>logs/inspector/history_*.jsonl</code> across restarts.</p>";
    if (!d.entries.length) html += "<p>No diagnostic runs recorded yet. Open Overview or Test Center and click <strong>Run Complete Safe Diagnostic</strong>.</p>";
    else {
      html += "<table><thead><tr><th>Timestamp (UTC)</th><th>Category</th><th>Status</th><th>Counts (P/F/W/B/S)</th><th>Summary</th></tr></thead><tbody>";
      for (const e of d.entries) {
        const c = e.counts || {};
        html += "<tr><td>" + esc(e.ts_utc) + "</td><td><code>" + esc(e.category) + "</code></td><td>" + pill(e.status) + "</td>";
        html += "<td>" + esc(c.pass || 0) + "/" + esc(c.fail || 0) + "/" + esc(c.warn || 0) + "/" + esc(c.blocked || 0) + "/" + esc(c.skipped || 0) + "</td>";
        html += "<td>" + esc(e.summary) + "</td></tr>";
      }
      html += "</tbody></table>";
    }
    inspContent.innerHTML = html;
  } else if (sec === "readiness") {
    const d = await api("/admin/api/inspector/readiness");
    let html = "<h3>12. Release Readiness " + pill(d.verdict) + "</h3>";
    html += "<div class='explain-box'><strong>Honest Gate Evaluation:</strong> Summarizes real installation, license, SDK, security, and connectivity gates.</div>";
    html += "<table><thead><tr><th>Gate</th><th>Status</th><th>Evidence</th></tr></thead><tbody>";
    for (const g of d.gates) {
      html += "<tr><td><strong>" + esc(g.gate) + "</strong></td><td>" + pill(g.status) + "</td><td>" + esc(g.detail) + "</td></tr>";
    }
    html += "</tbody></table>";
    inspContent.innerHTML = html;
  }
}

async function probeLicense() {
  const res = await api("/admin/api/inspector/license/probe", "POST", {});
  document.getElementById("licOut").innerHTML = "<h4>Probe Result " + pill(res.status) + "</h4>" + renderChecksTable(res.checks);
}
async function runStorageProbe() {
  const res = await api("/admin/api/inspector/storage/test", "POST", {});
  document.getElementById("storageOut").innerHTML = "<h4>Self-Test Result " + pill(res.status) + "</h4>" + renderChecksTable(res.checks);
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


class RestProbeBody(BaseModel):
    method: str = "GET"
    path: str = "/api/v1/health"
    client_api_key: str | None = None


class WsTestBody(BaseModel):
    channel: str = "server"
    client_api_key: str | None = None


class McpTestBody(BaseModel):
    tool_name: str = "mt5_health_check"
    arguments: dict[str, Any] | None = None
    client_api_key: str | None = None


class DiagnosticCategoryBody(BaseModel):
    category: str


def create_admin_router(
    app_config: ApplicationConfig,
    admin_auth: AdminAuthManager,
    admin_service: AdminService,
    inspector_service: SystemInspectorService | None = None,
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
    @router.get("/inspector", response_class=HTMLResponse)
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

    # --- System Inspector & Interactive Safe Diagnostics (/admin/api/inspector/*) ---
    def _require_inspector() -> SystemInspectorService:
        if inspector_service is None:
            raise AuthorizationError("System Inspector service is not enabled on this router.")
        return inspector_service

    @router.get("/api/inspector/overview")
    def inspector_overview(
        request: Request,
        mt5gw_admin_sess: str | None = Cookie(default=None),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return _require_inspector().get_overview(user)

    @router.get("/api/inspector/inventory")
    async def inspector_inventory(
        request: Request,
        mt5gw_admin_sess: str | None = Cookie(default=None),
    ) -> dict[str, Any]:
        _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return await _require_inspector().get_build_inventory()

    @router.get("/api/inspector/mt5")
    def inspector_mt5_status(
        request: Request,
        mt5gw_admin_sess: str | None = Cookie(default=None),
    ) -> dict[str, Any]:
        _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return _require_inspector().get_mt5_servers_status()

    @router.post("/api/inspector/mt5/{server_id}/diagnose")
    async def inspector_mt5_diagnose(
        request: Request,
        server_id: str,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        return await _require_inspector().diagnose_mt5_server(user, server_id)

    @router.get("/api/inspector/rest/catalog")
    def inspector_rest_catalog(
        request: Request,
        mt5gw_admin_sess: str | None = Cookie(default=None),
    ) -> dict[str, Any]:
        _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return _require_inspector().get_rest_catalog()

    @router.post("/api/inspector/rest/probe")
    async def inspector_rest_probe(
        request: Request,
        body: RestProbeBody,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        return await _require_inspector().run_rest_probe(
            user, body.method, body.path, client_api_key=body.client_api_key
        )

    @router.get("/api/inspector/ws")
    def inspector_ws_status(
        request: Request,
        mt5gw_admin_sess: str | None = Cookie(default=None),
    ) -> dict[str, Any]:
        _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return _require_inspector().get_ws_status()

    @router.post("/api/inspector/ws/test")
    async def inspector_ws_test(
        request: Request,
        body: WsTestBody,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        return await _require_inspector().run_ws_self_test(
            user, client_api_key=body.client_api_key, channel=body.channel
        )

    @router.get("/api/inspector/mcp")
    async def inspector_mcp_status(
        request: Request,
        mt5gw_admin_sess: str | None = Cookie(default=None),
    ) -> dict[str, Any]:
        _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return await _require_inspector().inspect_mcp_server()

    @router.post("/api/inspector/mcp/test")
    async def inspector_mcp_test(
        request: Request,
        body: McpTestBody,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        return await _require_inspector().run_mcp_self_test(
            user,
            tool_name=body.tool_name,
            arguments=body.arguments,
            client_api_key=body.client_api_key,
        )

    @router.get("/api/inspector/license")
    def inspector_license(
        request: Request,
        mt5gw_admin_sess: str | None = Cookie(default=None),
    ) -> dict[str, Any]:
        _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return _require_inspector().get_license_inspector()

    @router.post("/api/inspector/license/probe")
    def inspector_license_probe(
        request: Request,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        return _require_inspector().run_license_verification_probe(user)

    @router.post("/api/inspector/security")
    async def inspector_security_checks(
        request: Request,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        return await _require_inspector().run_security_checks(user)

    @router.get("/api/inspector/storage")
    def inspector_storage(
        request: Request,
        mt5gw_admin_sess: str | None = Cookie(default=None),
    ) -> dict[str, Any]:
        _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return _require_inspector().get_storage_recovery_status()

    @router.post("/api/inspector/storage/test")
    def inspector_storage_test(
        request: Request,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        return _require_inspector().run_storage_self_test(user)

    @router.get("/api/inspector/tests/catalog")
    def inspector_test_catalog(
        request: Request,
        mt5gw_admin_sess: str | None = Cookie(default=None),
    ) -> dict[str, Any]:
        _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return _require_inspector().get_test_catalog()

    @router.post("/api/inspector/tests/run")
    async def inspector_test_run_category(
        request: Request,
        body: DiagnosticCategoryBody,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        return await _require_inspector().run_diagnostic_category(user, body.category)

    @router.post("/api/inspector/tests/run-all")
    async def inspector_test_run_all(
        request: Request,
        mt5gw_admin_sess: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    ) -> dict[str, Any]:
        user = _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess, x_csrf_token=x_csrf_token)
        return await _require_inspector().run_complete_safe_diagnostic(user)

    @router.get("/api/inspector/tests/history")
    def inspector_test_history(
        request: Request,
        limit: int = 50,
        mt5gw_admin_sess: str | None = Cookie(default=None),
    ) -> dict[str, Any]:
        _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return {"entries": _require_inspector().list_test_history(limit=limit)}

    @router.get("/api/inspector/readiness")
    def inspector_readiness(
        request: Request,
        mt5gw_admin_sess: str | None = Cookie(default=None),
    ) -> dict[str, Any]:
        _require_session(request, mt5gw_admin_sess=mt5gw_admin_sess)
        return _require_inspector().get_release_readiness()

    return router
