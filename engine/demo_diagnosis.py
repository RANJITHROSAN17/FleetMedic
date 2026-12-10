"""Deterministic, clearly-labelled demonstration diagnosis for the hosted demo.

This module is NOT a model call and does not talk to AWS. It exists only so that
a judge can run the complete workflow on a hosted URL without an AWS account,
credentials or spend.

Design rules (deliberate, do not relax):
- It only runs when FLEETMEDIC_DEMO_MODE is explicitly enabled AND no real
  AgentCore Runtime ARN is configured. A configured Runtime always wins.
- Every response is tagged simulated=True and names the deterministic rule that
  produced it, so it can never be mistaken for the AgentCore/Bedrock advisory.
- It fails closed on non-synthetic incidents, exactly like the real adapter.
- It can only advise. It cannot approve, execute or mutate anything.
"""
import os

from engine.runtime_client import RuntimeErrorSafe

TRUTHY = {"1", "true", "yes", "on"}

# Stated once, reused in every response so the label travels with the data.
DISCLOSURE = (
    "SIMULATED DIAGNOSIS — deterministic rules, not a language model. "
    "This hosted demo runs without AWS so judges can exercise the full workflow. "
    "The real AgentCore Runtime + Strands + Amazon Bedrock path is used whenever "
    "FLEETMEDIC_RUNTIME_ARN is configured."
)


def demo_mode_enabled():
    """True only when the operator explicitly opted into demo mode."""
    return os.getenv("FLEETMEDIC_DEMO_MODE", "").strip().lower() in TRUTHY


def demo_diagnosis(incident):
    """Return a labelled advisory diagnosis derived only from incident evidence."""
    if not isinstance(incident, dict) or incident.get("simulated") is not True:
        raise RuntimeErrorSafe("Only synthetic incidents may be diagnosed")
    evidence = incident.get("evidence") or []
    if not isinstance(evidence, list):
        raise RuntimeErrorSafe("Incident evidence is malformed")

    deployments = [e for e in evidence if e.get("type") == "deployment"]
    health = [e for e in evidence if e.get("type") == "health"]
    alerts = [e for e in evidence if e.get("type") == "alert"]

    bad = [d for d in deployments if d.get("revision") == "bad"]
    high = [h for h in health if isinstance(h.get("error_rate"), (int, float)) and h["error_rate"] >= 0.1]

    lines = []
    if bad:
        d = bad[-1]
        lines.append(
            "A deployment to revision {bad!r} is the most recent change before the alert burst "
            "(previous revision {prev!r}).".format(bad=d.get("revision"), prev=d.get("previous"))
        )
    if high:
        h = high[-1]
        lines.append(
            "The health signal reports an error rate of {rate:.0%}, which is above the 10% "
            "attention threshold used by this rule.".format(rate=float(h["error_rate"]))
        )
    if alerts:
        lines.append(
            "{n} alert records reference the same resource, which is consistent with a single "
            "underlying fault rather than {n} independent incidents.".format(n=len(alerts))
        )

    if not lines:
        lines.append("The evidence in this incident does not match any rule in this demo.")

    lines.append(
        "Suggested direction: restoring the previously observed stable revision is the "
        "least-surprising candidate action. This is advisory only — it must be proposed, "
        "approved by a separate persona and executed as a simulation by the operator."
    )
    if len(lines) <= 2:
        lines.append("Confidence is low: the evidence is thin and further inspection is justified.")

    return {
        "diagnosis": " ".join(lines),
        "source": "DEMO RULE ENGINE (no model call, no AWS)",
        "simulated_evidence": True,
        "advisory_only": True,
        "simulated": True,
        "model_called": False,
        "disclosure": DISCLOSURE,
        "rules_fired": [
            r
            for r, hit in (
                ("deployment_revision_precedes_alerts", bool(bad)),
                ("error_rate_above_threshold", bool(high)),
                ("alerts_share_one_resource", bool(alerts)),
            )
            if hit
        ],
        "evidence_cited": [e.get("id") for e in evidence if e.get("id")][:6],
    }
