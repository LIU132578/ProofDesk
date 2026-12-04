#!/usr/bin/env sh
set -eu

SEED="${1:-20261202}"
SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
REPO_ROOT="$(dirname "$SCRIPT_DIR")"

echo "== ProofDesk One-Click Demo Initialization =="
cd "$REPO_ROOT/backend"

if [ -x ".venv/bin/python" ]; then
  PYTHON_BIN=".venv/bin/python"
else
  PYTHON_BIN="python"
fi

"$PYTHON_BIN" -m app.scripts.init_demo --seed "$SEED"
echo "== ProofDesk Demo Initialization Complete =="
