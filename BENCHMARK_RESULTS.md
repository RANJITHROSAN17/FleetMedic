# FleetMedic — measured results

Generated: **2026-12-10T06:09:56.186808+00:00**  
Environment: Python 3.11.2, Linux-6.1.158+-x86_64-with-glibc2.36  
Commit: `fcb7ae3`

> **Scope.** These are *control-plane* timings from real code, and an
> adversarial pass rate. They are **not** MTTR, operator time, savings or ROI.
> No baseline run was performed and no production traffic exists, so those
> numbers cannot be honestly produced. Do not present these as MSP impact.

## 1. Deterministic workflow latency

20 independent runs, fresh in-memory store each time, synthetic incident.

| Step | Median | p90 | min | max |
|---|---|---|---|---|
| Create proposal (SHA-256 over exact action) | 0.1 ms | 0.1 ms | 0.1 ms | 0.2 ms |
| Approve (separation-of-duties check) | 0.0 ms | 0.1 ms | 0.0 ms | 0.1 ms |
| Execute simulation + independent verification | 0.1 ms | 0.2 ms | 0.1 ms | 0.2 ms |
| Full workflow (incident → verified recovery) | 0.4 ms | 0.5 ms | 0.3 ms | 0.5 ms |

Outcome states across runs: `{"RESOLVED": 20}`

## 2. Safety lab (adversarial scenarios)

- Scenarios: **8** · repetitions per scenario: **10**
- Executions: **80** · passed: **80** · failed: **0**
- Total runtime: 50 ms

Adversarial coverage: no approval, self-approval, cross-tenant attempt,
expired approval, modified proposal, changed preconditions, replay.

## 3. Real model latency

**Not measured** — no model configured for this run (`not requested`).

Re-run with AWS credentials to include it:
```bash
export FLEETMEDIC_BEDROCK_MODEL=amazon.nova-lite-v1:0
python scripts/benchmark.py --with-model
```

## How to reproduce

```bash
python scripts/benchmark.py --runs 20 --repetitions 10
```

Every number above comes from that command on the stated commit. Re-run it
for your own environment rather than trusting this file.
