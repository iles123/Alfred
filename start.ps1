param(
    [switch]$Rebuild,   # force a fresh web build
    [switch]$Web        # run the browser version instead of the desktop app
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$backend = Join-Path $root 'backend'
$web = Join-Path $root 'frontend\web'
$desk = Join-Path $root 'Desktop'
$py = Join-Path $backend 'venv\Scripts\python.exe'

if (-not (Test-Path $py)) { throw "Python venv not found at $py" }

# 1) build the static web bundle the desktop app serves (only if missing or forced)
$appIndex = Join-Path $desk 'app\index.html'
if ($Rebuild -or -not (Test-Path $appIndex)) {
    Write-Host 'Building web app...'
    npm --prefix $web run build
    if ($LASTEXITCODE -ne 0) { throw 'Web build failed' }
    Push-Location $desk
    try { node copyweb.js } finally { Pop-Location }
}

# 2) start the backend on :8000
$log = Join-Path $env:TEMP 'alfred-backend.log'
Write-Host 'Starting backend on http://localhost:8000 ...'
$be = Start-Process -FilePath $py -ArgumentList '-m', 'uvicorn', 'main:app', '--port', '8000' `
    -WorkingDirectory $backend -PassThru -WindowStyle Hidden `
    -RedirectStandardOutput $log -RedirectStandardError "$log.err"

$ok = $false
for ($i = 0; $i -lt 20; $i++) {
    Start-Sleep -Milliseconds 500
    try {
        $r = Invoke-RestMethod 'http://127.0.0.1:8000/' -TimeoutSec 1
        if ($r.ok) { $ok = $true; break }
    } catch {}
}
if (-not $ok) { Write-Warning "Backend not responding yet - see $log" }

try {
    if ($Web) {
        Write-Host 'Starting web app on http://localhost:3000 (Ctrl+C to stop)'
        npm --prefix $web run dev
    } else {
        Write-Host 'Launching Alfred desktop...'
        Push-Location $desk
        try { npm start } finally { Pop-Location }
    }
} finally {
    Write-Host 'Stopping backend...'
    if ($be -and -not $be.HasExited) { Stop-Process -Id $be.Id -Force -ErrorAction SilentlyContinue }
}
