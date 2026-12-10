#!/usr/bin/env bash
# FleetMedic — Scenario B: REAL Amazon Bedrock diagnosis.
#
# This one calls AWS and therefore costs a small amount of money. It checks
# your credentials, confirms the model is actually reachable BEFORE starting
# the server, then runs the same workflow with a real model call.
#
# Usage:
#   export AWS_PROFILE=your-profile          # or AWS_ACCESS_KEY_ID/SECRET
#   export FLEETMEDIC_BEDROCK_MODEL=amazon.nova-lite-v1:0
#   ./run-real.sh
#
#   # or use an already-deployed AgentCore Runtime instead of direct Bedrock:
#   export FLEETMEDIC_RUNTIME_ARN=arn:aws:bedrock-agentcore:...
#   ./run-real.sh
#
#   # not sure what to set? check the setup first, with guidance on gaps:
#   ./run-real.sh --check
set -euo pipefail

cd "$(dirname "$0")"
say() { printf '\033[1;36m%s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m%s\033[0m\n' "$*"; }
die() { printf '\033[1;31m%s\033[0m\n' "$*"; exit 1; }

# --- 1. Python + deps -------------------------------------------------------
PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3 python; do
  if command -v "$c" >/dev/null 2>&1 && \
     "$c" -c 'import sys; raise SystemExit(0 if sys.version_info>=(3,10) else 1)' 2>/dev/null; then
    PY="$c"; break
  fi
done
[ -n "$PY" ] || die "No Python 3.10+ found."
[ -d .venv ] || { say "Creating .venv ..."; "$PY" -m venv .venv; }
# shellcheck disable=SC1091
. .venv/bin/activate
say "Installing dependencies ..."
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt

# --- setup check mode -------------------------------------------------------
if [ "${1:-}" = "--check" ]; then
  say "Checking your AWS setup ..."
  exec python scripts/check_aws_setup.py --probe
fi

# --- 2. credentials and target ---------------------------------------------
AWS_REGION="${AWS_REGION:-ap-southeast-2}"
export AWS_REGION

if [ -z "${FLEETMEDIC_RUNTIME_ARN:-}" ] && [ -z "${FLEETMEDIC_BEDROCK_MODEL:-}" ]; then
  die "Set FLEETMEDIC_BEDROCK_MODEL (direct Bedrock) or FLEETMEDIC_RUNTIME_ARN (AgentCore)."
fi

say "Resolving AWS identity ..."
if ! AWS_OUT=$(python - <<'PY'
import os, sys
try:
    import boto3
    ident = boto3.client("sts", region_name=os.getenv("AWS_REGION", "ap-southeast-2")).get_caller_identity()
    acct = ident["Account"]
    print(f"  account: ...{acct[-4:]}   arn: {ident['Arn'].split('/')[0]}")
except Exception as exc:
    print(f"  ERROR: {exc}")
    sys.exit(1)
PY
); then
  echo "$AWS_OUT"
  die "Could not authenticate to AWS. Set AWS_PROFILE or AWS_ACCESS_KEY_ID/SECRET, then retry."
fi
echo "$AWS_OUT"

# --- 3. prove the model is reachable BEFORE starting -----------------------
if [ -n "${FLEETMEDIC_RUNTIME_ARN:-}" ]; then
  say "Target: AgentCore Runtime (IAM permission needed: bedrock-agentcore:InvokeAgentRuntime)"
else
  say "Probing Amazon Bedrock model '${FLEETMEDIC_BEDROCK_MODEL}' (a few tokens, ~1 cent) ..."
  if ! PROBE=$(python - <<'PY'
import os, sys
sys.path.insert(0, os.getcwd())
from engine.bedrock_direct import diagnose_bedrock
from engine.runtime_client import RuntimeErrorSafe
incident = {"id":"preflight","resource":"checkout","state":"INVESTIGATING","simulated":True,
            "evidence":[{"id":"deploy-1","type":"deployment","revision":"bad","previous":"stable"},
                        {"id":"health-1","type":"health","error_rate":0.35}]}
try:
    out = diagnose_bedrock(incident)
    print("  OK - model responded:", (out["diagnosis"][:80] + "...").replace("\n", " "))
    print("  tokens:", out.get("usage"))
except RuntimeErrorSafe as exc:
    print(f"  FAILED: {exc}")
    sys.exit(1)
PY
); then
    echo "$PROBE"
    warn ""
    warn "Common causes:"
    warn "  - Model access not enabled: Bedrock console > Model access > request access"
    warn "  - Model not available in ${AWS_REGION}: try another model or region"
    warn "  - Missing permission: bedrock:InvokeModel"
    die  "Fix the above, then run ./run-real.sh again."
  fi
  echo "$PROBE"
fi

# --- 4. run -----------------------------------------------------------------
export FLEETMEDIC_DB="${FLEETMEDIC_DB:-.real-state.db}"
python -c "import os; from engine.core import Store; Store(os.environ['FLEETMEDIC_DB']).seed()"
export FLEETMEDIC_DEMO_MODE=1          # fallback only; a configured model always wins
export FLEETMEDIC_ALLOW_RESET=1
PORT="${PORT:-8000}"; export PORT

say ""
say "==================================================================="
say " FleetMedic REAL mode:  http://127.0.0.1:${PORT}"
say "==================================================================="
say " Verify: curl -s http://127.0.0.1:${PORT}/health   -> \"diagnosis_mode\":\"bedrock\" or \"agentcore\""
say " Badge must read: LIVE - AMAZON BEDROCK  (or AGENTCORE + BEDROCK)"
say ""
say " Capture proof for the submission:  python scripts/verify_aws.py"
say ""
say " NOTE: diagnosis is real; remediation and verification remain simulated."
say " Stop with Ctrl+C."
say ""
exec python serve.py
