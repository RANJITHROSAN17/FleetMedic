# FleetMedic — as-built architecture (what actually runs)

Verified against the code on `main`. Entities marked **proposed** are *not*
implemented and must not be described as working. See
[`FleetMedic_Phase2_HLD.md`](FleetMedic_Phase2_HLD.md) for the proposed
production design and [`FleetMedic_Architecture.mmd`](FleetMedic_Architecture.mmd)
for the aspirational diagram.

```mermaid
flowchart TB
  subgraph USER["Judge / operator (browser)"]
    UI["Operator console<br/>web/index.html<br/>single page, no framework"]
  end

  subgraph APP["FleetMedic app — single container / process"]
    API["engine/api.py<br/>FastAPI routes"]
    WF["engine/core.py<br/>SQLite: incident, proposal,<br/>approval, audit, service state"]
    GUARD["engine/guard.py<br/>per-client + daily cap<br/>on PAID model calls"]
    REC["engine/receipt.py<br/>SHA-256 checksum<br/>NOT a signature"]
  end

  subgraph DIAG["Diagnosis resolution — first match wins"]
    D1["1. AgentCore Runtime<br/>engine/runtime_client.py"]
    D2["2. Amazon Bedrock Converse<br/>engine/bedrock_direct.py"]
    D3["3. Demo rule engine<br/>engine/demo_diagnosis.py<br/>labelled: NOT a model"]
  end

  subgraph AWS["AWS (only if configured)"]
    RT["Bedrock AgentCore Runtime<br/>FleetMedicRuntime/app/agent<br/>Strands Agent"]
    FM["Amazon Bedrock model<br/>e.g. amazon.nova-lite-v1:0"]
  end

  UI -->|"HTTP fetch, X-Demo-Actor header<br/>(NOT authentication)"| API
  API --> WF
  API --> GUARD
  API --> REC
  API --> DIAG

  D1 -->|"InvokeAgentRuntime"| RT
  RT -->|"Strands BedrockModel"| FM
  D2 -->|"Converse API"| FM
  D3 -.->|"no AWS, no model call"| D3

  style D3 stroke-dasharray: 5 5
  style AWS stroke-dasharray: 5 5
```

## The three crossings that matter

| Path | Real? | Configured by | Judge needs AWS? |
|---|---|---|---|
| AgentCore Runtime (Strands agent) | **Real** | `FLEETMEDIC_RUNTIME_ARN` | No — server's IAM role |
| Bedrock Converse (direct model) | **Real** | `FLEETMEDIC_BEDROCK_MODEL` | No — server's IAM role |
| Demo rule engine | Simulated, labelled | `FLEETMEDIC_DEMO_MODE=1` | No |

## Implemented vs. proposed

**Implemented and tested**

- FastAPI operator console and synthetic incident workflow
- Deterministic proposal → approval (separation of duties enforced) → execute → verify
- Approval expiry, action-integrity digest, precondition and replay checks
- SHA-256 receipt export and verification
- Real Amazon Bedrock diagnosis, two ways (AgentCore Runtime, or Converse API)
- Per-client and global daily caps on paid model calls
- Safety lab: 8 adversarial scenarios, in-memory, AWS-free
- Docker / Render / App Runner deployment configs

**Proposed, not implemented — do not claim these**

- Authenticated identity (Cognito, SSO), server-side RBAC, real tenant isolation
- DynamoDB-backed multi-tenant persistence (`FleetMedic_Hosted_Foundation/` is a
  non-deployable draft)
- AgentCore Memory, Gateway, Identity — no runtime integration
- AWS DevOps Agent, Security Agent, FinOps Agent — not integrated
- CloudWatch/OpenTelemetry tracing, alarms, disaster recovery, load testing
- Real remediation of customer AWS resources — deliberately out of scope
- Measured production MTTR, ROI or savings — no benchmark has been run

## Boundaries and honest limits

- **No authentication.** `X-Demo-Actor` is a client-controlled header. The demo
  is publishable only because it holds synthetic data and can write nothing
  outside its own SQLite file.
- **Shared state.** All visitors share one database; a reset affects everyone.
- **Cost guard is in-process.** Real per-instance cap, not a distributed limiter.
- **Receipt is integrity-only.** A checksum detects accidental edits; it proves
  no authorship and is not a signature.
- **No customer impact.** No customer account is read or written.
