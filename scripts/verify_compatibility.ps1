<#
.SYNOPSIS
    Automated external Windows compatibility & first-run smoke test procedure for MT5 Manager Gateway.
    Suitable for Windows 10 x64, Windows 11 x64, Windows Server 2019, 2022, and 2025.
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File verify_compatibility.ps1 -GatewayRoot "C:\MT5ManagerGateway"
#>
param(
    [string]$GatewayRoot = $PSScriptRoot,
    [string]$ReportPath = ""
)

$ErrorActionPreference = "Stop"
$GatewayRoot = (Resolve-Path $GatewayRoot).Path
$PyExe = Join-Path $GatewayRoot "application\python\python.exe"
if (-not (Test-Path $PyExe)) {
    throw "Embedded Python not found at $PyExe. Extract MT5ManagerGateway_Portable_RC2.zip first."
}

$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
$env:PYTHONNOUSERSITE = "1"
$env:MT5_GATEWAY_HOME = $GatewayRoot
Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
Remove-Item Env:PYTHONHOME -ErrorAction SilentlyContinue

$CheckPy = @"
import json, os, pathlib, platform, shutil, subprocess, sys, tempfile
from fastapi.testclient import TestClient
from mt5_gateway.app_runtime import build_gateway_runtime, create_fastapi_app, ensure_local_admin_tls_cert
from mt5_gateway.core.paths import GatewayPaths
from mt5_gateway.interfaces.mcp_server import build_mcp_server

os_info = platform.platform()
is_64 = platform.machine().lower() in ("amd64", "x86_64")
py_ver = sys.version.split()[0]

# Check VC++ CRT runtime files in embedded folder + System32
sys32 = pathlib.Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
emb_py = pathlib.Path(sys.executable).parent
vc_checks = {
    "embedded_vcruntime140": (emb_py / "vcruntime140.dll").exists(),
    "embedded_vcruntime140_1": (emb_py / "vcruntime140_1.dll").exists(),
    "system_vcruntime140": (sys32 / "vcruntime140.dll").exists(),
    "system_msvcp140": (sys32 / "msvcp140.dll").exists(),
}

# Temp isolated smoke test so customer data is untouched
tmp = pathlib.Path(tempfile.mkdtemp(prefix="mt5gw_compat_"))
try:
    rt = build_gateway_runtime(tmp)
    diag = rt.admin_service.get_diagnostics()
    rt.secret_store.set_secret("compat_probe", "probe_secret_val")
    dpapi_ok = rt.secret_store.get_secret("compat_probe") == "probe_secret_val"
    cert_p, key_p = ensure_local_admin_tls_cert(rt.paths, rt.app_config)
    app = create_fastapi_app(rt, include_admin=True, manage_supervisor_lifespan=True)
    with TestClient(app, base_url="https://127.0.0.1:8443", client=("127.0.0.1", 50000)) as c:
        health_rc = c.get("/api/v1/health").status_code
        admin_rc = c.get("/admin").status_code
    import asyncio
    mcp = build_mcp_server(rt.authenticator, rt.central_service, lambda: None)
    mcp_tools = len(asyncio.run(mcp.list_tools()))

    result = {
        "os_platform": os_info,
        "arch_x64": is_64,
        "python_version": py_ver,
        "vcruntime_checks": vc_checks,
        "dpapi_roundtrip_ok": dpapi_ok,
        "tls_cert_ok": cert_p.exists() and key_p.exists(),
        "rest_health_status": health_rc,
        "admin_ui_status": admin_rc,
        "mcp_tools_count": mcp_tools,
        "mt5manager_installed": diag["mt5manager_installed"],
        "mt5manager_loaded": diag["mt5manager_loaded"],
        "degraded_mode_compliant": (diag["license"]["degraded_mode"] is True and diag["license"]["max_mt5_servers"] == 0),
    }
    print(json.dumps(result, indent=2))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
"@

$OutJson = $CheckPy | & $PyExe -
if ($LASTEXITCODE -ne 0) { throw "Compatibility script execution failed." }
Write-Output $OutJson
if ($ReportPath) {
    $OutJson | Set-Content -Path $ReportPath -Encoding UTF8
    Write-Host "Saved compatibility report to $ReportPath"
}

