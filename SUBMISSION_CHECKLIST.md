# FleetMedic: submission checklist

> **Not part of the judge's reading path.** This is the maintainer's checklist of
> what is done and what is still outstanding. The actual submission material is
> [SUBMISSION.md](SUBMISSION.md); the project overview is [README.md](README.md).
> Renamed from `SUBMISSION_READINESS.md`, which sat next to `SUBMISSION.md` and
> read like a near-duplicate.

**Status: submission-ready for judging as an interactive demo; not production-ready.**

Delivered since this checklist was written:

- ✅ **Open source license** — MIT, detected by GitHub and shown in the About section.
- ✅ **Judge-accessible build** — `Dockerfile`, `render.yaml`, `apprunner.yaml`,
  and a cross-platform `python serve.py`. Runs with no AWS account.
- ✅ **Real AWS AI path implemented and deployable** — the server calls Amazon
  Bedrock (Converse) or an AgentCore Runtime using an IAM role, so judges need
  no credentials of their own once deployed (`scripts/deploy_aws.sh`). Cost is
  capped per client and per day. **This is not deployed yet** — see the
  outstanding list below. Until a hosted URL exists, judges can run it locally
  with their own credentials (`AWS_SETUP.md`).
- ✅ **Honest labelling** — `/health` and the console badge state whether a real
  model or the simulated rule engine answered; every response sets `model_called`.
- ✅ **CI** — tests on 3.11/3.12, live demo smoke test, Docker build, console JS
  execution. All jobs green on `main`.
- ✅ **Both test scenarios documented and verified** — Scenario A (demo, no AWS)
  and Scenario B (real Bedrock model) with exact steps in the README. Live-tested:
  A completes end to end with `model_called:false`; B reports
  `diagnosis_mode:bedrock` with a cost budget and fails closed (`503`, no
  fabricated output) when credentials are invalid.
- ✅ **As-built architecture**, **security policy**, and real-vs-simulated guidance.
- ✅ **Branch hygiene** — stale branches removed, tips preserved as `archive/*` tags.
- ✅ **Consistency tooling** — `scripts/check_build.py` lists every expected file
  and `scripts/check_docs.py` verifies that counts, limits and links across the
  docs match the code and the generated reports.

Still outstanding (owner actions or genuinely unimplemented):

- Hosted URL live and pasted into the submission form.
- Real-AWS evidence captured: `python scripts/verify_aws.py` → commit `REAL_AWS_EVIDENCE.md`.
- Video re-recorded with the live model visible (see `demo_video/README.md`).
- Authenticated identity, server-side RBAC and verified tenant isolation — **not
  implemented**; the demo uses client-controlled persona headers on synthetic data only.
- Measured impact / MTTR baseline — no benchmark has been run.

The limitations below remain accurate and must stay in the submission.

## Demonstrated
- Track 1 concept: evidence-backed MSP incident response with approval-controlled simulated rollback.
- User manually completed an end-to-end local flow: console → deployed AgentCore Runtime → Strands + Bedrock advisory diagnosis → simulated proposal/approval/rollback → verification and receipt. Tenant B reported healthy on the stable simulated revision.
- User's one simulated incident receipt recorded approximately 74 seconds between creation and completion. This is one sample and not production MTTR, a baseline comparison, or an ROI claim.
- In-memory safety lab exercises eight simulator scenarios; see the accompanying generated report for the actual run and results. It does not call AWS, perform authentication, test a deployed service, or prove production tenant isolation. Timing is not MTTR.
- Receipts use an unkeyed SHA-256 checksum, not authentication or an immutable audit record.

## Required implementation gates
1. Establish hosted architecture and explicit cloud spending approval. Scope judge data to synthetic tenants and no real infrastructure mutations. Protect every backend route: verified identity, server-side tenant and role authorization, explicit separation of duties, CSRF defenses where applicable, safe error handling, throttling and secret management. Consider Cognito or equivalent; do not rely on user-controlled tenant or role headers. Implement and verify before public hosting.
2. Build a judge experience: clear evidence timeline, model uncertainty, approval of exact action, safe negative scenarios, tenant check, receipt, reset and error handling. Explain synthetic boundaries everywhere.
3. Reproducible infrastructure with narrow IAM, environment configuration, deployment/teardown, logging, cost controls, incident reset isolation, uptime monitoring, tests for auth and cross-tenant access, and documented security review. Runtime scaffold downloaded from Drive is incomplete and not standalone deployable; preserve original working Windows project. Current Runtime role retains broad allows despite explicit denies; review and reduce permissions before relying on it.
4. Test a deployed app end-to-end from a fresh judge account, including adversarial authorization tests; document realistic limitations, failures and reproducibility. Calculate metrics only from recorded runs, with baseline, sample size and assumptions.
5. Complete as-built HLD and diagram, private repo and sharing, judge testing instructions, public YouTube video, and Devpost form.

## Submission checklist (verify against official rules and form)
- Track 1; name and explain actually invoked AWS AI services.
- AWS account ID, correct APN partner name and eligible authorized representative.
- Publicly hosted working project URL and testing instructions, including judge credentials if required. Keep available free through Jan 22, 2027 5 p.m. Pacific.
- Private GitHub/GitLab repo containing all code/assets/setup, shared with testing@devpost.com and aws-msp@amazon.com; verify invitations accepted and access works.
- Text describing real features, outcomes and limitations.
- Approximately three-minute public YouTube video showing working software and internal upstream/downstream environments; do not expose secrets or customer data.
- Architecture diagram and HLD; accurately identify implemented versus proposed components.
- Explain significant hackathon-period updates if the project existed before Nov 2, 2026; English materials and valid licenses/rights.
- Final submission deadline Dec 11, 2026 12 noon Pacific (Dec 12 1:30 a.m. IST). Drafts do not replace final submission.

## Run the safety lab locally
From the project directory in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts\safety_lab.py --repetitions 10 --output safety-lab-results.json
```

The report command deliberately refuses to overwrite an existing file. Select a new output filename for later runs. No AWS calls are made, and all state is in memory. Durations are execution timings, not operator or incident resolution benchmarks.

## Information needed from owner before external actions
- AWS Partner company name, eligibility and authority to submit.
- GitHub or GitLab and repository owner; authenticate/connect or perform invitations manually. No credentials in chat.
- Explicit hosted-demo AWS spending limit and approval before any deployments, plus existing budget/credits details verified in AWS Billing. A budget alert does not impose a hard cap.
- Availability expectations and judge access preference. Preserve account and organization security policies.

Official rules: https://aws-agentic-msp.devpost.com/rules
