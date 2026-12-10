@echo off
REM ===========================================================================
REM  FleetMedic - Scenario A: demo mode (no AWS account needed)
REM
REM  Double-click this file, or run it from cmd/PowerShell:
REM       run-demo.cmd
REM
REM  Why this exists: Windows blocks unsigned .ps1 files under the default
REM  RemoteSigned execution policy, which is what most judges have. A .cmd file
REM  is not governed by that policy, so this runs with no setup and no
REM  "not digitally signed" error. It does exactly what run-demo.ps1 does.
REM
REM  No AWS calls, no cost. Synthetic data only.
REM ===========================================================================
setlocal EnableDelayedExpansion
cd /d "%~dp0"

REM --- 0. make sure we are in the project folder ------------------------------
if not exist "serve.py" (
    echo [ERROR] serve.py not found here:
    echo         %CD%
    echo.
    echo This does not look like the FleetMedic folder. You are probably one
    echo level too deep - GitHub's ZIP creates FleetMedic-main\FleetMedic-main.
    echo.
    echo Try:
    echo     cd ..
    echo     python scripts\check_build.py
    echo.
    pause
    exit /b 1
)

REM --- silence pip upgrade notices, which are noise mid-setup ------------
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "PIP_NO_INPUT=1"

REM --- 1. find Python 3.10+ ---------------------------------------------------
set "PY="
for %%C in (py python python3) do (
    if not defined PY (
        %%C -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
        if !errorlevel! equ 0 set "PY=%%C"
    )
)
if not defined PY (
    echo [ERROR] No Python 3.10+ found.
    echo         Install from https://www.python.org/downloads/ and tick
    echo         "Add python.exe to PATH", or run:
    echo             winget install Python.Python.3.12
    echo.
    pause
    exit /b 1
)
echo [1/4] Using:
%PY% --version

REM --- 2. virtual environment -------------------------------------------------
if not exist ".venv\Scripts\python.exe" (
    echo [2/4] Creating .venv ...
    %PY% -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Could not create the virtual environment.
        pause
        exit /b 1
    )
) else (
    echo [2/4] Reusing existing .venv
)

set "VENV_PY=%CD%\.venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
    echo [ERROR] venv creation failed: %VENV_PY% missing
    pause
    exit /b 1
)

echo [2/4] Installing dependencies ^(a few seconds^) ...
"%VENV_PY%" -m pip install --quiet --disable-pip-version-check --upgrade pip >nul 2>&1
"%VENV_PY%" -m pip install --quiet --disable-pip-version-check -r requirements.txt >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Dependency install failed. Check your internet connection.
    pause
    exit /b 1
)

REM --- 3. fresh synthetic database -------------------------------------------
if not defined FLEETMEDIC_DB set "FLEETMEDIC_DB=.demo-state.db"
echo [3/4] Seeding synthetic tenants into %FLEETMEDIC_DB% ...
"%VENV_PY%" -c "import os; from engine.core import Store; Store(os.environ['FLEETMEDIC_DB']).seed()"
if errorlevel 1 (
    echo [ERROR] Seeding failed.
    pause
    exit /b 1
)

REM --- 4. run ----------------------------------------------------------------
if not defined PORT set "PORT=8000"
set "FLEETMEDIC_DEMO_MODE=1"
set "FLEETMEDIC_ALLOW_RESET=1"

echo.
echo ===================================================================
echo  FleetMedic demo running:  http://127.0.0.1:%PORT%
echo ===================================================================
echo  Create incident -^> Run diagnosis -^> Create proposal -^>
echo  Approve as demo approver -^> Execute simulation -^> Check tenant B -^>
echo  View evidence receipt
echo.
echo  Badge must read: DEMO MODE - RULES  ^(simulated rules, not a model^)
echo  Stop with Ctrl+C.
echo.

"%VENV_PY%" serve.py

endlocal
