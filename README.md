# FleetMedic

**Evidence-backed incident response for managed service providers.**

AWS MSP AI Hackathon · **Track 1: Run Your MSP Better** · [MIT licensed](LICENSE)

FleetMedic takes an MSP operator from a noisy incident to a reviewed recovery
action **with the evidence trail intact**. Amazon Bedrock diagnoses the incident;
a deterministic control plane decides whether any action is allowed, who must
approve it, and proves what happened afterwards.

AI advises. It never approves or executes.

> **Not sure which file to read?** Several files have similar names because the
> project documents both what was built and what was proposed. See
> **[REPOSITORY_MAP.md](REPOSITORY_MAP.md)** for a one-table answer.

---

## Try it in 30 seconds — no install, no AWS

**[▶ Open the workflow simulation](https://ranjithrosan17.github.io/FleetMedic/simulation.html)**

Press **Run all**, then the red buttons. Each refusal explains itself
(self-approval, replay, tampering, cross-tenant, expiry). The SHA-256 digests are
computed in your browser and match the Python server exactly.

Or use the **[download & run hub](https://ranjithrosan17.github.io/FleetMedic/)**
for the same instructions as copy-paste commands.

---

## The problem

An MSP runs incidents for many customers at once. During an incident the operator
must answer three questions quickly:

1. **What happened?** — which evidence actually explains the alert burst.
2. **What are we about to do?** — one specific action, not a vague suggestion.
3. **Who approved it, and did it work?** — a record that survives the incident.

An LLM summarising an alert answers only the first. The expensive failures in
multi-tenant operations come from the other two: an **unreviewed action**, or an
action taken **across a customer boundary**.

## What FleetMedic does

| Step | What happens | Why it matters |
|---|---|---|
| 1. **Incident** | A faulty release, a health signal and 20 alerts are seeded for a synthetic tenant | Realistic starting point, zero customer data |
| 2. **Diagnosis** | **Amazon Bedrock** returns an advisory diagnosis citing evidence IDs and stating uncertainty | AI reasoning, but it *cannot* approve or execute |
| 3. **Proposal** | The exact action and target are hashed into a SHA-256 digest | The approved thing cannot be silently swapped |
| 4. **Approval** | A **different persona** must approve; self-approval is refused | Separation of duties, enforced in code |
| 5. **Execution** | Digest re-checked, 300-second expiry, preconditions, replay guard | Every refusal path is tested |
| 6. **Verification** | An independent deterministic check confirms recovery | Not the model grading its own work |
| 7. **Receipt** | Evidence, proposal, approval, events and checksum exported | An audit trail you can hand to a customer |

A second synthetic tenant is checked throughout to demonstrate that cross-tenant
access is refused.

## Real vs. simulated — read this before scoring

Being precise here matters more than claiming more.

| Component | Status |
|---|---|
| **Amazon Bedrock diagnosis** | **Real model call** via the Converse API (`engine/bedrock_direct.py`) |
| **Amazon Bedrock AgentCore + Strands** | **Real call path** (`engine/runtime.py`, `engine/agents.py`), used when a Runtime ARN is configured |
| Incident evidence, alerts, telemetry | Synthetic |
| Rollback and verification | **Simulated** — no customer AWS resource is read or changed |
| Approval and tenant separation | Enforced in code, but on **demo persona headers**, not real authentication |
| Receipt SHA-256 | Integrity checksum, **not** a signature |

Every diagnosis response carries `model_called: true/false`, and both `/health`
and the console badge state which path answered. A rule-based answer is always
labelled as such and never presented as model output.

---

## How to run it

Two modes, both in this repo. Same workflow; only the diagnosis source differs.

**If a command below says "not recognized" or "No such file or directory"**, you
are probably running an older download. Check before anything else:

```
python scripts/check_build.py
```

It reports which files are present, which are missing, and links the current
download. A downloaded ZIP never updates itself.

**If you want to check the project's own claims**, it ships the tooling it uses
on itself:

```
python scripts/check_docs.py      # every count, limit and link matches the code
python scripts/check_aws_setup.py # what is still missing before real mode
```

> Unzip to a **new** folder. GitHub's ZIP contains a folder inside a folder
> (`FleetMedic-main\FleetMedic-main`), so `cd` twice, and confirm with
> `dir serve.py`.

### Scenario A — Demo mode (no AWS account, ~2 minutes)

```bash
git clone https://github.com/RANJITHROSAN17/FleetMedic.git
cd FleetMedic
./run-demo.sh          # macOS / Linux
```

```bat
.\run-demo.cmd           REM Windows (cmd or PowerShell)
```

If you prefer PowerShell, relax the policy for **that window only** first — it
reverts when you close the window and never touches the machine-wide setting:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\run-demo.ps1
```

Both Windows routes are verified working on Windows 11 / Python 3.15.2. A
successful start prints:

```
Python 3.15.2 via 'py'
Creating .venv ...
Installing dependencies (a few seconds) ...
Seeding synthetic tenants into .demo-state.db ...
===================================================================
 FleetMedic demo running:  http://127.0.0.1:8000
===================================================================
```

Then open `http://127.0.0.1:8000` and check the badge reads `DEMO MODE — RULES`
with `model_called: false` — that is the labelled rule engine, not a model call.
If instead you see `cannot be loaded. The file ... is not digitally signed`,
you skipped the `Set-ExecutionPolicy` line above; use `.\run-demo.cmd` or add it.

Or manually:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
FLEETMEDIC_DEMO_MODE=1 python serve.py
```

Open **http://127.0.0.1:8000** and click: **Create incident → Run diagnosis →
Create proposal → Approve as demo approver → Execute simulation → Check tenant B
→ View evidence receipt**.

**Expect:** badge reads `DEMO MODE — RULES`; the diagnosis shows
`model_called: false` because it is labelled deterministic rules, not a model.

### Scenario B — Real Amazon Bedrock (needs your AWS, ~5 minutes)

**Not sure where the values below come from?** Run the setup check first — it
inspects your machine and tells you exactly what is missing and where to click:

```bash
python scripts/check_aws_setup.py            # check only, no cost
python scripts/check_aws_setup.py --probe    # also send one ~1 cent request
```

Or `.\run-real.cmd --check` / `./run-real.sh --check`. Full walkthrough, including
how to get access keys and enable the model: **[AWS_SETUP.md](AWS_SETUP.md)**.

Requires Bedrock **model access enabled** for the model in your region, and
credentials allowed to call `bedrock:InvokeModel`.

```bash
export AWS_PROFILE=your-profile
export AWS_REGION=ap-southeast-2
export FLEETMEDIC_BEDROCK_MODEL=amazon.nova-lite-v1:0
./run-real.sh           # checks your identity and probes the model first
```

Or point at a deployed AgentCore Runtime instead:

```bash
export FLEETMEDIC_RUNTIME_ARN=arn:aws:bedrock-agentcore:REGION:ACCOUNT:runtime/NAME
./run-real.sh
```

**Expect:** badge reads `LIVE — AMAZON BEDROCK`, and
`curl -s http://127.0.0.1:8000/health` returns `"diagnosis_mode":"bedrock"`.

If Bedrock is unreachable the app **fails closed** with a `503` and a safe
message — it never substitutes fabricated model output.

Diagnosis precedence: `FLEETMEDIC_RUNTIME_ARN` → `FLEETMEDIC_BEDROCK_MODEL` →
labelled demo rules.

### Hosting it for judges

```bash
./scripts/deploy_aws.sh --dry-run   # prints every action, creates nothing
./scripts/deploy_aws.sh             # App Runner + Bedrock-only IAM role
```

Creates a least-privilege role (Allow on one model ARN, explicit Deny on
`s3/ec2/iam/organizations`), builds the image, deploys, then **verifies
`/health`** reports `bedrock`. `--teardown` removes the service to stop billing.
Alternatives: [`Dockerfile`](Dockerfile), [`render.yaml`](render.yaml),
[`apprunner.yaml`](apprunner.yaml). Full guide: [DEPLOY.md](DEPLOY.md).

Paid model calls are capped per client and per day (`engine/guard.py`).

---

## Test it and try to break it

These must be **refused**. If any succeeds, that is a bug:

| Attempt | Expected |
|---|---|
| Execute before approving | `403` |
| Approve your own proposal | `403` — separation of duties |
| Read tenant A's incident as tenant B | `403` |
| Reuse an approval after execution | `403` |
| Execute after the 300s approval expires | `403` |
| Modify the approved proposal's target | `403` — digest mismatch |
| Reuse an incident ID after a reset | `409` with instructions |

```bash
pip install -r requirements-dev.txt          # test tooling (real httpx, not httpx2)
python -m unittest discover -s tests -v     # 116 tests, no AWS
python scripts/safety_lab.py --repetitions 10 --output safety-lab.json
python scripts/benchmark.py                 # writes BENCHMARK_RESULTS.md
python scripts/demo_vs_real.py              # demo vs real, side by side
python scripts/verify_aws.py                # real call → REAL_AWS_EVIDENCE.md
```

---

## Measured results — and what they are not

From [`BENCHMARK_RESULTS.md`](BENCHMARK_RESULTS.md), reproducible with
`python scripts/benchmark.py`:

| Metric | Value |
|---|---|
| Full workflow (incident → verified recovery), median | **0.3 ms** (p90 0.4 ms), 20 runs |
| Safety lab, adversarial scenarios | **80/80** passed (8 scenarios × 10 reps) |
| Real model latency | measured only when AWS is configured; see the report |

**These are control-plane timings and a pass rate — not MTTR, operator time,
savings or ROI.** No production baseline exists, so no impact figure is claimed.

### Demo mode vs. real AWS — observed, side by side

From [`DEMO_VS_REAL.md`](DEMO_VS_REAL.md), produced by running the **same FastAPI
app twice** with `python scripts/demo_vs_real.py` and recording what it returned:

| Observable | Demo mode | Real path |
|---|---|---|
| `/health` → `diagnosis_mode` | `demo-rules` | `bedrock` |
| `model_called` | **false** — a labelled rule engine reasoned | **true** — Amazon Bedrock reasoned |
| Diagnosis HTTP status | `200` | `200` with credentials; `503` without — **never a silent fallback** |
| AWS account / cost | none | model tokens, reported in `usage` |
| Self-approval refused | `403` | `403` — identical code path |
| Can the AI approve or execute? | **no** | **no** |

The last two rows are the point: swapping the reasoning engine changes *who
explains the evidence*, never *who is allowed to act*. Demo mode is the
judge-runnable, zero-cost path; the real path is what proves the AWS AI is
genuinely called. Run the script yourself to regenerate both columns.

## Judgment calls made deliberately

- **The model is advisory, not autonomous.** A confident wrong answer cannot execute anything.
- **The receipt is a checksum, not a signature.** It detects accidental divergence; it proves no authorship. Saying otherwise would be dishonest.
- **No MTTR claim.** One simulated run took ~74s, which is not a benchmark.
- **Not compared feature-by-feature with commercial products.** [COMPETITIVE_REVIEW.md](COMPETITIVE_REVIEW.md) lists what AWS DevOps Agent, PagerDuty and incident.io publicly offer, and states the limits of that comparison.

---

## Architecture — as built

[`ARCHITECTURE_AS_BUILT.md`](ARCHITECTURE_AS_BUILT.md) shows what actually runs
and separates **implemented** from **proposed**. Start there.

```text
Browser → FastAPI (engine/api.py) → diagnosis resolution:
                                    1. AgentCore Runtime  (Strands + Bedrock)
                                    2. Bedrock Converse   (direct)
                                    3. labelled demo rules
         → deterministic control plane (engine/core.py, SQLite)
             proposal digest · separation of duties · expiry
             preconditions · replay guard · verification
         → receipt (engine/receipt.py, SHA-256 checksum)
```

`ARCHITECTURE_DIAGRAM.mmd` and `DESIGN_PROPOSED.md` describe a
**proposed** production design (Memory, Gateway, Identity, DevOps Agent). Those
are **not implemented** and are not claimed as working.

## Repository map

| Path | Purpose |
|---|---|
| `web/index.html` | Operator console (single page, no framework) |
| `simulation.html` | Browser explainer of the workflow; digest-parity tested |
| `architecture.html` | Animated request flow: where Bedrock/AgentCore is called and what each stage contributes; flow tested in CI |
| `engine/api.py` | FastAPI routes; demo persona headers are **not** authentication |
| `engine/core.py` | Incident, proposal, approval, execution, verification state machine |
| `engine/bedrock_direct.py` | Real Amazon Bedrock Converse diagnosis |
| `engine/runtime_client.py` | AgentCore Runtime invocation adapter |
| `engine/agents.py`, `engine/runtime.py` | Strands agent + AgentCore Runtime entrypoint |
| `engine/receipt.py` | Receipt generation and checksum verification |
| `engine/guard.py` | Per-client and daily cap on paid model calls |
| `engine/demo_diagnosis.py` | Labelled rule engine used only in demo mode |
| `serve.py` | Hosted entrypoint: seeds data, binds `0.0.0.0`, honours `$PORT` |
| `.\run-demo.cmd` / `.\run-real.cmd` | One-command launchers (Windows; no policy change needed) |
| `run-demo.sh` / `run-real.sh` / `run-demo.ps1` | One-command launchers (macOS, Linux, PowerShell) |
| `scripts/deploy_aws.sh` | One-command App Runner deploy, plus `--teardown` |
| `scripts/check_aws_setup.py` | Diagnoses missing AWS setup, with per-item guidance |
| `AWS_SETUP.md` | Where credentials, region and model ID come from |
| `scripts/verify_aws.py` | Real call → `REAL_AWS_EVIDENCE.md` |
| `scripts/benchmark.py`, `scripts/safety_lab.py` | Measured results, adversarial scenarios |
| `scripts/demo_vs_real.py`, `DEMO_VS_REAL.md` | Demo mode and real AWS compared from live runs |
| `scripts/capture_demo.py`, `scripts/render_demo_video.py` | Records API responses and renders the demo video from them |
| `tests/` | 116 tests, AWS-free; plus browser-JS parity harnesses |
| `Dockerfile`, `apprunner.yaml`, `render.yaml` | Hosting configurations |
| `FleetMedicRuntime/` | Selected Runtime source; **partial scaffold** |
| `infra/` | Limited CDK skeleton and least-privilege role policy |
| [`SUBMISSION.md`](SUBMISSION.md) | Paste-ready submission text |
| [`VIDEO_SCRIPT.md`](VIDEO_SCRIPT.md) | Shot-by-shot demo script |
| [`SECURITY.md`](SECURITY.md) | Safety model and known limitations |

## Limitations — stated up front

- **No authentication.** `X-Demo-Actor` is a client-controlled header. There are no accounts, sessions or roles.
- **No verified tenant isolation.** Separation is enforced in simulator data, not against a verified identity.
- **Shared demo state.** All visitors share one SQLite database; a reset affects everyone.
- **In-process cost guard.** Real per-instance cap, not a distributed rate limiter.
- **Simulated recovery.** No customer AWS resource is read or written; telemetry is synthetic.
- **Not production-ready.** No validated scale, monitoring, disaster recovery or security audit.

Publish this only with synthetic data. `SECURITY.md` lists these deliberately so
they are not mistaken for defects.

## Not implemented — do not assume

Cognito/SSO identity, server-side RBAC, DynamoDB multi-tenancy, AgentCore Memory,
Gateway and Identity, AWS DevOps Agent / Security Agent / FinOps Agent,
CloudWatch tracing and alarms, load testing, and real customer remediation.

---

Hackathon rules: <https://aws-agentic-msp.devpost.com/rules> ·
MIT licence: [`LICENSE`](LICENSE)
