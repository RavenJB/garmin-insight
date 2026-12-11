#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
python_bin="$repo_root/.venv/bin/python"
vite_bin="$repo_root/frontend/node_modules/.bin/vite"
if [[ ! -x "$python_bin" || ! -x "$vite_bin" ]]; then
  printf 'Dépendances absentes. Lancez : bash scripts/install.sh\n' >&2
  exit 1
fi

export GARMIN_INSIGHT_DEV_ORIGIN="http://127.0.0.1:5173"
"$vite_bin" --host 127.0.0.1 --port 5173 --strictPort &
vite_pid=$!
sleep 1
if ! kill -0 "$vite_pid" 2>/dev/null; then
  wait "$vite_pid" || true
  printf 'Vite n’a pas démarré. Vérifiez le port 5173 et les dépendances frontend.\n' >&2
  exit 1
fi
cleanup() {
  if kill -0 "$vite_pid" 2>/dev/null; then
    kill "$vite_pid" 2>/dev/null || true
    wait "$vite_pid" 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

printf 'Interface : http://127.0.0.1:5173\nAPI locale : http://127.0.0.1:8000 (code de jumelage dans ce terminal)\n'
cd "$repo_root"
"$python_bin" -m uvicorn backend.garmin_insight.main:app --host 127.0.0.1 --port 8000
