# FleetMedic

### Evidence-backed incident response for managed service providers

**AWS MSP AI Hackathon · Track 1: Run Your MSP Better**  
**Status: runnable demo · [MIT licensed](LICENSE)**

FleetMedic explores how an MSP operator can move from a noisy incident to a reviewed recovery action while preserving an evidence trail. Its current implementation combines a real AWS AI diagnosis with a **synthetic**, deterministic recovery workflow. It does not change customer AWS resources.

> ### Judges: start here
>
> **The full workflow runs with no AWS account, credentials or cost.**
>
> - **Overview page:** <https://ranjithrosan17.github.io/FleetMedic/> — project landing page with the real-vs-simulated table and judge links.
> - **Hosted demo:** see the submission form for the URL. The hosted instance can call **real Amazon Bedrock** on the server's IAM role, so judges get real model output without an AWS account; a rate-limited cost guard caps spend. Setup: [DEPLOY.md](DEPLOY.md) Option D. Deploy your own in ~5 minutes with `render.yaml` / `Dockerfile` / `apprunner.yaml`.
> - **Run locally (any OS):**
>   ```bash
>   pip install -r requirements.txt
>   FLEETMEDIC_DEMO_MODE=1 python serve.py   # then open http://127.0.0.1:8000
>   ```
> - **Original safety lab (no AWS):** `python -m unittest discover -s tests -v`
>
> In demo mode, diagnosis step 2 returns a **deterministic rule-based advisory that is labelled as simulated** — it is not a model call. The real AgentCore + Strands + Amazon Bedrock path is used automatically whenever `FLEETMEDIC_RUNTIME_ARN` is configured. The UI badge always tells you which path produced the answer. Full guide: [DEPLOY.md](DEPLOY.md).
>
> **What is real vs. simulated:** the Bedrock AgentCore diagnosis is a real model call; evidence, remediation and verification are simulated. To reproduce and capture the real-AWS path, run `python scripts/verify_aws.py` — see [AWS_VERIFICATION.md](AWS_VERIFICATION.md).

## The MSP problem

An MSP often supports multiple customer environments at once. During an incident, an operator must identify relevant evidence, decide what to do, obtain approval for a specific action, and confirm the outcome without losing track of the customer boundary. FleetMedic's proposed focus is making that chain of decisions visible and testable—not merely producing an AI-generated summary.

## What the current preview does

1. **Creates a synthetic checkout incident** with a simulated deployment, health signal and 20 alert records.
2. **Requests an advisory diagnosis** from a deployed Amazon Bedrock AgentCore Runtime using Strands Agents and Amazon Bedrock. The diagnosis can cite evidence and express uncertainty; it cannot approve or execute an action.
3. **Creates a fixed simulated rollback proposal.** A different demo persona approves the proposal; the simulator checks action integrity, approval expiry, and service preconditions before execution.
4. **Executes and verifies a simulated rollback.** A separate deterministic check examines simulator state. This is not real health telemetry or a customer AWS change.
5. **Exports an incident receipt** with evidence, proposal, approval, events and verification. Its SHA-256 checksum detects an unaccompanied change; it is **not a signature** and can be recomputed by anyone.
6. **Runs a local safety lab** covering successful recovery, no approval, same-actor approval, cross-tenant attempts, expired approval, modified proposal, changed preconditions and replay.

The 20 alerts are seeded records in one synthetic incident. This is not proof that a general-purpose alert-correlation algorithm handles arbitrary production alerts.

## What has actually been demonstrated

- The project owner ran the local console against their deployed AgentCore Runtime. The real model returned a diagnosis citing synthetic evidence.
- In that same local workflow, the simulated incident resolved, an evidence receipt was generated, and simulated tenant B reported healthy.
- One receipt recorded approximately **74 seconds** between creation and completion. This is one simulated run, not a production MTTR benchmark, a comparison with a baseline, or a measured ROI.
- The safety lab has been run locally for 10 repetitions of eight scenarios: **80/80 passed** in that execution. Run it yourself for current results. These checks exercise in-memory simulator logic, not production identity, network isolation, or AWS authorization.

## Why this direction may be valuable

FleetMedic's **proposed differentiation** is an MSP-oriented evidence-to-action trail: link an incident and evidence to a specific reviewed action, test denial scenarios, and present the simulated outcome alongside the decision record. This may be useful when operators handle multiple environments and need to understand why an action was allowed or blocked.

We **do not claim FleetMedic is better than established products**. AWS DevOps Agent, PagerDuty's SRE Agent/Paige and incident.io publicly describe substantial AI incident-investigation capabilities. We have not conducted a controlled feature-by-feature comparison or a production evaluation. See [COMPETITIVE_REVIEW.md](COMPETITIVE_REVIEW.md) for sources and the limits of the comparison.

## How the current workflow fits together

```text
Local browser → local FastAPI simulator → AgentCore Runtime → Strands → Bedrock model
                      │                         advisory diagnosis only
                      ├─ deterministic proposal + demo approval
                      ├─ simulated rollback + simulated verification
                      └─ local evidence receipt (checksum, not signature)
```

The local API uses spoofable `X-Demo-Actor` headers and SQLite. It must stay on `127.0.0.1`, on a trusted computer. **There is no production authentication or proven tenant isolation.** The copied Runtime files are a partial source snapshot; this repository does not yet include a complete standalone Runtime deployment scaffold. `infra/` is only a limited infrastructure skeleton.

## Try it: full demo, no AWS account required

Cross-platform, no credentials, no spend. From the project root:

```bash
python3 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
FLEETMEDIC_DEMO_MODE=1 python serve.py
```

Open <http://127.0.0.1:8000> and run **Create incident → Run diagnosis →
Create proposal → Approve as demo approver → Execute simulation → Check
tenant B → View evidence receipt**. `POST /local-admin/reset` restarts the
walkthrough. To host it, see [DEPLOY.md](DEPLOY.md).

For the in-memory safety lab (standard library only, Python 3.10+):

```bash
python -m unittest discover -s tests -v
python scripts/safety_lab.py --repetitions 10 --output safety-lab-results.json
```

The report file is created only if it does not already exist; choose a new name for each run. All state is in memory, and no AWS calls are made. Timings are code execution timings, **not** operator time or incident resolution benchmarks. To run without writing a file:

```bash
python scripts/safety_lab.py --repetitions 1
```

## Try it: local console and real AI diagnosis (optional, needs your AWS)

The demo above already runs without AWS. This section is only for reproducing
the real model path with your own AgentCore Runtime.

**Prerequisites:** Python 3.10+, a dedicated AWS sandbox, AWS CLI credentials in a local profile, and an already deployed compatible AgentCore Runtime in the same region. Its execution role must be allowed to call the relevant Bedrock model; the caller must be authorized to invoke the Runtime. AWS calls may incur charges. This repository does not yet provide a complete independent Runtime deployment procedure.

1. In the project root, create an environment and install dependencies:

```bash
python3 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

2. Set values for **your own** AWS sandbox. Replace the placeholders locally; never commit credentials or tokens.

```bash
# macOS/Linux — Windows PowerShell: use $env:NAME = 'VALUE' instead
export AWS_PROFILE=YOUR_AWS_PROFILE
export AWS_REGION=ap-southeast-2
export FLEETMEDIC_RUNTIME_ARN=YOUR_AGENTCORE_RUNTIME_ARN
export FLEETMEDIC_DB=fleetmedic-console-demo.db
```

3. Initialize the demo database. **This deletes all simulator data in the selected database**. Check the filename first; do not point it at a database you need to keep.

```bash
python -c "import os; from engine.core import Store; Store(os.environ['FLEETMEDIC_DB']).seed()"
```

4. Start the server locally:

```bash
python serve.py            # or: uvicorn engine.api:app --host 127.0.0.1 --port 8000
```

With `FLEETMEDIC_RUNTIME_ARN` set, step 2 calls the real AgentCore Runtime and
the UI badge reads **AGENTCORE + BEDROCK**. `FLEETMEDIC_DEMO_MODE` is ignored
whenever an ARN is configured.

5. On the same computer open **http://127.0.0.1:8000**. Select **Create incident → Run diagnosis → Create proposal → Approve as demo approver → Execute simulation → Check tenant B → View evidence receipt**. Diagnosis is a real AWS model call. If it fails, the console shows an error rather than inventing an AI response; check local AWS login, Runtime ARN, region and permissions. The simulator steps can still be tested independently.
6. Stop the server with **Ctrl+C**. The database persists locally. Re-seeding it erases its simulated data.

The simulator steps can always be tested independently of AWS. See
[LOCAL_CONSOLE_GUIDE.md](LOCAL_CONSOLE_GUIDE.md) for the original Windows
notes, and [DEPLOY.md](DEPLOY.md) before exposing anything publicly — the demo
persona headers are not authentication.

## Architecture — as built

[`ARCHITECTURE_AS_BUILT.md`](ARCHITECTURE_AS_BUILT.md) shows exactly what runs
today and separates **implemented** from **proposed**. The older
`FleetMedic_Architecture.mmd` / `FleetMedic_Phase2_HLD.md` describe a *proposed*
production design (Memory, Gateway, Identity, DevOps Agent); those are not
implemented and are not claimed as working.

## Source map

| Location | Purpose |
|---|---|
| `web/index.html` | Local single-page operator console |
| `engine/api.py` | Local FastAPI routes; demo persona headers are not authentication |
| `engine/core.py` | SQLite-backed synthetic incidents, approvals, actions and verification |
| `engine/runtime_client.py` | AgentCore Runtime invocation adapter for synthetic incident objects |
| `engine/receipt.py` | Receipt generation and checksum verification |
| `FleetMedicRuntime/` | Selected Runtime source and configuration; **partial scaffold** |
| `scripts/safety_lab.py` | Repeatable in-memory safety scenarios; no AWS calls |
| `tests/` | Simulator, receipt, adapter and safety-lab unit tests |
| `infra/` | Limited CDK skeleton, not full application deployment |
| `serve.py`, `Dockerfile`, `render.yaml` | AWS-free judge demo entrypoint and hosting config |
| `engine/demo_diagnosis.py` | Labelled deterministic demo diagnosis (not a model) |
| `DEPLOY.md` | How to host and how judges run the demo |
| `AWS_VERIFICATION.md` | Real-vs-simulated boundary, and how to prove the AWS path |
| `ARCHITECTURE_AS_BUILT.md` | As-built diagram; implemented vs. proposed |
| `SECURITY.md` | Security model and known limitations |
| `scripts/verify_aws.py` | Calls the real Runtime and writes capturable evidence |
| `engine/bedrock_direct.py` | Hosted real-model path: Amazon Bedrock Converse API |
| `engine/guard.py` | Per-client + daily cap on paid model calls |
| `apprunner.yaml` | AWS App Runner config: IAM role, no stored keys |
| `infra/instance-role-policy.json` | Least-privilege policy for the real-model host |
| `LICENSE` | MIT |
| `SUBMISSION_READINESS.md` | Submission gaps and required delivery gates |

## Security and production limitations

- Demo persona headers are client-controlled; there is no authenticated judge access, durable authorization or production tenant boundary.
- SQLite and in-process locking are for a local single-user demo. Audit records are mutable and the receipt checksum does not prove authorship.
- All evidence, recovery actions and verification are synthetic. No customer AWS account is modified; the model is advisory only.
- There is **no production authentication**: `X-Demo-Actor` headers are client-controlled. The hosted demo is acceptable only because it holds synthetic data and cannot mutate anything outside its own SQLite file. Do not deploy it with real data.
- The demo-mode diagnosis is a deterministic rule engine, not a language model, and every response says so. When a real model answers, the response carries `model_called: true` and the UI badge and `/health` say so.
- The paid-call guard is in-process (per-client window + global daily ceiling). It bounds spend on a single instance; it is **not** a distributed rate limiter and cannot stop determined abuse, so keep the daily ceiling low and watch billing.
- It is not designed for public multi-tenant production use; there is no validated scale, monitoring or disaster recovery.
- AgentCore Memory, Gateway, Identity and AWS DevOps Agent are **not demonstrated integrations** here. Do not assume their use from architecture drafts.
- The copied Runtime IAM configuration has explicit denies but also broad allows that need review; no least-privilege or independent security audit is claimed.

## Submission work remaining

Secure authenticated hosting with real user accounts, server-side tenant and role authorization beyond demo persona headers, reproducible cloud infrastructure, actual measured impact, an as-built HLD and diagram, and a public demo video remain. A runnable hosted/local demo, a license, and a judge guide are now in place. Earlier architecture documents in this repository are **draft designs, not as-built claims**. See [SUBMISSION_READINESS.md](SUBMISSION_READINESS.md).

Hackathon rules: https://aws-agentic-msp.devpost.com/rules
