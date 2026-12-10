# FleetMedic

### Evidence-backed incident response for managed service providers

**AWS MSP AI Hackathon · Track 1: Run Your MSP Better**  
**Status: runnable demo · [MIT licensed](LICENSE)**

FleetMedic explores how an MSP operator can move from a noisy incident to a reviewed recovery action while preserving an evidence trail. Its current implementation combines a real AWS AI diagnosis with a **synthetic**, deterministic recovery workflow. It does not change customer AWS resources.

> ### Judges: start here
>
> **The repo is testable two ways and both are verified: (A) a demo with no AWS
account, and (B) a real Amazon Bedrock model you run against your own AWS.**
Jump to [Test it two ways](#test-it-two-ways--both-supported-both-verified).
>
> - **Download & run hub:** <https://ranjithrosan17.github.io/FleetMedic/> — both scenarios, copy-paste commands, one-click ZIP download.
> - **No-install workflow simulation:** <https://ranjithrosan17.github.io/FleetMedic/simulation.html> — watch every stage, including the denial paths (self-approval, replay, tampering, cross-tenant, expiry). Its SHA-256 digests match the server exactly; it is an explainer and makes no model call.
> - **One command per scenario:** `./run-demo.sh` (or `run-demo.ps1` on Windows) for the AWS-free demo;
>   `./run-real.sh` for a real Amazon Bedrock model. Both are in the repo root.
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

## Test it two ways — both supported, both verified

FleetMedic runs in **two modes**. They share the entire workflow; they differ only
in **who answers the diagnosis**.

| | Scenario A — **Demo** | Scenario B — **Real AWS** |
|---|---|---|
| Diagnosis source | Deterministic rules (labelled simulated) | **Real Amazon Bedrock** model |
| AWS account needed | No | Yes (yours) |
| Credentials needed | None | Your AWS profile / IAM role |
| Cost | Zero | Cents per call (capped) |
| `/health` shows | `"diagnosis_mode":"demo-rules"` | `"bedrock"` or `"agentcore"` |
| Console badge | `DEMO MODE — RULES` | `LIVE — AMAZON BEDROCK` / `AGENTCORE + BEDROCK` |
| Response field | `model_called: false` | `model_called: true` |

Everything else — evidence, proposal, approval, separation of duties, tenant
isolation, execution, verification, receipt — behaves identically and is
**simulated in both modes**. No customer AWS resource is ever touched.

---

### Scenario A — Demo mode (no AWS account)

**Requires:** Python 3.10+ only.

```bash
git clone https://github.com/RANJITHROSAN17/FleetMedic.git
cd FleetMedic
python3 -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
FLEETMEDIC_DEMO_MODE=1 python serve.py
```

**Windows (PowerShell)** — same, with:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:FLEETMEDIC_DEMO_MODE = "1"
python serve.py
```

1. Open <http://127.0.0.1:8000>. The badge must read **DEMO MODE — RULES**.
2. **Create incident** → **Run diagnosis** → **Create proposal** →
   **Approve as demo approver** → **Execute simulation** → **Check tenant B** →
   **View evidence receipt**.
3. Confirm `curl http://127.0.0.1:8000/health` returns `"diagnosis_mode":"demo-rules"`.

**Expected result:** diagnosis is labelled
`DEMO RULE ENGINE (no model call, no AWS)`, `model_called` is `false`, the
incident reaches `RESOLVED`, tenant B stays healthy, and the receipt checksum
verifies.

Negatives to try (all must be refused):

| Attempt | Expected |
|---|---|
| Execute before approving | `403` |
| Approve your own proposal | `403` (separation of duties) |
| Read tenant A's incident as tenant B | `403` |
| Reset the demo, then reuse the old incident ID | `409` with instructions |

Reset at any time: `curl -X POST http://127.0.0.1:8000/local-admin/reset`

---

### Scenario B — Real AWS (real Bedrock model, two options)

Pick **one** of these. Both are real model calls; neither changes any customer
infrastructure.

#### B1 — Direct Amazon Bedrock (simplest real path)

**Requires:** an AWS account with **Amazon Bedrock model access enabled** for the
model you choose (e.g. `amazon.nova-lite-v1:0`) in your region, and credentials
that allow `bedrock:InvokeModel`.

```bash
# 1. same environment as Scenario A
source .venv/bin/activate

# 2. point at a model and a region where it is enabled
export AWS_REGION=ap-southeast-2
export FLEETMEDIC_BEDROCK_MODEL=amazon.nova-lite-v1:0

# 3. authenticate (either a named profile, or standard env keys)
export AWS_PROFILE=your-profile
# or: export AWS_ACCESS_KEY_ID=... AWS_SECRET_ACCESS_KEY=...

# 4. confirm the identity you will bill
aws sts get-caller-identity

# 5. run
FLEETMEDIC_DEMO_MODE=1 python serve.py
```

**Verify it took effect:**

```bash
curl http://127.0.0.1:8000/health
```

Expect `"diagnosis_mode":"bedrock"` plus a `model_budget` block. In the console the
badge reads **LIVE — AMAZON BEDROCK**, and the diagnosis response shows
`model_called: true`, the `model_id`, and token `usage`.

If it returns **`503`** with *"Amazon Bedrock diagnosis is temporarily
unavailable"*, the model is not enabled in that region, or the credentials lack
`bedrock:InvokeModel`. The app fails closed and **never** substitutes fake model
output — fix access rather than expecting text.

#### B2 — Deployed Bedrock AgentCore Runtime (Strands agent)

Use this if you already deployed the agent in `FleetMedicRuntime/`.

```bash
export AWS_REGION=ap-southeast-2
export AWS_PROFILE=your-profile
export FLEETMEDIC_RUNTIME_ARN=arn:aws:bedrock-agentcore:REGION:ACCOUNT:runtime/NAME
FLEETMEDIC_DEMO_MODE=1 python serve.py
```

`/health` shows `"diagnosis_mode":"agentcore"`; the badge reads
**AGENTCORE + BEDROCK**. A configured Runtime ARN always takes precedence over
`FLEETMEDIC_BEDROCK_MODEL` and over demo mode.

> Installing the agent dependencies is only needed to *run* the agent itself:
> `pip install -r requirements-agent.txt`.

---

### Scenario B — capture proof (recommended for the submission)

Once B1 or B2 works, record evidence you can show judges:

```bash
pip install -r requirements.txt
export FLEETMEDIC_RUNTIME_ARN=...   # B2 only; B1 uses FLEETMEDIC_BEDROCK_MODEL
python scripts/verify_aws.py --dry-run   # wiring check, no AWS call
python scripts/verify_aws.py             # real call + full workflow
```

This writes `REAL_AWS_EVIDENCE.md` and `REAL_AWS_EVIDENCE.json`: the model output
verbatim, latency, the denied self-approval, the recovery state, tenant-B
isolation and receipt validity. It **exits non-zero and writes nothing** if the
call fails, so the file only exists when a real call succeeded. See
[AWS_VERIFICATION.md](AWS_VERIFICATION.md).

---

### Safety lab and tests (no AWS)

```bash
python -m unittest discover -s tests -v                      # 41 tests
python scripts/safety_lab.py --repetitions 10 --output safety-lab.json
```

`pip install -r requirements-dev.txt` first if the HTTP test client is missing.
All state is in memory and no AWS calls are made. Timings are code execution
timings, **not** operator time or resolution benchmarks. CI runs both on every
push (see `.github/workflows/ci.yml`).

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
| `engine/bedrock_direct.py` | **Real** Amazon Bedrock (Converse API) diagnosis — Scenario B1 |
| `engine/demo_diagnosis.py` | Labelled rule engine used only in demo mode — Scenario A |
| `engine/guard.py` | Per-client + daily cap on paid model calls |
| `serve.py` | Hosted entrypoint: seeds synthetic data, binds 0.0.0.0, honours `$PORT` |
| `run-demo.sh` / `run-demo.ps1` | One-command Scenario A bootstrap (no AWS) |
| `run-real.sh` | One-command Scenario B bootstrap, with AWS preflight checks |
| `scripts/verify_aws.py` | Real call + writes `REAL_AWS_EVIDENCE.md` (AgentCore **or** direct Bedrock) |
| `scripts/deploy_aws.sh` | One-command App Runner deploy with a Bedrock-only IAM role, plus `--teardown` |
| `VIDEO_SCRIPT.md` | Shot-by-shot demo script incl. the AWS-console footage the rules require |
| `SUBMISSION.md` | Paste-ready Devpost text: description, testing instructions, criteria map |
| `scripts/benchmark.py` | Real measured numbers → `BENCHMARK_RESULTS.md` |
| `BENCHMARK_RESULTS.md` | Control-plane timings and 80/80 adversarial pass rate |
| `simulation.html` | Browser explainer of the workflow; digests parity-tested against Python |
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
