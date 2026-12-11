$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repoRoot '.venv/Scripts/python.exe'
if (-not (Test-Path $python)) { throw 'Environnement Python absent. Lancez ./scripts/install.ps1.' }
$frontendModules = Join-Path $repoRoot 'frontend/node_modules'
if (-not (Test-Path $frontendModules)) { throw 'Dépendances frontend absentes. Lancez ./scripts/install.ps1.' }

$backendListener = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($backendListener) { throw "Le port 8000 est déjà utilisé (PID $($backendListener.OwningProcess)). Arrêtez une autre instance avant de relancer." }

$frontendListener = Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
$viteProcess = $null
if ($frontendListener) {
    $owner = Get-CimInstance Win32_Process -Filter "ProcessId = $($frontendListener.OwningProcess)"
    $frontendPath = Join-Path $repoRoot 'frontend'
    if (-not $owner.CommandLine -or $owner.CommandLine -notmatch 'vite' -or $owner.CommandLine -notlike "*$frontendPath*") {
        throw "Le port 5173 est déjà utilisé par un autre programme (PID $($frontendListener.OwningProcess))."
    }
    Write-Host 'Interface Vite déjà active : http://127.0.0.1:5173'
} else {
    $node = (Get-Command node.exe -ErrorAction Stop).Source
    $viteEntry = Join-Path $frontendModules 'vite/bin/vite.js'
    $viteProcess = Start-Process -FilePath $node -ArgumentList @($viteEntry, '--host', '127.0.0.1', '--port', '5173', '--strictPort') -WorkingDirectory (Join-Path $repoRoot 'frontend') -WindowStyle Hidden -PassThru
    Start-Sleep -Milliseconds 800
    if ($viteProcess.HasExited) { throw 'Vite ne démarre pas. Vérifiez npm et les dépendances frontend.' }
    Write-Host 'Interface : http://127.0.0.1:5173'
}

$env:GARMIN_INSIGHT_DEV_ORIGIN = 'http://127.0.0.1:5173'
Write-Host 'API locale : http://127.0.0.1:8000 (code de jumelage dans ce terminal)'
try {
    & $python -m uvicorn backend.garmin_insight.main:app --host 127.0.0.1 --port 8000
} finally {
    if ($viteProcess -and -not $viteProcess.HasExited) {
        & taskkill.exe /PID $viteProcess.Id /T /F | Out-Null
    }
}
