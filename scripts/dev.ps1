$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repoRoot '.venv/Scripts/python.exe'
if (-not (Test-Path $python)) { throw 'Environnement Python absent. Lancez ./scripts/install.ps1.' }

$env:GARMIN_INSIGHT_DEV_ORIGIN = 'http://127.0.0.1:5173'
$npm = (Get-Command npm -ErrorAction Stop).Source
Start-Process -FilePath $npm -ArgumentList @('run', 'dev', '--', '--host', '127.0.0.1') -WorkingDirectory (Join-Path $repoRoot 'frontend') -WindowStyle Hidden
Write-Host 'Interface : http://127.0.0.1:5173'
Write-Host 'API locale : http://127.0.0.1:8000 (code de jumelage dans ce terminal)'
& $python -m uvicorn backend.garmin_insight.main:app --host 127.0.0.1 --port 8000
