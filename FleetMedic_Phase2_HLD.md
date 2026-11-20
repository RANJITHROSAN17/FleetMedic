# FleetMedic — High-Level Design

**Phase:** 2 · **Status:** proposed, not implemented or validated · **Track:** 1 · **Date:** 16 November 2026

## 1. Purpose, boundary and success

FleetMedic is a multi-tenant MSP incident control plane that correlates alerts, assembles tenant-scoped evidence, proposes a safe remediation and independently verifies recovery. The public judging deployment operates on synthetic tenants and simulated workload state. It must make real, observable calls to Bedrock and the chosen AgentCore/Strands integrations; simulated data or actions must be visibly labeled.

**Demo scenario:** an unhealthy synthetic release in Tenant A generates 20 alerts; deterministic correlation creates one incident; agents investigate; a narrowly allowed simulator rollback runs automatically only if policy permits, otherwise awaits human approval; independent health checks verify recovery. A negative test attempts Tenant B access and is denied. Show upstream application and downstream dependency state, and label them simulated; confirm with organizers whether this satisfies the rules' requirement to show internal accounts and all upstream/downstream environments.

**Production status:** this is an architecture for a production-oriented implementation, not a claim that the hackathon system is production-ready or independently assessed. Real-account remediation remains disabled by default and out of scope for the public demo. The build must establish actual AWS service feature availability, API shape, regional support, quotas, costs, and integrations before deployment.

## 2. Requirements and non-goals

- Strong tenant authorization on every read and write; fail closed. Model input and tool arguments never establish identity or authority.
- Deterministic alert grouping, policy evaluation, approval binding, execution, idempotency, and recovery checks; models support reasoning but cannot override these controls.
- Reproducible simulator seeds, state reset, timestamps, and measured benchmark results; no fabricated production ROI.
- Operator-facing incident timelines, evidence citations, approval and verification status; no need to expose private chain-of-thought.
- Complete audit trail and correlation across API, orchestration, agent calls, tools and executor; redact secrets and tenant data from traces.
- Authorized real AWS account onboarding is a future deployment option, not a prerequisite for judging. No live customer credentials or production resources in the public demo.
- Not a universal autonomous remediator, Security Agent substitute, compliance certification or platform for arbitrary commands.

## 3. Trust zones and request flow

See `FleetMedic_Architecture.mmd` and `FleetMedic_Architecture.txt`. Proposed zones:

1. **Judge/operator browser:** calls the same-origin web API, with authenticated demo identities where appropriate. Public hosting does not imply anonymous access to credentials or cross-tenant data. Provide free judge testing access until 22 Jan 2027 and credentials if required.
2. **MSP control plane:** identity provider, API/BFF, tenant authorization service, incident workflow, policy/approval service, execution broker, simulator, incident store and audit/telemetry. These services are the policy enforcement points—not the model.
3. **Agent plane:** Strands coordinator and specialists hosted on AgentCore Runtime; Bedrock inference; AgentCore Memory, Identity and Gateway. Per-request server-generated session binding and protected tenant/incident context are mandatory.
4. **Customer boundary:** demo targets are simulator-only. A later real adapter uses per-customer customer-controlled cross-account roles. Separate read and write paths and identities. AWS DevOps Agent is an independently configured external investigation source, not an implicit part of every Strands call.

### End-to-end sequence

1. Authenticate the user; API resolves permitted tenant IDs and roles server-side. Browser-supplied tenant is only a requested selection; reject unless membership is established.
2. Ingest synthetic alerts through a tenant-bound source. Deduplicate by fingerprint and bounded time; group with versioned topology/time rules. Preserve raw events, match reason and graph snapshot version.
3. Workflow creates an incident and issues a server-generated agent session tied to tenant, incident, actor and authorization context. Reject session reuse across these bindings. Runtime session isolation is defense in depth, not tenant authorization.
4. Strands coordinator fetches evidence using Gateway tools. A diagnostic agent proposes hypotheses with evidence IDs. A separate planning step proposes an action from a fixed catalog; neither can invoke arbitrary AWS APIs or directly write production state.
5. DevOps Agent integration, if validated, receives only authorized synthetic or dedicated sandbox context. An adapter initiates a supported investigation and retrieves status/findings. Label real service findings versus seeded data; validate freshness and tenant ownership. If unavailable, the core incident flow continues with status `frontier_unavailable` and no claim of Frontier integration.
6. Policy service validates caller, tenant, resource ownership, environment, runbook version, evidence, preconditions, allowed action, risk and blast radius. It returns `DENY`, `APPROVAL_REQUIRED` or `AUTO_ALLOWED`. Uncertainty, missing ownership, stale evidence or unavailable policy means deny/escalate.
7. Approval, when required, binds tenant, resource, action, exact parameters, evidence/version hash, requester, approver, expiry and single-use nonce. Require approver authorization and separation of duties for high-risk actions. Reject self-approval where policy requires separation. Re-evaluate policy and preconditions immediately before execution; invalidate approval on material change.
8. Execution broker validates decision and single-use approval, enforces idempotency and concurrency, then calls the simulator adapter. Audit accepted, rejected and failed requests. On timeout, reconcile operation state before retry; never assume failed response means no action occurred.
9. Verifier, independent of the planning agent, polls deterministic health conditions (e.g., error rate below threshold for a defined window, expected revision active, dependency healthy). Mark resolved only on success. If verification fails or times out, stop further autonomous actions, show failure and escalate; roll back only through a separately approved and validated compensating action.
10. Record wall-clock event timestamps, model/tool latency, human active time and approval wait. Present measured results with denominators and simulation labels.

## 4. Orchestration and agents

A durable application-owned state machine drives `INGESTED → CORRELATED → INVESTIGATING → PROPOSED → POLICY_CHECK → WAITING_APPROVAL | EXECUTING → VERIFYING → RESOLVED | ESCALATED | FAILED`. Each transition is persisted with tenant, incident ID, version, actor and trace ID. Conditional writes prevent duplicate state changes. Waiting for a human is a durable pause, not a Runtime session held open indefinitely. Rehydrate from persisted state on approval; verify current context again.

- **Coordinator (Strands):** invokes bounded specialist calls; time/iteration/token budgets and circuit breakers.
- **Triage specialist:** interprets severity and explains deterministic grouping; cannot change grouping.
- **Diagnosis specialist:** collects data via read tools, constructs competing hypotheses, returns evidence references and uncertainty.
- **Remediation planner:** produces schema-constrained candidate action and preconditions from an allowlisted runbook. No direct mutation permissions.
- **Communication specialist:** creates sanitized summaries; never supplies executable authority.
- **Independent verifier:** deterministic application code, not an LLM, checks postconditions and records outcome.

Model output is untrusted. Validate JSON schema, enumerate actions, bind tenant/resource independently, reject unknown fields and disallow instructions embedded in logs or tool outputs from changing policy. Bedrock model and region selected after entitlement and latency testing; configure bounded input size, model timeout and throttling handling. Evidence text is data, not system instructions.

## 5. AgentCore design and tenant boundaries

**Runtime:** host the application and Strands orchestration. Use a server-generated session mapping tied to authenticated actor, tenant and incident. Reuse is denied across tenants and after expiry. Per-session isolation reduces cross-session exposure, but the application enforces identity/session mappings and prevents shared execution-role overreach.

**Memory:** short-term incident context and explicitly approved long-term runbook lessons. Namespace derived only by the backend from trusted tenant and incident identifiers. Apply access checks before each operation; select retention and implement deletion, including long-term records. Never ingest raw secrets. Stored memories are untrusted context and cannot override policy. Namespaces alone must not be represented as an independent authorization boundary.

**Identity:** use a supported AgentCore Identity flow for the agent's outbound credentials and the chosen IdP for inbound identity. Validate authentication and tenant membership at the API. OAuth scopes are only as strong as enforcement by the target; do not rely on agent prompts for scoping. Maintain separate service identities for read, decision and execute paths.

**Gateway:** expose MCP tools backed by controlled Lambda/API targets. A gateway credential authenticates the calling service; it is not by itself evidence of end-user tenant authorization. Targets must obtain a signed, short-lived server-issued authorization context or resolve trusted incident/session context, then perform authorization and ownership checks. The model cannot mint or modify this context. Validate actual identity propagation support and Gateway target configuration in the selected region.

**Isolation choice:** shared control plane with logical tenant partitioning for the hackathon; customer-account role and tenant records provide an additional boundary for the future adapter. Stronger isolation for regulated customers may require dedicated accounts, runtimes, memory resources or gateways. Prove logical isolation with adversarial tests; do not claim hard tenant isolation solely from Runtime or namespace design.

## 6. Gateway tool contract (proposed application-level MCP interfaces)

These are application tool schemas, not a claim about built-in AgentCore Gateway APIs. The Gateway may expose supported target functions/APIs; the exact deployment configuration must be verified against current AWS docs. All requests are subject to target-side server-derived context and authorization; no client-controlled tenant or role ARN is trusted.

| Tool | Validated arguments | Output | Authority / enforcement |
|---|---|---|---|
| `get_incident_evidence` | `incident_id`, `evidence_types[]`, optional bounded cursor | Redacted evidence records with IDs, source timestamps and freshness | Read-only; incident must belong to authenticated tenant; pagination and byte limits. |
| `get_topology` | `incident_id`, `max_hops` ≤ 2 | Tenant-scoped nodes and edges, graph version | Read-only; no neighbor traversal across tenant boundary. |
| `get_allowed_runbooks` | `incident_id`, `resource_id` | Runbook IDs, versions, preconditions and action schema | Read-only; resource ownership and policy-filtered catalog. |
| `propose_remediation` | `incident_id`, `runbook_id`, `resource_id`, typed `parameters`, `evidence_ids[]` | Proposal ID and immutable proposal hash | Creates proposal only; no write to target. Verify each evidence ID belongs to incident. |
| `get_proposal_status` | `proposal_id` | Policy, approval, execution and verification states | Tenant/incident membership required; no mutation. |
| `request_remediation` | `proposal_id`, `idempotency_key` | Accepted request ID or explicit denial | Invokes broker, never raw target API; broker repeats all authorization, policy, freshness and approval checks. |

Example proposed action payload:

```json
{"incident_id":"inc-example","runbook_id":"sim.rollback-release.v1","resource_id":"svc-checkout","parameters":{"target_revision":"stable"},"evidence_ids":["ev-deploy","ev-error-rate"]}
```

IDs shown are examples, not credentials or live resources. No tool takes arbitrary role ARN, shell command, SQL, IAM policy, URL, or unrestricted AWS action. If the platform supports per-tool access control, use it as defense in depth; target enforcement remains mandatory.

## 7. Policy, human approval and blast radius

**Decision inputs:** verified tenant and actor; incident and resource ownership; environment; source and freshness of evidence; allowed runbook and immutable version; exact action and parameters; confidence is informational only; current target state; customer-specific policy; action count and rate; approval record.

**Demo action policy:** `sim.rollback-release.v1` may touch one simulated service within the selected tenant, only to the last known healthy revision, only if the seeded deployment and health evidence establish its preconditions. A policy-designated low-risk tenant scenario may auto-execute; all other permitted simulated cases require approval. Unknown actions or target ownership deny.

**Production posture:** read-only by default; do not turn on real writes simply because an operator approves. Onboarding, legal authorization, role provisioning, change management, scoped credentials, runbook validation, maintenance windows, reliability tests, and per-customer opt-in are prerequisites. High-impact actions always require approval; disallowed actions remain forbidden even if approved.

**Limits:** per-tenant and per-incident budgets; one active mutation per target; concurrency cap; API rate limit; deadline and retry ceiling; account/environment allowlists; kill switch that prevents new executions; action expiry; compensating-action policy. A kill switch cannot promise to cancel an already-running AWS operation; audit and reconcile it. No automatic repeated remediations after failed verification.

**Approval record:** immutable proposed target/action/parameter/evidence hash, actor and approver identities, policy version, timestamps, expiry, nonce and decision. Store append-only audit events with integrity controls; do not assume a normal application database is immutable.

## 8. Cross-account IAM blueprint — future real AWS adapter

**Not deployed in the public simulator.** Replace all `<...>` values from verified onboarding configuration at provisioning time, never with values generated by a model. These fragments illustrate trust and boundaries; action/resource condition-key support and full permissions must be verified against the exact AWS API, deployment and service documentation before use. AWS account IDs below are placeholders, not usable IDs.

### 8.1 Customer-owned read role trust policy

```json
{
  "Version":"2012-10-17",
  "Statement":[{
    "Sid":"TrustDedicatedMspReadBroker",
    "Effect":"Allow",
    "Principal":{"AWS":"arn:aws:iam::<MSP_ACCOUNT_ID>:role/FleetMedicReadBroker"},
    "Action":"sts:AssumeRole",
    "Condition":{"StringEquals":{"sts:ExternalId":"<CUSTOMER_UNIQUE_EXTERNAL_ID>"}}
  }]
}
```

The external ID mitigates confused-deputy risk; it is not a secret or a replacement for tenant authorization. The broker maps authenticated tenant to a customer-approved account/role/external ID in protected server-side configuration. Never accept these from the model or request body. Where use of session tags or source identity is designed, explicitly authorize the relevant STS actions and ensure transitive tags cannot be forged; omit them until fully implemented.

### 8.2 MSP-side read broker permission

```json
{
  "Version":"2012-10-17",
  "Statement":[{
    "Sid":"AssumeApprovedCustomerReadRole",
    "Effect":"Allow",
    "Action":"sts:AssumeRole",
    "Resource":"arn:aws:iam::<CUSTOMER_ACCOUNT_ID>:role/FleetMedicReadRole"
  }]
}
```

Provision explicit roles per customer; do not use a wildcard to make onboarding convenient. The broker must independently validate the authenticated tenant-to-role mapping. Use short sessions, CloudTrail and restrictive permission boundaries/SCPs where appropriate. The AgentCore Runtime execution role must not gain broad cross-account assume-role permissions.

### 8.3 Example customer read-role permission

For an explicitly onboarded synthetic or dedicated sandbox CloudWatch alarm, a narrowly scoped illustrative permission is:

```json
{
  "Version":"2012-10-17",
  "Statement":[{
    "Sid":"ReadOneApprovedAlarm",
    "Effect":"Allow",
    "Action":"cloudwatch:DescribeAlarmHistory",
    "Resource":"arn:aws:cloudwatch:<REGION>:<CUSTOMER_ACCOUNT_ID>:alarm:<APPROVED_ALARM_NAME>"
  }]
}
```

Confirm action-level resource support and any dependent permissions before deployment. Other telemetry APIs may require `Resource: "*"`; if so, document that limitation, use the narrowest supported conditions and role boundary, and filter/authorize results in the broker. Never imply wildcard read permissions provide per-resource isolation.

### 8.4 Write role separation

If live remediation is later approved, use a **different** customer write role trusting only a dedicated execution broker role, with its own unique external ID and exact action/resource restrictions. The read broker and AgentCore Runtime must not be able to assume it. The execution broker checks the policy decision and bound approval before STS. Provide no generic write policy now: a safe IAM statement depends on the exact service, API, resource-level authorization, and conditions of the chosen runbook. Validate with IAM Access Analyzer and a dedicated sandbox, then deploy as separately reviewed IaC. IAM alone does not enforce all business preconditions or single-use approval.

## 9. Data model and isolation

- `Tenant`: tenant ID, status, identity membership, policy version, simulator-only flag. Privileged onboarding controls this mapping.
- `Incident`: tenant ID, incident ID, version, source events, graph snapshot, state and timestamps.
- `Evidence`: tenant/incident-scoped ID, source, time, hash, redaction status, expiry and provenance.
- `Proposal`: exact action, parameters, runbook version, evidence references, immutable hash.
- `Approval`: bound proposal hash, approver, authority, expiry and nonce.
- `Execution`: idempotency key, lease, action state, target adapter response and reconciliation status.
- `Audit event`: tenant, principal/service, event type, timestamp, trace, decision and redacted parameters.

Every access path must use server-derived tenant context; partition-key design is defense in depth, not a substitute for authorization. Encrypt in transit and at rest; plan key ownership and deletion. Classify and redact log/model data. Define retention by data class and customer agreement before production. Synthetic demo contains no real customer PII.

## 10. Observability, operations and failure modes

Use OpenTelemetry-compatible trace and metric instrumentation for API, workflow, model calls, Gateway target, policy, approval, broker, simulator, verifier and optional Frontier adapter; propagate trace IDs while filtering sensitive values. Capture structured events and link the user-visible timeline to actual evidence and actions. AWS API/role activity is separately audited with CloudTrail. Monitor error rate, authorization denials, agent/model latency and spend, approval age, state-machine stuck duration, duplicate suppression, execution failures, verification failures and tenant isolation test results. Alert MSP operators through an authorized channel.

- **Model or Bedrock outage:** bounded retries then escalate; no mutation.
- **Gateway/Identity failure:** fail closed; no bypass direct to tools.
- **Memory failure:** continue only where memory is nonessential; never skip policy or ownership checks.
- **DevOps Agent unavailable/slow:** visibly mark unavailable, use existing evidence, and do not claim Frontier execution.
- **Approval expired or target changed:** re-propose and reapprove.
- **Executor timeout:** reconcile via durable operation/idempotency record before retry.
- **Verification fails:** mark unresolved; stop autonomous retries and escalate.
- **Tenant context mismatch:** reject and audit without disclosing whether another tenant's resource exists.

## 11. Deployment, security and tests

**Proposed deployment:** TypeScript CDK; React/Next.js UI; Python API/worker and Strands agents; AgentCore Runtime/Gateway/Memory/Identity, Bedrock; managed persistence, queues and simulator state; logs and alarms. Exact compute, networking, CI/CD and hosting choice will follow service availability and budget testing. UI calls same-origin backend. Infrastructure must be deployable from a clean account with documented prerequisites and no committed secrets.

**Testing gates:**
1. Unit tests for grouping, policy, state transitions, schema validation and calculator.
2. Integration tests for real Bedrock inference, AgentCore Runtime, Gateway tools, Identity flow and Memory reads/writes, with clear resource cleanup.
3. Multi-tenant adversarial suite: forged tenant ID, incident/evidence/resource IDs, session reuse, memory namespace access, approval replay, expired approval, modified action, forged role ARN, and tool output prompt injection. Expect denials and audit entries.
4. Race and failure tests: duplicate alerts, concurrent approvals, double execution, timeout/reconciliation, stale evidence, verify failure, unavailable services, kill switch.
5. Simulator tests: deterministic seeds, clean reset, expected recovery conditions and cross-tenant unchanged state.
6. Real-account adapter, only if built: authorized sandbox trust and permission tests, access analyzer, CloudTrail verification and manual security review. No real writes in public demo.
7. Reproducibility: clean deploy, seed, run, reset, teardown, and judge instructions; a nonprivileged user cannot mutate resources outside their allowed demo tenant.

No SLO, RTO/RPO, cost ceiling or compliance certification is promised yet. Before production onboarding, agree measurable availability/recovery targets, conduct load and security tests, threat model, incident response exercises, backup/restore validation and operational ownership review.

## 12. Benchmark and business case

Pre-register the synthetic incident set and baseline procedure. Collect actual timestamps for alert receipt and verified recovery, separately showing human approval wait and active operator time. Publish counts, failures, eligibility denominator, median and p90 where sample size supports them. Do not display the Phase 1 targets as achieved values. Model cost and inferred operational value are estimates; do not treat simulated savings as realized.

## 13. Dependency and decisions register

| ID | Decision / dependency | Owner / acceptance gate |
|---|---|---|
| D1 | Confirm APN eligibility, authorized representative and private repository judge sharing. | Entrant; before submission. |
| D2 | Confirm region, quotas, Bedrock model access and AgentCore Runtime/Memory/Identity/Gateway support, pricing and actual auth propagation. | AWS account owner; before implementation commitment. |
| D3 | Verify DevOps Agent supported investigation path, permissions, cost, acceptable seeded/dedicated-sandbox sources and findings retrieval. | Technical lead; early spike. Do not claim integration absent actual call. |
| D4 | Confirm whether explicitly labeled simulated upstream/downstream environments satisfy video account-footage requirement. | Entrant via `aws-msp@amazon.com`; prepare a dedicated sandbox account if organizer requires real account footage. |
| D5 | Confirm funded hosting through 22 January 2027; credits expire 31 December 2026. | Entrant; budget approval before launch. |
| D6 | Choose IdP, approved judge access process, team size, demo tenants, timing baseline and target workloads. | Entrant + technical lead; before Phase 3. |

## 14. Submission constraints

Submission deadline **11 December 2026 at 12:00 PT / 12 December 2026 at 01:30 IST**. Submit early. The repository must be private on GitHub/GitLab and shared with `testing@devpost.com` and `aws-msp@amazon.com`; the app must be publicly hosted and available to judges free of charge through the judging period. Provide HLD, architecture diagram, public YouTube video (~3 minutes), runnable source and actual runtime AWS AI usage. Each entry can win only one prize; top-three track entries are ineligible for special prizes.

## References

- Official rules: https://aws-agentic-msp.devpost.com/rules
- AgentCore Runtime security and session mapping: https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-security-best-practices.html
- AgentCore security architecture: https://docs.aws.amazon.com/prescriptive-guidance/latest/security-reference-architecture-generative-ai/gen-auto-agents.html
- DevOps Agent access methods: https://docs.aws.amazon.com/devopsagent/latest/userguide/working-with-devops-agent-accessing-devops-agent-index.html
- AWS IAM external ID: https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_create_for-user_externalid.html
