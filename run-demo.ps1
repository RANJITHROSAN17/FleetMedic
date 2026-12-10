# FleetMedic — Scenario A: demo mode (no AWS account needed).
#
# Windows PowerShell equivalent of run-demo.sh. Creates a local virtual
# environment, installs dependencies, seeds a synthetic database and starts
# the operator console. No AWS calls, no cost.
#
# Usage:  .\run-demo.ps1
#         $env:PORT=9000; .\run-demo.ps1
#
# If PowerShell blocks the script with "not digitally signed", you have two
# options. Either is fine:
#   1. Use the batch launcher instead - it is not subject to the execution
#      policy at all:   run-demo.cmd
#   2. Allow PowerShell scripts for this window only (no machine-wide change):
#         Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

function Say  ($m) { Write-Host $m -ForegroundColor Cyan }
function Warn ($m) { Write-Host $m -ForegroundColor Yellow }

# --- 1. find Python 3.10+ --------------------------------------------------
$py = $null
foreach ($c in @("py", "python", "python3")) {
    if (Get-Command $c -ErrorAction SilentlyContinue) {
        try {
            & $c -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" 2>$null
            if ($LASTEXITCODE -eq 0) { $py = $c; break }
        } catch { }
    }
}
if (-not $py) {
    Warn "No Python 3.10+ found."
    Write-Host "Install it from https://www.python.org/downloads/ (tick 'Add python.exe to PATH'),"
    Write-Host "or run:  winget install Python.Python.3.12"
    exit 1
}
Say ((& $py --version) + " via '$py'")

# --- 2. virtual environment ------------------------------------------------
if (-not (Test-Path ".venv")) {
    Say "Creating .venv ..."
    & $py -m venv .venv
} else {
    Say "Reusing existing .venv"
}

$venvPy = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) { Warn "venv creation failed: $venvPy missing"; exit 1 }

Say "Installing dependencies (a few seconds) ..."
& $venvPy -m pip install --quiet --upgrade pip
& $venvPy -m pip install --quiet -r requirements.txt

# --- 3. fresh synthetic database -------------------------------------------
if (-not $env:FLEETMEDIC_DB) { $env:FLEETMEDIC_DB = ".demo-state.db" }
Say "Seeding synthetic tenants into $env:FLEETMEDIC_DB ..."
& $venvPy -c "import os; from engine.core import Store; Store(os.environ['FLEETMEDIC_DB']).seed()"

# --- 4. run ----------------------------------------------------------------
if (-not $env:PORT) { $env:PORT = "8000" }
$env:FLEETMEDIC_DEMO_MODE = "1"
$env:FLEETMEDIC_ALLOW_RESET = "1"

Say ""
Say "==================================================================="
Say " FleetMedic demo running:  http://127.0.0.1:$($env:PORT)"
Say "==================================================================="
Say " Create incident -> Run diagnosis -> Create proposal ->"
Say " Approve as demo approver -> Execute simulation -> Check tenant B ->"
Say " View evidence receipt"
Say ""
Say " Badge must read: DEMO MODE - RULES (simulated rules, not a model)."
Say " Stop with Ctrl+C."
Say ""

& $venvPy serve.py
