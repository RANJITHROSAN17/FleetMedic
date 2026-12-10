# FleetMedic competitive review and prioritized build plan

**Research and scope:** Public product documentation and product descriptions; not a hands-on competitor evaluation. No claim of market superiority or prize outcome. Existing products may support features not found in the sources.

## What is already table stakes

| Product | Publicly documented capabilities | Lesson for FleetMedic |
|---|---|---|
| AWS DevOps Agent | Investigates incidents using topology, telemetry, code and deployment history; produces evidence, mitigation and prevention recommendations. https://docs.aws.amazon.com/devopsagent/latest/userguide/incident-response-devops-agent-incident-response.html | Do not market basic incident diagnosis or citation as novel; integrate actual Frontier investigations only when verified. |
| PagerDuty Paige | Investigates using incident context, logs, runbooks, prior incidents and related services; can recommend action and retain memory. https://support.pagerduty.com/main/docs/sre-agent | Single-agent summaries and historical memory are not differentiation by themselves. |
| incident.io | Describes multi-agent investigation drawing on incident, code, communications and telemetry, producing evidence-backed hypotheses and fix proposals. https://incident.io/blog/incident-io-vs-rootly | A compelling experience needs real evidence, useful action workflows and operational integration, not only an LLM response. |

## Focused MSP-specific positioning — hypotheses to test

**FleetMedic: evidence-to-action assurance for MSPs.** Its proposed point of difference is a verifiable decision and approval workflow tailored to operators serving multiple isolated customer environments, with a realistic safe replay lab. Whether this is differentiated against any specific competitor requires validation; the sources above do not establish what competitors cannot do.

1. **Evidence receipt.** Export a tenant-bound, incident-specific, versioned view of evidence, proposals, approvals, action and verification. A SHA-256 checksum detects accidental or unaccompanied modification but is not a signature: any editor can recompute it. Production needs signed receipts, key protection, immutable storage and trusted timestamps.
2. **Counterfactual safety lab.** Reproducible seeded scenarios should test stale evidence, cross-tenant attempts, approval replay, prompt injection and post-action health failures. Publish both passes and failures and correct denominators.
3. **Customer policy boundary.** Design decisions should bind authenticated user, tenant, incident, action, evidence, target and approval; authorization must be checked at every tool boundary independently from the model. The existing demo personas are spoofable and do not prove real authorization.
4. **Agent depth with independent decisions.** Strands specialists and actual AgentCore primitives should add useful capabilities, while deterministic services retain authorization. DevOps Agent should be a real independently labeled finding source, not a renamed internal agent. None of these planned additions are represented as completed.
5. **Reproducible business impact.** Benchmark actual wall-clock and active operator time on matched scenarios; show sample sizes, costs and simulation scope. Never show fabricated ROI or industry comparison as measured results.

## Current state (updated after local integration test)

The user demonstrated an end-to-end local console flow using their deployed AgentCore Runtime, Strands and Bedrock for advisory diagnosis; the simulator then executed an approval-controlled synthetic rollback, produced a receipt, and reported tenant B healthy. A repeatable in-memory safety lab has been added. These are development results, not proof of production identity or isolation. Runtime source copied from the user's Drive is a partial scaffold, and independent deployment is not yet reproducible from this repository. There is no secure hosted judge app, real tenant authentication, validated production impact, or demonstrated Memory/Gateway/Identity or DevOps Agent integration.

## Priorities to make the submission credible

- **P0:** Complete reconciliation of the partial copied Runtime source and provide a reproducible deployment scaffold without credentials, profiles, .env files or customer data. Preserve the user's working Windows project.
- **P0:** Extend the demonstrated local simulator-to-Runtime flow into a secure hosted environment, validate failure paths, and label synthetic postcondition verification.
- **P0:** Replace spoofable X-Demo-Actor headers with authenticated, isolated judge sessions; make the simulator-only execution boundary enforceable. No direct real AWS remediation.
- **P0:** Publicly hosted app, CI, deployable IaC, deterministic reset and cost/rate limits; independently test isolation, replay, idempotency and prompt-injection handling.
- **P1:** Build dashboard with incident timeline, evidence citations, approval bound to exact proposal, recovery state and receipt export. Ensure no hidden reasoning traces or secrets.
- **P1:** Implement more representative seeded scenarios and pre-registered metrics; run and publish results, including unsuccessful cases.
- **P1:** Integrate and demonstrate Runtime + Gateway + Identity + Memory via supported APIs with independent backend authorization; verify AWS region, IAM, feature availability and cost.
- **P2:** Real DevOps Agent investigation adapter only after availability, privileges, realistic test environment and expense validated. No claim of Frontier service use until actually invoked.
- **P2:** Strengthen receipts with signing, verified trust root and an append-only durable store. A plain hash must not be called tamper-proof.

## Delivery gates

The official rules require a publicly hosted working project, private repository shared with judges, a public YouTube demo, HLD, diagram and judge access throughout judging: https://aws-agentic-msp.devpost.com/rules. Each project can win only one prize. The local API uses unverified persona headers; the public demo must run with synthetic data only (see SECURITY.md). No AWS resource changes are authorized by this document.
