$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

$venvPython = Join-Path $repoRoot '.venv/Scripts/python.exe'
if (Test-Path $venvPython) {
    $pythonVersion = & $venvPython -c 'import sys; print("%d.%d" % sys.version_info[:2])'
    if ([version]$pythonVersion -lt [version]'3.12') {
        throw "Python $pythonVersion détecté dans .venv. Supprimez cet environnement puis relancez l’installation avec Python 3.12+."
    }
} else {
    $launcher = Get-Command py -ErrorAction SilentlyContinue
    if ($launcher) {
        & py -3.12 -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 est requis. Installez-le puis relancez ce script.' }
    } else {
        $python = Get-Command python -ErrorAction SilentlyContinue
        if (-not $python) { throw 'Python 3.12+ est requis. Installez Python puis relancez ce script.' }
        $pythonVersion = & $python.Source -c 'import sys; print("%d.%d" % sys.version_info[:2])'
        if ([version]$pythonVersion -lt [version]'3.12') { throw "Python $pythonVersion détecté; Python 3.12+ est requis." }
        & $python.Source -m venv .venv
    }
}

$node = Get-Command node -ErrorAction SilentlyContinue
$npm = Get-Command npm -ErrorAction SilentlyContinue
if (-not $node -or -not $npm) { throw 'Node.js 20.19+ (ou 22.12+) et npm 10+ sont requis.' }
$nodeVersion = (& $node.Source --version).TrimStart('v')
$npmVersion = & $npm.Source --version
$nodeParsed = [version]$nodeVersion
$nodeSupported = ($nodeParsed.Major -eq 20 -and $nodeParsed -ge [version]'20.19') -or ($nodeParsed.Major -ge 22 -and ($nodeParsed.Major -gt 22 -or $nodeParsed -ge [version]'22.12'))
if (-not $nodeSupported -or [version]$npmVersion -lt [version]'10.0') {
    throw "Versions détectées: Node.js $nodeVersion, npm $npmVersion. Versions minimales: Node.js 20.19+/22.12+ et npm 10+."
}

& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'La mise à jour de pip a échoué.' }
& $venvPython -m pip install -e '.[dev]'
if ($LASTEXITCODE -ne 0) { throw 'Installation des dépendances Python échouée.' }
Push-Location frontend
try {
    & $npm.Source ci
    if ($LASTEXITCODE -ne 0) { throw 'Installation npm ci échouée.' }
} finally { Pop-Location }
Write-Host 'Dépendances installées. Lancez ./scripts/dev.ps1.'
