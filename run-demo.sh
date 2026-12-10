#!/usr/bin/env bash
# FleetMedic — Scenario A: demo mode (no AWS account needed).
#
# Downloads nothing, calls no AWS, costs nothing. Creates a local virtual
# environment, installs the runtime dependencies, seeds a fresh synthetic
# database and starts the operator console.
#
# Usage:  ./run-demo.sh            (then open http://127.0.0.1:8000)
#         PORT=9000 ./run-demo.sh  (different port)
set -euo pipefail

cd "$(dirname "$0")"

say() { printf '\033[1;36m%s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m%s\033[0m\n' "$*"; }

# --- 1. find a Python 3.10+ interpreter -------------------------------------
PY=""
for candidate in python3.13 python3.12 python3.11 python3.10 python3 python; do
  if command -v "$candidate" >/dev/null 2>&1; then
    if "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)' 2>/dev/null; then
      PY="$candidate"; break
    fi
  fi
done
if [ -z "$PY" ]; then
  warn "No Python 3.10+ found."
  echo "Install Python 3.10 or newer, then run this script again."
  echo "  macOS:   brew install python"
  echo "  Ubuntu:  sudo apt install python3 python3-venv"
  echo "  Windows: use run-demo.cmd instead (no execution-policy change needed)"
  exit 1
fi
say "Using $("$PY" --version 2>&1)"

# --- 2. virtual environment -------------------------------------------------
if [ ! -d .venv ]; then
  say "Creating .venv ..."
  "$PY" -m venv .venv
else
  say "Reusing existing .venv"
fi

# shellcheck disable=SC1091
. .venv/bin/activate

say "Installing dependencies (a few seconds) ..."
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt

# --- 3. fresh synthetic database -------------------------------------------
# Only this file is replaced. Nothing else on disk is touched.
export FLEETMEDIC_DB="${FLEETMEDIC_DB:-.demo-state.db}"
say "Seeding synthetic tenants into ${FLEETMEDIC_DB} ..."
python -c "import os; from engine.core import Store; Store(os.environ['FLEETMEDIC_DB']).seed()"

# --- 4. run ----------------------------------------------------------------
PORT="${PORT:-8000}"
export FLEETMEDIC_DEMO_MODE=1
export FLEETMEDIC_ALLOW_RESET=1
export PORT

say ""
say "==================================================================="
say " FleetMedic demo running:  http://127.0.0.1:${PORT}"
say "==================================================================="
say " Click: Create incident -> Run diagnosis -> Create proposal"
say "        -> Approve as demo approver -> Execute simulation"
say "        -> Check tenant B -> View evidence receipt"
say ""
say " The badge must read: DEMO MODE - RULES"
say " Diagnosis is labelled simulated rules, not a model call."
say ""
say " Stop with Ctrl+C."
say ""
exec python serve.py
