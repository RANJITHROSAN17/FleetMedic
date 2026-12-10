@echo off
REM ===========================================================================
REM  FleetMedic - Scenario B: REAL Amazon Bedrock diagnosis
REM
REM  This one calls AWS and costs a small amount of money. It checks your
REM  credentials and proves the model is reachable BEFORE starting the server.
REM
REM  Why .cmd: Windows blocks unsigned .ps1 files under the default policy.
REM
REM  Setup (in the same window, before running):
REM      set FLEETMEDIC_BEDROCK_MODEL=amazon.nova-lite-v1:0
REM      set AWS_REGION=ap-southeast-2
REM      set AWS_PROFILE=your-profile
REM      run-real.cmd
REM
REM  Or use an already-deployed AgentCore Runtime instead of direct Bedrock:
REM      set FLEETMEDIC_RUNTIME_ARN=arn:aws:bedrock-agentcore:...
REM      run-real.cmd
REM
REM  Not sure what to set? Run the setup check first - it tells you exactly
REM  what is missing and where to get it:
REM      run-real.cmd --check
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

REM --- 1. Python + deps -------------------------------------------------------
set "PY="
for %%C in (py python python3) do (
    if not defined PY (
        %%C -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
        if !errorlevel! equ 0 set "PY=%%C"
    )
)
if not defined PY (
    echo [ERROR] No Python 3.10+ found. Install from https://www.python.org/downloads/
    pause
    exit /b 1
)
REM --- setup check mode ------------------------------------------------------
if /i "%~1"=="--check" goto :setupcheck

echo [1/4] Using:
%PY% --version

if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Creating .venv ...
    %PY% -m venv .venv
)
set "VENV_PY=%CD%\.venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
    echo [ERROR] venv creation failed: %VENV_PY% missing
    pause
    exit /b 1
)
echo [1/4] Installing dependencies ...
"%VENV_PY%" -m pip install --quiet --disable-pip-version-check --upgrade pip >nul 2>&1
"%VENV_PY%" -m pip install --quiet --disable-pip-version-check -r requirements.txt >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Dependency install failed.
    pause
    exit /b 1
)

REM --- 2. credentials and target ---------------------------------------------
if not defined AWS_REGION set "AWS_REGION=ap-southeast-2"

if not defined FLEETMEDIC_RUNTIME_ARN if not defined FLEETMEDIC_BEDROCK_MODEL (
    echo.
    echo [ERROR] No diagnosis path configured.
    echo         Set one of these first, in this window:
    echo             set FLEETMEDIC_BEDROCK_MODEL=amazon.nova-lite-v1:0
    echo             set FLEETMEDIC_RUNTIME_ARN=arn:aws:bedrock-agentcore:...
    echo.
    pause
    exit /b 1
)

echo [2/4] Resolving AWS identity ...
"%VENV_PY%" -c "import os,sys; import boto3; i=boto3.client('sts',region_name=os.environ['AWS_REGION']).get_caller_identity(); print('  account: ...'+i['Account'][-4:])"
if errorlevel 1 (
    echo.
    echo [ERROR] Could not authenticate to AWS.
    echo         Set AWS_PROFILE, or AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY,
    echo         then run run-real.cmd again.
    pause
    exit /b 1
)

REM --- 3. prove the model is reachable BEFORE starting -----------------------
if defined FLEETMEDIC_RUNTIME_ARN (
    echo [3/4] Target: AgentCore Runtime ^(needs bedrock-agentcore:InvokeAgentRuntime^)
) else (
    echo [3/4] Probing Amazon Bedrock model '%FLEETMEDIC_BEDROCK_MODEL%' ^(~1 cent^) ...
    "%VENV_PY%" -c "import os,sys; sys.path.insert(0,os.getcwd()); from engine.bedrock_direct import diagnose_bedrock; from engine.runtime_client import RuntimeErrorSafe; inc={'id':'preflight','resource':'checkout','state':'INVESTIGATING','simulated':True,'evidence':[{'id':'deploy-1','type':'deployment','revision':'bad','previous':'stable'},{'id':'health-1','type':'health','error_rate':0.35}]}; out=diagnose_bedrock(inc); print('  OK - model responded:', (out['diagnosis'][:80]+'...').replace(chr(10),' ')); print('  tokens:', out.get('usage'))"
    if errorlevel 1 (
        echo.
        echo [ERROR] The model did not respond. Common causes:
        echo         - Model access not enabled: Bedrock console ^> Model access
        echo         - Model not available in %AWS_REGION%
        echo         - Missing permission: bedrock:InvokeModel
        echo.
        pause
        exit /b 1
    )
)

REM --- 4. run ----------------------------------------------------------------
if not defined FLEETMEDIC_DB set "FLEETMEDIC_DB=.real-state.db"
"%VENV_PY%" -c "import os; from engine.core import Store; Store(os.environ['FLEETMEDIC_DB']).seed()"
set "FLEETMEDIC_DEMO_MODE=1"
set "FLEETMEDIC_ALLOW_RESET=1"
if not defined PORT set "PORT=8000"

echo.
echo ===================================================================
echo  FleetMedic REAL mode:  http://127.0.0.1:%PORT%
echo ===================================================================
echo  Verify: curl -s http://127.0.0.1:%PORT%/health  -^> "diagnosis_mode":"bedrock"
echo  Badge must read: LIVE - AMAZON BEDROCK  ^(or AGENTCORE + BEDROCK^)
echo.
echo  Capture proof for the submission:  python scripts\verify_aws.py
echo.
echo  NOTE: diagnosis is real; remediation and verification remain simulated.
echo  Stop with Ctrl+C.
echo.

"%VENV_PY%" serve.py
goto :eof

REM ===========================================================================
:setupcheck
REM Verifies SDK, region, credentials and model access, then explains any gap.
REM See AWS_SETUP.md for where each value comes from.
echo Checking your AWS setup ...
if not exist ".venv\Scripts\python.exe" (
    echo   creating .venv first ...
    %PY% -m venv .venv
)
set "VENV_PY=%CD%\.venv\Scripts\python.exe"
"%VENV_PY%" -m pip install --quiet --disable-pip-version-check -r requirements.txt >nul 2>&1
set "PYTHONPATH=%CD%"
"%VENV_PY%" scripts\check_aws_setup.py --probe %2 %3
goto :eof

endlocal
