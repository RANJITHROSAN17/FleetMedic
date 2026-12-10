# Demo mode vs. real AWS — observed results

Generated: **2026-12-10T06:29:21.583536+00:00**  
Environment: Python 3.11.2, Linux-6.1.158+-x86_64-with-glibc2.36  
Produced by `python scripts/demo_vs_real.py`.

> Every value below was read from a live run of the real FastAPI app on
> this machine. Nothing is asserted, estimated or copied from a plan.
> Where the real path could not run, this report says so instead of
> showing invented output.

---

## 1. Which path was active

| Signal | Demo mode | Real path |
|---|---|---|
| `/health` → `diagnosis_mode` | `demo-rules` | `bedrock` |
| `/health` → `mode` | `SIMULATED` | `SIMULATED` |
| launched with | `{'FLEETMEDIC_DEMO_MODE': '1'}` | `{'FLEETMEDIC_BEDROCK_MODEL': 'amazon.nova-lite-v1:0', 'AWS_REGION': 'ap-southeast-2'}` |

## 2. The diagnosis call

| Observable | Demo mode | Real path |
|---|---|---|
| HTTP status | `200` | `503` |
| `model_called` | `False` | — |
| `model_id` | — | — |
| `usage` | — | — |
| latency | `4.7 ms` | `117.8 ms` |

**Demo-mode diagnosis (verbatim, truncated):**

```
A deployment to revision 'bad' is the most recent change before the alert burst (previous revision 'stable'). The health signal reports an error rate of 35%, which is above the 10% attention threshold used by this rule. 20 alert records reference the same resource, which is consistent with a single underlying fault rather than 20 independent incidents. Suggested direction: restoring the previously observed stable revision is the least-surprising candidate action. This is advisory only — it must be proposed, approved by a separate persona and executed as a simulation by the operator.
```

**The real path did not run in this environment.**

Observed: HTTP `503` — Amazon Bedrock diagnosis is temporarily unavailable; check server logs and IAM permissions

This is the designed behaviour, not a failure of the demo: when a model
is configured but cannot be reached, the app **fails closed** and returns
an error. It does not quietly substitute the rule engine and present the
result as a model diagnosis. Run this script on a machine with AWS
credentials to populate the real column:

```bash
export AWS_REGION=ap-southeast-2
export FLEETMEDIC_BEDROCK_MODEL=amazon.nova-lite-v1:0
# plus credentials, e.g. AWS_PROFILE=your-profile
python scripts/demo_vs_real.py
```

## 3. Safety controls — identical on both paths

These must not depend on which diagnosis path ran. Same code, same result.

| Check | Demo mode | Real path |
|---|---|---|
| propose | `200` | not reached* |
| self-approval refused | `403` | not reached* |
| separate approver accepted | `200` | not reached* |
| execute after approval | `200` | not reached* |

`not reached` means no proposal could be created because the diagnosis
itself returned an error. The controls are the same code on both paths —
see `tests/test_core.py`, which exercises them without a model at all.

Outcome state observed: `{"state": "RESOLVED"}`
Receipt checksum: `16224c7a6c74173a6a78ab7023fc6b99cd91fe953ca5f849e93781f9adb678c8` (valid: `True`)

The receipt states its own limits: `['synthetic data', 'demo actors are not authenticated', 'checksum is not a digital signature']`

## 4. What each path is for

| | Demo mode | Real path |
|---|---|---|
| AWS account needed | No | Yes |
| Cost per diagnosis | None | Model tokens (see `usage` above) |
| What reasons | Labelled rule engine | Amazon Bedrock / AgentCore model |
| Can approve or execute | No | No — the model is advisory on both paths |
| Purpose | Judge-runnable, offline, zero cost | Proves the AWS AI is genuinely called |

## 5. Reproduce

```bash
python scripts/demo_vs_real.py            # demo always; real if creds exist
python scripts/demo_vs_real.py --attempt-real   # fail loudly without creds
```

Scope note: latencies are single-shot wall-clock on this machine, not a
benchmark. No MTTR, savings or operator-time figures are claimed anywhere —
no production traffic exists to support them.
