# FleetMedic — original local console notes (Windows)

> ## Status: historical, superseded, do not follow as a first-time guide
>
> **Use [README.md](README.md) instead.** It is the current, tested instruction
> set, with copy-paste commands for Windows (`run-demo.cmd`, `run-real.cmd`) and
> macOS/Linux.
>
> This file is kept only to record what the original Windows workflow looked
> like. Concretely, it is out of date in these ways:
>
> | This file says | Current state |
> |---|---|
> | `py -3.14 -m venv .venv` | Any Python 3.10+ works; launchers pick it automatically |
> | Launch with `.\\.venv\\Scripts\\Activate.ps1` then `uvicorn` | Use `run-demo.cmd` / `run-real.cmd`, which set up the venv and seed data |
> | Needs `FLEETMEDIC_RUNTIME_ARN` pasted by hand | Optional; `FLEETMEDIC_BEDROCK_MODEL` alone is enough for real mode |
> | `$env:AWS_PROFILE = 'fleetmedic'` | Your profile name is whatever `aws configure` created ([AWS_SETUP.md](AWS_SETUP.md)) |
> | "A $5 budget target is not an enforced cap" | Superseded by the per-client/per-day cap in `engine/guard.py` |
>
> Nothing below is required to run or judge the project.

This is a local-only development snapshot, not a secure hosted application. It combines the Arena simulator and receipt enhancements with selected Runtime files downloaded from your Drive. The uploaded Runtime folder did not include the complete AgentCore CLI scaffold or the prior smoke-test script. The copied runtime configuration is not a deployable standalone stack. Preserve your existing Windows Runtime project; do not overwrite or redeploy it with this snapshot.

The simulator diagnose endpoint now calls AgentCore rather than local Strands. This adapter has passed unit tests with a fake client but has **not** been tested against your deployed Runtime. Its output handling and IAM permissions need a real integration test. Its synthetic-data check is a development guard, not a security boundary. The receipt uses an unkeyed SHA-256 checksum, not a signature.

## Run on Windows (new folder, without touching existing data)
1. Extract the ZIP to a new folder and open PowerShell in the extracted FleetMedic folder. Keep your existing Windows project unchanged.
2. Run:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:AWS_PROFILE = 'fleetmedic'
$env:AWS_REGION = 'ap-southeast-2'
$env:FLEETMEDIC_DB = 'fleetmedic-console-demo.db'
```
3. Set `FLEETMEDIC_RUNTIME_ARN` to the actual Runtime ARN already used in your successful smoke test (not the Runtime name). Do not paste credentials or login links into chat:

```powershell
$env:FLEETMEDIC_RUNTIME_ARN = 'PASTE_YOUR_RUNTIME_ARN_HERE'
```

4. Initialize the **new demo database only**. This command deletes simulator data in the database named by FLEETMEDIC_DB; verify the value before proceeding:

```powershell
$env:FLEETMEDIC_DB
python -c "import os; from engine.core import Store; Store(os.environ['FLEETMEDIC_DB']).seed()"
python -m unittest discover -s tests -v
python -m uvicorn engine.api:app --host 127.0.0.1 --port 8000
```
5. On the same computer open `http://127.0.0.1:8000`. Start an incident, run diagnosis (uses AWS and costs money), create a proposal, approve as demo approver, execute the simulation, check tenant B and view the receipt. Each is an independent manual step. If diagnosis fails, report the non-sensitive error message and stop; do not paste credentials or access tokens.

Resetting data: stop the server, check the database path, and repeat the seed command only when you intend to erase the test DB. This console is for one operator/browser session at a time; it has no durable UI session management. Runtime calls can incur costs; the $5 budget target is not an enforced cap.

## Security and judging gaps
No production authentication, secure tenant binding, durable audit signature, verified production telemetry, complete hosted experience, or real downstream remediation exists. The runtime role copied from Drive includes explicit denies but broad allows remain. Tenant checks and approvals here are simulated, not production security evidence. No public deployment until those issues are addressed. The receipt is a checksum, not proof of provenance. The as-built architecture, real end-to-end Runtime integration, judge access and benchmarks remain to be completed.
