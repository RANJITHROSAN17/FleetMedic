# Demo video — shot-by-shot script (≈2:50, under the 3-minute cut-off)

Judges are not required to watch past 3 minutes, so every required element is
front-loaded. Two rules drive the structure:

- the video must show the Project **functioning** on the device it was built for;
- it must show **internal accounts including all upstream/downstream environments**.

That means the AWS console must appear on camera. A demo-only video does not
satisfy this — which is why the current recording needs replacing.

---

## Before you hit record

```bash
# 1. Deploy and confirm the REAL model path (prints the URL when done)
./scripts/deploy_aws.sh
#    expect: /health -> "diagnosis_mode":"bedrock"

# 2. In a second terminal, logged into the SAME AWS account
aws sts get-caller-identity          # on camera: proves which account owns this

# 3. Open these tabs, in this order
#    a) the App Runner URL from step 1
#    b) AWS console → Bedrock → AgentCore runtimes  (or Model access page)
#    c) CloudWatch → Log groups → /aws/apprunner/fleetmedic-demo/...
#    d) a terminal ready at the repo root
```

Set the console window, terminal and browser side by side so you can cut
between them without dead air.

---

## The script

| Time | Screen | Say / do |
|---|---|---|
| **0:00–0:15** | Title card, then console page | *"Managed service providers handle incidents across many customers. The hard part isn't the alert — it's proving what was decided and why. FleetMedic is an evidence-backed incident workflow for MSPs, built on Amazon Bedrock."* |
| **0:15–0:35** | Browser: press **Create incident** | *"A synthetic customer, Tenant A, ships a bad release. Twenty alerts fire. Everything here is synthetic — no customer account is touched."* Point at the **20 alerts** and the incident ID. |
| **0:35–1:05** | Press **Run diagnosis** | **The critical shot.** *"This calls Amazon Bedrock for real."* Show the response: diagnosis text, `model_called: true`, the model ID, token usage. Point at the badge: **LIVE — AMAZON BEDROCK**. |
| **1:05–1:20** | Switch to **AWS console** → CloudWatch | *"Here's the same invocation in CloudWatch, from the App Runner instance role."* Show a log line with the timestamp. This satisfies "internal accounts and environments". |
| **1:20–1:55** | Browser: **Create proposal** → **Approve as demo approver** → **Execute simulation** | *"The model can't approve or execute anything. A separate persona must approve a hashed action, with integrity, expiry and precondition checks."* Then: *"Watch — if I try to approve my own proposal…"* click and show the **refusal**. |
| **1:55–2:15** | Browser: **Check tenant B** → **View evidence receipt** | *"Tenant B is untouched — cross-tenant reads are refused. The receipt exports the whole chain with a SHA-256 checksum — a checksum, not a signature."* |
| **2:15–2:35** | Terminal: `python scripts/verify_aws.py` | *"One command reproduces this against real AWS and writes a dated evidence file."* Show it completing and `REAL_AWS_EVIDENCE.md` opening. That file is **not committed** — `verify_aws.py` writes it into your working copy, so you must run the command once before you can show it. |
| **2:35–2:50** | Close on limitations slide | *"To be clear: diagnosis is real, remediation is simulated, there's no production authentication, and no customer data is used. Safety lab: 80 of 80 adversarial scenarios pass. Repo and steps are linked below."* |

**Do not** claim MTTR improvements, savings or ROI. No benchmark exists — saying
so is safer than an unsupported number, and accuracy is explicitly scored.

---

## Checklist before upload

- [ ] Badge visibly reads **LIVE — AMAZON BEDROCK** (not `DEMO MODE — RULES`)
- [ ] `model_called: true` visible in the diagnosis response
- [ ] AWS console footage of the same invocation (CloudWatch or AgentCore page)
- [ ] At least one **refused** action shown (self-approval or execute-too-early)
- [ ] Tenant B check and receipt checksum shown
- [ ] Limitations stated on camera
- [ ] ≤ 3:00 duration · 1080p · clear audio
- [ ] No third-party trademarks or copyrighted music
- [ ] Uploaded to YouTube as **Public** (not Unlisted) per the rules
- [ ] `demo_video/README.md` accuracy note updated — remove the "stubbed" admission

## After uploading

Paste the YouTube URL into the Devpost submission, and update
`demo_video/youtube_kit.md` with the live link so the repo and the form agree.
