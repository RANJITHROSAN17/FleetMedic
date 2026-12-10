# Real AWS vs. demo — what judges actually check

Short answer: **you need both, and they satisfy different rules.**

| Rule (from the official terms) | What satisfies it |
|---|---|
| "must demonstrate the use of an AWS AI Service at runtime in your code — imported and actually called" | **Real AWS.** A judge must be able to see Amazon Bedrock / AgentCore / Strands genuinely invoked. A demo that only runs a rule engine does **not** satisfy this. |
| "Access must be provided ... by providing a link to a website, functioning demo, or a test build" | **A working build judges can reach.** The hosted demo satisfies this. |
| "Judges are not required to test the Project" | The **video** carries most of the weight in practice. |

A demo alone is not enough — the Judging Criteria award 25% to *Technological
Implementation*, explicitly asking whether the AWS AI service is "a working,
essential part of the solution rather than a surface-level add-on." If a judge
only ever sees the rule engine, your strongest AWS-credit claims are
unsupported. Conversely, requiring judges to hold AWS credentials for *your*
runtime would fail the "accessible to judges" rule. So:

- **Hosted demo (offline, AWS-free)** → satisfies judge accessibility. Every
  response is labelled `DEMO RULE ENGINE` so it can never be mistaken for the model.
- **Real AWS verification** → satisfies "actually called at runtime", and gives
  you the footage and evidence for the video.
- The UI badge and `/health` always state which path is live, so the two can
  never be confused.

---

## What is real and what is simulated

Be this precise on camera and in the submission text. Judges reward accuracy
and punish overclaiming.

| Component | Status |
|---|---|
| Amazon Bedrock AgentCore Runtime invocation | **Real** (when `FLEETMEDIC_RUNTIME_ARN` is set) |
| Strands Agents `Agent` + `BedrockModel` | **Real** — `engine/agents.py`, `FleetMedicRuntime/app/agent/main.py` |
| Amazon Bedrock model inference (e.g. Nova Lite) | **Real** |
| Diagnosis content | **Real model output**, advisory only |
| Incident evidence, alerts, telemetry | Simulated / synthetic |
| Rollback, verification | Simulated — changes no customer resources |
| Approval and tenant isolation | Enforced in code, but on **demo persona headers**, not real auth |
| Receipt SHA-256 | Integrity checksum, **not** a signature |

The only AWS call in the whole system is `InvokeAgentRuntime` on **your own
diagnosis runtime**. Nothing is remediated, and no customer account is touched.
That is the honest "one crossing into AWS" claim in the architecture diagram.

---

## Producing real-AWS evidence (do this before the video)

```bash
export AWS_PROFILE=your-profile            # or standard AWS_* env vars
export AWS_REGION=ap-southeast-2
export FLEETMEDIC_RUNTIME_ARN=arn:aws:bedrock-agentcore:...

python scripts/verify_aws.py --dry-run     # wiring check, makes no AWS call
python scripts/verify_aws.py               # real AgentCore + Bedrock diagnosis
```

On success it writes:

- `REAL_AWS_EVIDENCE.md` — human-readable proof: model output verbatim, latency,
  the denied self-approval, the recovery state, tenant-B isolation, receipt
  checksum validity, plus an explicit "what this does not prove" section.
- `REAL_AWS_EVIDENCE.json` — the same, machine-readable, for the submission text.

Safety properties, deliberately built in:

- **Fails loudly**, exits non-zero, and writes **no** evidence file if the call
  fails. It never substitutes a fabricated diagnosis.
- Redacts the account ID and truncates the ARN; writes no credentials.
- Read-only toward customer infrastructure.

Commit `REAL_AWS_EVIDENCE.md` after a successful run. It is the single most
persuasive artifact for the "AWS service actually called" rule, and it is dated.

> Note: the file is **not** in the repo yet because the real call has to be made
> from an environment with your AWS credentials — a sandbox without AWS access
> cannot produce it. Do not commit a placeholder or a dry-run file.

---

## Video footage that answers "show internal accounts and upstream/downstream"

The rules ask for footage showing "internal accounts including all
upstream/downstream environments". Plan these shots:

1. **AWS console** → Bedrock **AgentCore Runtime** page showing the deployed
   runtime (blur the account ID if you prefer).
2. **CloudWatch** log line from the runtime for the same timestamp as the demo,
   tying the visible diagnosis to a real invocation.
3. Terminal running `python scripts/verify_aws.py`, showing the real diagnosis
   and the `REAL_AWS_EVIDENCE.md` result.
4. The hosted demo URL, showing the badge read `AGENTCORE + BEDROCK` when the
   runtime is configured — clearly distinct from `DEMO MODE — RULES`.
5. The safety lab: `python scripts/safety_lab.py --repetitions 10`.

Keep to ~3 minutes; judges are not required to watch beyond that.
