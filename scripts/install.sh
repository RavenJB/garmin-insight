#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

python_bin="${PYTHON:-python3}"
if ! command -v "$python_bin" >/dev/null 2>&1; then
  printf 'Python 3.12+ est requis (commande cherchée : %s).\n' "$python_bin" >&2
  exit 1
fi
"$python_bin" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)' || {
  printf 'Python 3.12+ est requis. Version trouvée : %s\n' "$($python_bin --version 2>&1)" >&2
  exit 1
}

if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
  printf 'Node.js 20.19+ (ou 22.12+) et npm 10+ sont requis.\n' >&2
  exit 1
fi
node_version="$(node --version | sed 's/^v//')"
npm_version="$(npm --version)"
if ! NODE_VERSION="$node_version" NPM_VERSION="$npm_version" "$python_bin" -c 'import os, sys; node=tuple(map(int, os.environ["NODE_VERSION"].split("."))); npm=tuple(map(int, os.environ["NPM_VERSION"].split("."))); node_ok=(node[0] == 20 and node >= (20, 19)) or (node[0] == 22 and node >= (22, 12)) or node[0] > 22; sys.exit(0 if node_ok and npm[0] >= 10 else 1)' 2>/dev/null; then
  printf 'Node.js 20.19+ (ou 22.12+) et npm 10+ sont requis. Versions trouvées : Node.js %s, npm %s\n' "${node_version:-absent}" "${npm_version:-absent}" >&2
  exit 1
fi

if [[ -x .venv/bin/python ]]; then
  .venv/bin/python -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)' || {
    printf 'Le .venv existant utilise une version trop ancienne. Supprimez .venv puis relancez.\n' >&2
    exit 1
  }
else
  "$python_bin" -m venv .venv
fi

.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e '.[dev]'
(cd frontend && npm ci)
printf '\nDépendances installées. Lancez : bash scripts/dev.sh\n'
