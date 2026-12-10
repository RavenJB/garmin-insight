$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

if (-not (Test-Path '.venv/Scripts/python.exe')) {
    $launcher = Get-Command py -ErrorAction SilentlyContinue
    if ($launcher) { & py -3 -m venv .venv } else { & python -m venv .venv }
}
& .venv/Scripts/python.exe -m pip install --upgrade pip
& .venv/Scripts/python.exe -m pip install -e '.[dev]'
Push-Location frontend
try { npm install } finally { Pop-Location }
Write-Host 'Dépendances installées. Lancez ./scripts/dev.ps1.'
