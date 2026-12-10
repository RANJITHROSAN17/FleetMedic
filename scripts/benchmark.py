"""Measure real, reproducible numbers for the submission — no invented metrics.

Judging gives 25% to "measurable business outcomes". Without evidence a claim is
worthless, so this produces numbers that are true by construction and clearly
scoped.

What it measures
  1. Deterministic control-plane latency: median and p90 of the workflow steps
     that run on every incident (proposal, approval, execute+verify). Real
     timings from real code, in-process.
  2. Safety lab aggregate: adversarial scenarios x repetitions, pass rate.
  3. Model latency: ONLY if AWS credentials and a model/Runtime are configured.
     Reported separately, because it depends on the network and the model.

What it does NOT measure, and the report says so
  - MTTR, mean time to resolution, operator time, or savings. There is no
    baseline run and no production traffic; claiming any of those would be
    fabricated.

Usage
    python scripts/benchmark.py                      # offline numbers only
    python scripts/benchmark.py --runs 30 --repetitions 10
    FLEETMEDIC_BEDROCK_MODEL=... python scripts/benchmark.py --with-model

Writes BENCHMARK_RESULTS.md and BENCHMARK_RESULTS.json.
"""
import argparse
import json
import os
import platform
import statistics
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.core import Denied, Store  # noqa: E402

OUT_MD = "BENCHMARK_RESULTS.md"
OUT_JSON = "BENCHMARK_RESULTS.json"


def pct(values, p):
    """Nearest-rank percentile; fine for the sample sizes here."""
    if not values:
        return None
    ordered = sorted(values)
    k = max(0, min(len(ordered) - 1, int(round((p / 100.0) * len(ordered) + 0.5)) - 1))
    return ordered[k]


def time_step(fn):
    t0 = time.perf_counter()
    result = fn()
    return (time.perf_counter() - t0) * 1000.0, result


def control_plane(runs):
    """Median/p90 of the deterministic workflow steps, over independent runs."""
    propose_ms, approve_ms, execute_ms, total_ms = [], [], [], []
    states = {}

    for _ in range(runs):
        store = Store(":memory:")
        store.seed()
        t_start = time.perf_counter()

        incident = store.trigger("tenant-a")

        ms, proposal = time_step(lambda: store.propose("tenant-a", incident, "a-operator"))
        propose_ms.append(ms)

        ms, _ = time_step(lambda: store.approve("tenant-a", proposal["proposal_id"], "a-approver"))
        approve_ms.append(ms)

        ms, outcome = time_step(lambda: store.execute("tenant-a", proposal["proposal_id"]))
        execute_ms.append(ms)

        total_ms.append((time.perf_counter() - t_start) * 1000.0)
        states[outcome["state"]] = states.get(outcome["state"], 0) + 1
        store.db.close()

    def summary(values):
        return {
            "n": len(values),
            "median_ms": round(statistics.median(values), 3),
            "p90_ms": round(pct(values, 90), 3),
            "min_ms": round(min(values), 3),
            "max_ms": round(max(values), 3),
        }

    return {
        "runs": runs,
        "propose": summary(propose_ms),
        "approve": summary(approve_ms),
        "execute_and_verify": summary(execute_ms),
        "full_workflow": summary(total_ms),
        "outcome_states": states,
    }


def safety_lab(repetitions):
    """Run the existing safety lab and aggregate its real result."""
    import importlib.util
    from pathlib import Path

    lab_path = Path(__file__).resolve().parent / "safety_lab.py"
    spec = importlib.util.spec_from_file_location("fleetmedic_safety_lab", lab_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # type: ignore[union-attr]

    t0 = time.perf_counter()
    report = module.run(repetitions)
    elapsed = (time.perf_counter() - t0) * 1000.0
    results = report["results"]
    return {
        "scenarios": len({r["scenario"] for r in results}),
        "repetitions": report["repetitions"],
        "executions": report["total"],
        "passed": report["passed"],
        "failed": report["total"] - report["passed"],
        "elapsed_ms": round(elapsed, 1),
        "scenario_names": sorted({r["scenario"] for r in results}),
    }


def model_latency(samples):
    """Real model call latency, only when configured. Fails soft."""
    model = os.getenv("FLEETMEDIC_BEDROCK_MODEL", "")
    arn = os.getenv("FLEETMEDIC_RUNTIME_ARN", "")
    if not model and not arn:
        return {"configured": False, "reason": "neither FLEETMEDIC_BEDROCK_MODEL nor FLEETMEDIC_RUNTIME_ARN set"}

    from engine.runtime_client import RuntimeErrorSafe

    incident = {
        "id": "inc-bench",
        "resource": "checkout",
        "state": "INVESTIGATING",
        "simulated": True,
        "evidence": [
            {"id": "deploy-1", "type": "deployment", "revision": "bad", "previous": "stable"},
            {"id": "health-1", "type": "health", "error_rate": 0.35},
            *[{"id": f"alert-{i:02}", "type": "alert", "resource": "checkout"} for i in range(1, 21)],
        ],
    }

    timings, tokens_in, tokens_out, errors = [], [], [], 0
    region = os.getenv("AWS_REGION", "ap-southeast-2")
    for _ in range(samples):
        t0 = time.perf_counter()
        try:
            if arn:
                from engine.runtime_client import diagnose_runtime

                out = diagnose_runtime(incident, arn, region)
            else:
                from engine.bedrock_direct import diagnose_bedrock

                out = diagnose_bedrock(incident, model_id=model, region=region)
        except RuntimeErrorSafe as exc:
            errors += 1
            print(f"  model sample failed: {exc}")
            continue
        timings.append((time.perf_counter() - t0) * 1000.0)
        usage = out.get("usage") or {}
        if usage.get("inputTokens") is not None:
            tokens_in.append(usage["inputTokens"])
            tokens_out.append(usage.get("outputTokens") or 0)

    if not timings:
        return {"configured": True, "samples": 0, "errors": errors,
                "note": "no successful model call; see errors above"}

    return {
        "configured": True,
        "path": "agentcore-runtime" if arn else "bedrock-converse",
        "model_id": model or None,
        "samples": len(timings),
        "errors": errors,
        "latency_ms": {
            "median": round(statistics.median(timings), 1),
            "p90": round(pct(timings, 90), 1),
            "min": round(min(timings), 1),
            "max": round(max(timings), 1),
        },
        "tokens": {
            "median_input": int(statistics.median(tokens_in)) if tokens_in else None,
            "median_output": int(statistics.median(tokens_out)) if tokens_out else None,
        },
    }


def write_report(data):
    cp, sl, ml = data["control_plane"], data["safety_lab"], data["model_latency"]
    lines = [
        "# FleetMedic — measured results",
        "",
        f"Generated: **{data['generated_at_utc']}**  ",
        f"Environment: Python {data['python']}, {data['platform']}  ",
        f"Commit: `{data['git_commit']}`",
        "",
        "> **Scope.** These are *control-plane* timings from real code, and an",
        "> adversarial pass rate. They are **not** MTTR, operator time, savings or ROI.",
        "> No baseline run was performed and no production traffic exists, so those",
        "> numbers cannot be honestly produced. Do not present these as MSP impact.",
        "",
        "## 1. Deterministic workflow latency",
        "",
        f"{cp['runs']} independent runs, fresh in-memory store each time, synthetic incident.",
        "",
        "| Step | Median | p90 | min | max |",
        "|---|---|---|---|---|",
    ]
    for key, label in (
        ("propose", "Create proposal (SHA-256 over exact action)"),
        ("approve", "Approve (separation-of-duties check)"),
        ("execute_and_verify", "Execute simulation + independent verification"),
        ("full_workflow", "Full workflow (incident → verified recovery)"),
    ):
        s = cp[key]
        lines.append(
            f"| {label} | {s['median_ms']:.1f} ms | {s['p90_ms']:.1f} ms | {s['min_ms']:.1f} ms | {s['max_ms']:.1f} ms |"
        )

    lines += [
        "",
        f"Outcome states across runs: `{json.dumps(cp['outcome_states'])}`",
        "",
        "## 2. Safety lab (adversarial scenarios)",
        "",
        f"- Scenarios: **{sl['scenarios']}** · repetitions per scenario: **{sl['repetitions']}**",
        f"- Executions: **{sl['executions']}** · passed: **{sl['passed']}** · failed: **{sl['failed']}**",
        f"- Total runtime: {sl['elapsed_ms']:.0f} ms",
        "",
        "Adversarial coverage: no approval, self-approval, cross-tenant attempt,",
        "expired approval, modified proposal, changed preconditions, replay.",
        "",
        "## 3. Real model latency",
        "",
    ]
    if not ml.get("configured"):
        lines += [
            "**Not measured** — no model configured for this run "
            f"(`{ml.get('reason')}`).",
            "",
            "Re-run with AWS credentials to include it:",
            "```bash",
            "export FLEETMEDIC_BEDROCK_MODEL=amazon.nova-lite-v1:0",
            "python scripts/benchmark.py --with-model",
            "```",
        ]
    elif not ml.get("samples"):
        lines += [f"No successful model call ({ml.get('errors', 0)} errors). See console output."]
    else:
        lat = ml["latency_ms"]
        lines += [
            f"Path: `{ml['path']}` · model: `{ml.get('model_id') or 'via AgentCore'}` · samples: {ml['samples']} "
            f"(errors: {ml['errors']})",
            "",
            "| Metric | Value |",
            "|---|---|",
            f"| Median latency | {lat['median']:.0f} ms |",
            f"| p90 latency | {lat['p90']:.0f} ms |",
            f"| min / max | {lat['min']:.0f} / {lat['max']:.0f} ms |",
            f"| Median input tokens | {ml['tokens']['median_input']} |",
            f"| Median output tokens | {ml['tokens']['median_output']} |",
            "",
            "Model latency varies with region, model and network. It is included as a",
            "measured observation for this configuration, not as a guarantee.",
        ]

    lines += [
        "",
        "## How to reproduce",
        "",
        "```bash",
        f"python scripts/benchmark.py --runs {cp['runs']} --repetitions {sl['repetitions']}",
        "```",
        "",
        "Every number above comes from that command on the stated commit. Re-run it",
        "for your own environment rather than trusting this file.",
        "",
    ]
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, default=str)
    print(f"\nWrote {OUT_MD} and {OUT_JSON}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs", type=int, default=20, help="workflow runs (default 20)")
    ap.add_argument("--repetitions", type=int, default=10, help="safety-lab reps per scenario")
    ap.add_argument("--with-model", action="store_true", help="also measure real model latency")
    ap.add_argument("--model-samples", type=int, default=3, help="model samples (costs money)")
    args = ap.parse_args()

    try:
        commit = os.popen("git rev-parse --short HEAD 2>/dev/null").read().strip() or "unknown"
    except Exception:
        commit = "unknown"

    print("FleetMedic benchmark")
    print("=" * 60)
    print(f"workflow runs: {args.runs}")

    cp = control_plane(args.runs)
    print(f"  full workflow median: {cp['full_workflow']['median_ms']:.1f} ms "
          f"(p90 {cp['full_workflow']['p90_ms']:.1f} ms)")

    print(f"safety lab: {args.repetitions} reps/scenario")
    try:
        sl = safety_lab(args.repetitions)
        print(f"  {sl['passed']}/{sl['executions']} passed")
    except Exception as exc:
        print(f"  safety lab unavailable in this layout: {exc}")
        sl = {"scenarios": 0, "repetitions": args.repetitions, "executions": 0,
              "passed": 0, "failed": 0, "elapsed_ms": 0.0}

    ml = {"configured": False, "reason": "not requested"}
    if args.with_model:
        print(f"model latency: {args.model_samples} samples (costs money)")
        ml = model_latency(args.model_samples)
        if ml.get("samples"):
            print(f"  median {ml['latency_ms']['median']} ms over {ml['samples']} calls")

    data = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "git_commit": commit,
        "control_plane": cp,
        "safety_lab": sl,
        "model_latency": ml,
    }
    write_report(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
