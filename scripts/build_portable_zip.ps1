<#
.SYNOPSIS
    Builds dist\MT5ManagerGateway_Portable.zip with embedded Python 3.14.4 amd64 and pinned dependencies.
.NOTES
    Per OD-09, MetaQuotes MT5Manager / MT5APIManager64.dll binaries are NOT bundled unless written
    commercial redistribution permission is confirmed. Customers install their authorized MT5Manager
    package via vendor\mt5_sdk\ and install_mt5_sdk.bat.
#>
param(
    [string]$OutputDir = "dist",
    [string]$ZipName = "MT5ManagerGateway_Portable.zip",
    [switch]$CreateZip = $true
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$DistRoot = Join-Path $RepoRoot $OutputDir
$CacheDir = Join-Path $DistRoot "cache"
$WheelCache = Join-Path $CacheDir "wheels"
$StageDir = Join-Path $DistRoot "MT5ManagerGateway"
$PyEmbedZip = Join-Path $CacheDir "python-3.14.4-embed-amd64.zip"

New-Item -ItemType Directory -Force -Path $CacheDir, $WheelCache | Out-Null

if (-not (Test-Path $PyEmbedZip)) {
    Write-Host "Downloading Python 3.14.4 embeddable amd64 runtime..."
    Invoke-WebRequest -Uri "https://www.python.org/ftp/python/3.14.4/python-3.14.4-embed-amd64.zip" -OutFile $PyEmbedZip
}

if (Test-Path $StageDir) { Remove-Item -Recurse -Force $StageDir }
New-Item -ItemType Directory -Force -Path $StageDir | Out-Null

foreach ($sub in @(
    "application", "application\python", "application\site-packages",
    "vendor\mt5_sdk", "config", "secure", "data", "logs",
    "certificates", "backups", "documentation"
)) {
    New-Item -ItemType Directory -Force -Path (Join-Path $StageDir $sub) | Out-Null
}

# 1. Extract embedded Python 3.14.4 amd64
Expand-Archive -Path $PyEmbedZip -DestinationPath (Join-Path $StageDir "application\python") -Force
$PthFile = Join-Path $StageDir "application\python\python314._pth"
@"
python314.zip
.
..
..\site-packages
..\site-packages\win32
..\site-packages\win32\lib
..\site-packages\Pythonwin
import site
"@ | Set-Content -Path $PthFile -Encoding ASCII

# 2. Download & unpack pinned runtime wheels (excluding MT5Manager proprietary binaries per OD-09)
$PinnedReqs = @(
    "fastapi==0.139.0",
    "uvicorn==0.50.2",
    "starlette==1.3.1",
    "websockets==17.4",
    "pydantic==2.13.4",
    "pydantic_core==2.46.4",
    "annotated-doc==0.0.4",
    "annotated-types==0.7.0",
    "typing_extensions==4.16.0",
    "typing-inspection==0.4.2",
    "anyio==4.14.1",
    "idna==3.18",
    "h11==0.16.0",
    "click==8.4.2",
    "colorama==0.4.6",
    "cryptography==49.0.0",
    "cffi==2.1.0",
    "pycparser==3.0",
    "argon2-cffi==25.1.0",
    "argon2-cffi-bindings==25.1.0",
    "numpy==2.4.4",
    "mcp==2.3.0",
    "mcp-types==2.3.0",
    "httpx2==2.18.1",
    "httpcore2==2.18.1",
    "truststore==0.10.5",
    "jsonschema==4.26.0",
    "jsonschema-specifications==2025.9.1",
    "attrs==26.1.0",
    "referencing==0.37.0",
    "rpds-py==2026.9.1",
    "opentelemetry-api==1.46.1",
    "python-multipart==0.0.34",
    "pywin32==312",
    "sse-starlette==3.7.1",
    "PyJWT==2.13.0"
)

$SitePkgs = Join-Path $StageDir "application\site-packages"
$ReqTxt = Join-Path $CacheDir "pinned-runtime-requirements.txt"
$PinnedReqs | Set-Content -Path $ReqTxt -Encoding ASCII

python -m pip download --no-deps --only-binary=:all: --platform win_amd64 --python-version 3.14 -d $WheelCache -r $ReqTxt
if ($LASTEXITCODE -ne 0) { throw "pip download failed" }

# Unpack wheels cleanly via Python zipfile (excludes *.whl metadata bloat if desired, keeps .dist-info for SBOM)
$UnpackScript = @"
import glob, os, zipfile, sys
site_pkgs = sys.argv[1]
wheels = sorted(glob.glob(os.path.join(sys.argv[2], '*.whl')))
for whl in wheels:
    if os.path.basename(whl).lower().startswith('mt5manager'):
        continue
    with zipfile.ZipFile(whl, 'r') as zf:
        zf.extractall(site_pkgs)
print(f'Unpacked {len(wheels)} wheels into {site_pkgs}')
"@
python -c $UnpackScript $SitePkgs $WheelCache
if ($LASTEXITCODE -ne 0) { throw "wheel unpack failed" }

# Ensure pywin32 DLLs are beside python.exe and pywin32_bootstrap is preserved
$PyWinSys = Join-Path $SitePkgs "pywin32_system32"
if (Test-Path $PyWinSys) {
    Copy-Item -Force "$PyWinSys\*.dll" (Join-Path $StageDir "application\python")
}
@"
win32
win32\lib
Pythonwin
import pywin32_bootstrap
"@ | Set-Content -Path (Join-Path $SitePkgs "pywin32.pth") -Encoding ASCII

# Safety assert: verify zero MetaQuotes binaries accidentally staged
$ForbiddenDll = Get-ChildItem -Path $StageDir -Recurse -Include "MT5APIManager64.dll","_core*.pyd" -ErrorAction SilentlyContinue
if ($ForbiddenDll) {
    throw "ERROR: MetaQuotes proprietary binary found in portable stage without OD-09 clearance: $($ForbiddenDll.FullName)"
}

# 3. Copy gateway application, config templates, and documentation
python -c "import shutil, sys; shutil.copytree(sys.argv[1], sys.argv[2], dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))" (Join-Path $RepoRoot "application\mt5_gateway") (Join-Path $StageDir "application\mt5_gateway")
if ($LASTEXITCODE -ne 0) { throw "copytree mt5_gateway failed" }
Copy-Item -Force (Join-Path $RepoRoot "config\*.template.json") (Join-Path $StageDir "config")
Copy-Item -Force $ReqTxt (Join-Path $StageDir "documentation\pinned-runtime-requirements.txt")
Copy-Item -Force (Join-Path $RepoRoot "docs\MASTER_PROJECT_SPECIFICATION.md") (Join-Path $StageDir "documentation")
Copy-Item -Force (Join-Path $RepoRoot "docs\04-api\REST_API_SPECIFICATION.md") (Join-Path $StageDir "documentation")
Copy-Item -Force (Join-Path $RepoRoot "docs\04-api\WEBSOCKET_EVENT_SPECIFICATION.md") (Join-Path $StageDir "documentation")
Copy-Item -Force (Join-Path $RepoRoot "docs\04-api\MCP_TOOL_SPECIFICATION.md") (Join-Path $StageDir "documentation")
Copy-Item -Force (Join-Path $RepoRoot "docs\06-licensing\OFFLINE_LICENSE_SPECIFICATION.md") (Join-Path $StageDir "documentation")
Copy-Item -Force (Join-Path $RepoRoot "docs\07-release\THIRD_PARTY_NOTICES.md") (Join-Path $StageDir "documentation")
Copy-Item -Force (Join-Path $RepoRoot "docs\07-release\sbom_inventory.json") (Join-Path $StageDir "documentation")
Copy-Item -Force (Join-Path $RepoRoot "docs\08-release-guides\*.md") (Join-Path $StageDir "documentation")
Copy-Item -Force (Join-Path $RepoRoot "scripts\verify_compatibility.ps1") (Join-Path $StageDir "verify_compatibility.ps1")

@"
Customer-Provided MetaQuotes MT5Manager SDK Folder (OD-09)
===========================================================
Place either:
  1. mt5manager-5.0.5735-cp314-cp314-win_amd64.whl
OR
  2. The extracted MT5Manager\ package directory (containing __init__.py, _core.cp314-win_amd64.pyd, MT5APIManager64.dll)

Then run install_mt5_sdk.bat from the MT5ManagerGateway root folder.
"@ | Set-Content -Path (Join-Path $StageDir "vendor\mt5_sdk\README.txt") -Encoding ASCII

# 4. Portable Windows launcher scripts
@"
@echo off
setlocal
set MT5_GATEWAY_HOME=%~dp0
if "%MT5_GATEWAY_HOME:~-1%"=="\" set MT5_GATEWAY_HOME=%MT5_GATEWAY_HOME:~0,-1%
set PYTHONNOUSERSITE=1
if not exist "%MT5_GATEWAY_HOME%\application\site-packages\MT5Manager" (
    echo [WARN] Customer-provided MT5Manager SDK not yet installed in application\site-packages\MT5Manager.
    echo        See documentation\INSTALLATION_AND_STARTUP_GUIDE.md and run install_mt5_sdk.bat.
)
"%MT5_GATEWAY_HOME%\application\python\python.exe" -m mt5_gateway --home "%MT5_GATEWAY_HOME%" serve
"@ | Set-Content -Path (Join-Path $StageDir "start_gateway.bat") -Encoding ASCII

@"
@echo off
setlocal
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { `$_.CommandLine -match 'mt5_gateway' } | ForEach-Object { Stop-Process -Id `$_.ProcessId -Force }"
echo Stopped MT5 Manager Gateway processes.
"@ | Set-Content -Path (Join-Path $StageDir "stop_gateway.bat") -Encoding ASCII

@"
@echo off
setlocal
set MT5_GATEWAY_HOME=%~dp0
if "%MT5_GATEWAY_HOME:~-1%"=="\" set MT5_GATEWAY_HOME=%MT5_GATEWAY_HOME:~0,-1%
set PYTHONNOUSERSITE=1
set ADMIN_USER=%1
if "%ADMIN_USER%"=="" set ADMIN_USER=admin
"%MT5_GATEWAY_HOME%\application\python\python.exe" -m mt5_gateway --home "%MT5_GATEWAY_HOME%" bootstrap-admin --username "%ADMIN_USER%" --enable-totp
"@ | Set-Content -Path (Join-Path $StageDir "bootstrap_admin.bat") -Encoding ASCII

@"
@echo off
setlocal
set MT5_GATEWAY_HOME=%~dp0
if "%MT5_GATEWAY_HOME:~-1%"=="\" set MT5_GATEWAY_HOME=%MT5_GATEWAY_HOME:~0,-1%
set PYTHONNOUSERSITE=1
"%MT5_GATEWAY_HOME%\application\python\python.exe" -m mt5_gateway --home "%MT5_GATEWAY_HOME%" doctor
"@ | Set-Content -Path (Join-Path $StageDir "diagnose_gateway.bat") -Encoding ASCII

@"
@echo off
setlocal
set MT5_GATEWAY_HOME=%~dp0
if "%MT5_GATEWAY_HOME:~-1%"=="\" set MT5_GATEWAY_HOME=%MT5_GATEWAY_HOME:~0,-1%
set PYTHONNOUSERSITE=1
"%MT5_GATEWAY_HOME%\application\python\python.exe" -m mt5_gateway --home "%MT5_GATEWAY_HOME%" mcp-stdio
"@ | Set-Content -Path (Join-Path $StageDir "mcp_stdio.bat") -Encoding ASCII

@"
@echo off
setlocal
set MT5_GATEWAY_HOME=%~dp0
if "%MT5_GATEWAY_HOME:~-1%"=="\" set MT5_GATEWAY_HOME=%MT5_GATEWAY_HOME:~0,-1%
set PYTHONNOUSERSITE=1
"%MT5_GATEWAY_HOME%\application\python\python.exe" -m mt5_gateway --home "%MT5_GATEWAY_HOME%" setup
"@ | Set-Content -Path (Join-Path $StageDir "setup_gateway.bat") -Encoding ASCII

@"
@echo off
setlocal
set MT5_GATEWAY_HOME=%~dp0
if "%MT5_GATEWAY_HOME:~-1%"=="\" set MT5_GATEWAY_HOME=%MT5_GATEWAY_HOME:~0,-1%
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%MT5_GATEWAY_HOME%\verify_compatibility.ps1" -GatewayRoot "%MT5_GATEWAY_HOME%"
"@ | Set-Content -Path (Join-Path $StageDir "verify_compatibility.bat") -Encoding ASCII

@"
@echo off
setlocal
set GW_ROOT=%~dp0
set VENDOR_DIR=%GW_ROOT%vendor\mt5_sdk
set DEST_DIR=%GW_ROOT%application\site-packages
set PY_EXE=%GW_ROOT%application\python\python.exe

if exist "%VENDOR_DIR%\MT5Manager\__init__.py" (
    xcopy /E /I /Y "%VENDOR_DIR%\MT5Manager" "%DEST_DIR%\MT5Manager" >nul
    echo Installed MT5Manager folder from vendor\mt5_sdk\MT5Manager.
    exit /b 0
)

for %%W in ("%VENDOR_DIR%\mt5manager-*.whl") do (
    "%PY_EXE%" -c "import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2]); print('Extracted', sys.argv[1])" "%%~fW" "%DEST_DIR%"
    exit /b 0
)

echo [ERROR] No MT5Manager package found in %VENDOR_DIR%.
echo Place mt5manager-*.whl or MT5Manager\ folder in %VENDOR_DIR% and re-run install_mt5_sdk.bat.
exit /b 1
"@ | Set-Content -Path (Join-Path $StageDir "install_mt5_sdk.bat") -Encoding ASCII

if ($CreateZip) {
    $ZipPath = Join-Path $DistRoot $ZipName
    if (Test-Path $ZipPath) { Remove-Item -Force $ZipPath }
    $ZipScript = @"
import os, sys, zipfile
stage_dir, zip_path = sys.argv[1], sys.argv[2]
parent = os.path.dirname(stage_dir)
with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
    for root, dirs, files in os.walk(stage_dir):
        rel_dir = os.path.relpath(root, parent)
        if not files and not dirs:
            zf.writestr(rel_dir.replace('\\', '/') + '/', b'')
        for f in files:
            fp = os.path.join(root, f)
            zf.write(fp, os.path.relpath(fp, parent))
"@
    python -c $ZipScript $StageDir $ZipPath
    if ($LASTEXITCODE -ne 0) { throw "Zip creation failed" }
    $Item = Get-Item $ZipPath
    Write-Host "Built portable ZIP: $($Item.FullName) ($($Item.Length) bytes)"
} else {
    Write-Host "Staged portable directory: $StageDir"
}
