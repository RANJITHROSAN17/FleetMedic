# Devpost submission — paste-ready content

Copy each block into the matching field of the Devpost form. Everything here is
consistent with the code on `main`; if you change the code, update this file.

Replace `<<...>>` placeholders before pasting.

---

## Track

**Track 1: Run Your MSP Better**

## AWS AI Service used

**Amazon Bedrock** (Amazon Nova via the Converse API) and **Amazon Bedrock
AgentCore Runtime** with **Strands Agents**. Both are called at runtime:
`engine/bedrock_direct.py` (Bedrock Converse), `engine/agents.py`
(`strands.Agent` + `BedrockModel`), `engine/runtime.py` (`BedrockAgentCoreApp`
entrypoint).

---

## Text description

> **FleetMedic — evidence-backed incident response for MSPs**
>
> An MSP handling incidents for many customers must answer three questions
> quickly: what happened, what are we about to do about it, and who approved it.
> Summarising an alert with an LLM answers only the first. FleetMedic links the
> whole chain — evidence → advisory AI diagnosis → one specific, hashed recovery
> action → separate human approval → simulated execution → independent
> verification → an exportable receipt.
>
> **What it does.** A synthetic incident (a faulty release, a health signal and
> 20 alerts) is diagnosed by **Amazon Bedrock**, which cites evidence IDs and
> states its uncertainty. The model is **advisory only**: it cannot approve or
> execute. A deterministic engine then creates a rollback proposal whose exact
> action is bound to a SHA-256 digest and must be approved by a *different*
> persona; integrity, 300-second expiry, precondition and replay checks run
> before execution. Recovery is verified against simulator state, a second
> tenant is confirmed unaffected, and the incident exports a checksum-protected
> receipt.
>
> **Why the controls matter for an MSP.** The failure mode in multi-tenant
> operations is not a bad summary — it is an unreviewed action taken across a
> customer boundary. FleetMedic makes that boundary testable: tenant separation,
> separation of duties, approval expiry, action integrity and replay are all
> enforced in code and covered by adversarial tests.
>
> **Measured, and deliberately scoped.** The deterministic control plane
> completes the full workflow (incident → verified recovery) in a median of
> ~0.3 ms, and the safety lab passes **80/80** adversarial executions across 8
> scenarios (no approval, self-approval, cross-tenant, expired approval,
> modified proposal, changed preconditions, replay). These are control-plane
> timings and a pass rate — **not** MTTR, operator time or savings. No production
> baseline exists, so no ROI is claimed. Reproduce with
> `python scripts/benchmark.py`.
>
> **Test it two ways.** A demo mode needs no AWS account at all. The real mode
> calls Amazon Bedrock using an IAM role, so a judge needs no credentials; paid
> calls are capped per client and per day. Every response states whether a real
> model or labelled rules produced it (`model_called: true/false`).

---

## Deployed URL

`<<https://your-service.awsapprunner.com>>`

> Verify before pasting: `curl -s <<URL>>/health` must show
> `"diagnosis_mode":"bedrock"`. If it shows `demo-rules`, Bedrock model access is
> not enabled in that region.

## Code repository URL

`https://github.com/RANJITHROSAN17/FleetMedic`

> Rules require this to be **private** and shared with `testing@devpost.com` and
> `aws-msp@amazon.com`. Currently public and only `devposttesting` is a
> collaborator — see "Open items" below.

## Demo video URL

`<<https://youtu.be/...>>` — must be **public**, ~3 minutes, showing the live
badge and AWS console footage. Script: [VIDEO_SCRIPT.md](VIDEO_SCRIPT.md).

## Architecture diagram

- [ARCHITECTURE_AS_BUILT.md](ARCHITECTURE_AS_BUILT.md) — what actually runs,
  implemented vs. proposed (use this one)
- [FleetMedic_Architecture.mmd](FleetMedic_Architecture.mmd) — proposed target

## HLD document

[FleetMedic_Phase2_HLD.md](FleetMedic_Phase2_HLD.md)

## Testing instructions (paste into the form)

> **No AWS account is required to test.**
>
> 1. **See the workflow without installing anything:**
>    https://ranjithrosan17.github.io/FleetMedic/simulation.html — press "Run all",
>    then the red buttons. Each refused action shows why.
> 2. **Run the real application:**
>    - Download the ZIP from https://ranjithrosan17.github.io/FleetMedic/
>    - macOS/Linux: `cd FleetMedic-main && ./run-demo.sh`
>    - Windows: `cd FleetMedic-main; .\run-demo.cmd`  (a `.cmd` file, so the
>      default PowerShell execution policy cannot block it).
>      PowerShell is fine too — relax the policy for that window first:
>      `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` then
>      `.\run-demo.ps1`. Both routes are verified on Windows 11 / Python 3.15.2.
>    - Open http://127.0.0.1:8000 → Create incident → Run diagnosis → Create
>      proposal → Approve as demo approver → Execute simulation → Check tenant B
>      → View evidence receipt
> 3. **Try to break it** (expected `403`): execute before approving; approve your
>    own proposal; read tenant A's incident as tenant B.
>
> The hosted URL above can call Amazon Bedrock on the server's IAM role, so the
> diagnosis is a real model call without any credentials of your own. Badge
> `LIVE — AMAZON BEDROCK` indicates the real path; `DEMO MODE — RULES` indicates
> the labelled fallback (not a model call).
> 4. **Confirm demo and real are different code paths:** run
>    `python scripts/demo_vs_real.py`. It drives the same app twice and writes
>    `DEMO_VS_REAL.md` with both columns side by side. Demo mode reports
>    `model_called: false`; the real path reports `model_called: true`. If the
>    real path fails it returns an error — it never quietly substitutes the rule
>    engine and calls the result a model diagnosis.

---

## Judging criteria — where the evidence is

| Criterion | Where to look |
|---|---|
| **Technological Implementation** (25%) | `engine/bedrock_direct.py`, `engine/agents.py`, `engine/runtime.py` (real AWS calls); `DEMO_VS_REAL.md` (demo vs real, measured); `engine/core.py` (digest/expiry/precondition/replay); `BENCHMARK_RESULTS.md`; CI on `main` |
| **Design** (25%) | Docker + `apprunner.yaml`/`render.yaml`, `serve.py`; one-command `run-demo.sh`/`run-real.sh`; `ARCHITECTURE_AS_BUILT.md`; 116 tests + live smoke test in CI |
| **Potential Impact** (25%) | `BENCHMARK_RESULTS.md` (80/80 adversarial, control-plane timings). No MTTR/ROI claim — no production baseline exists |
| **Innovation/Idea** (25%) | Evidence→action binding via SHA-256 digest, separation of duties, expiry and replay guards, `simulation.html` explainer, `COMPETITIVE_REVIEW.md` |

---

## Open items to close before submitting

- [ ] Deploy and paste the real URL (`./scripts/deploy_aws.sh`)
- [ ] Confirm `/health` shows `bedrock`
- [ ] Record and upload the video (public), paste the YouTube link
- [ ] Run `python scripts/verify_aws.py`; commit `REAL_AWS_EVIDENCE.md`
- [ ] Decide private vs public repo; invite `aws-msp@amazon.com`
- [ ] Do **not** claim MTTR, savings or ROI anywhere
