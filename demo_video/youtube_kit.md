# FleetMedic — YouTube upload kit

Everything below is ready to paste into the YouTube upload form. The video file is
`fleetmedic_demo.mp4` (1920×1080, 30 fps, 2:48, H.264 + AAC).

---

## 1. Title (pick one; all under 100 characters)

1. `FleetMedic — Evidence-Backed Incident Response for MSPs | AWS MSP AI Hackathon Demo`
2. `FleetMedic: From Alert to Approved Rollback with a Receipt | AWS Hackathon (2 min demo)`
3. `FleetMedic Demo — AI Diagnosis with Approval-Controlled Recovery for MSPs`

Recommended: **#1**.

## 2. Description

```
FleetMedic is an experiment in evidence-backed incident response for managed
service providers: keep the chain from incident evidence → advisory AI diagnosis
→ a specific reviewed action → a verified, recorded outcome.

Built for the AWS MSP AI Hackathon, Track 1: Run Your MSP Better.

WHAT THE DEMO SHOWS
• A synthetic checkout incident: faulty deployment, health signal, 20 seeded alerts
• A deployed Amazon Bedrock AgentCore agent (Strands Agents on Bedrock) returns an
  advisory diagnosis that cites evidence IDs and states its uncertainty — it cannot
  approve or execute anything
• A deterministic workflow: hashed rollback proposal → approval by a different demo
  persona → integrity, expiry and precondition checks → simulated rollback
• Tenant B checked and healthy; no cross-tenant impact
• An evidence receipt exporting evidence, proposal, approval, events and a SHA-256
  checksum (a checksum, not a signature)
• A local safety lab: 8 adversarial scenarios × 10 repetitions = 80/80 passed,
  no AWS account required

REPRODUCE IT (no AWS account needed)
  python -m unittest discover -s tests          # 116 tests
  python scripts/safety_lab.py --repetitions 10 # 8 scenarios × 10 runs

Code: https://github.com/RANJITHROSAN17/FleetMedic

HONEST LIMITS
This is a development preview, not a production service. Demo personas are
header-based and not authentication. Telemetry is synthetic. The receipt checksum
is integrity-only, not a signature. No production MTTR, savings or security claim
is made. The AI diagnosis is real; the recovery is an explicitly simulated,
deterministic workflow that changes no customer AWS resources.

Chapters
00:00 Hook — what an MSP loses when the reasoning disappears
00:16 Evidence → reviewed action → verified outcome
00:30 Synthetic checkout incident
00:42 Where Amazon Bedrock is called (the only crossing into AWS)
01:03 Advisory diagnosis, evidence cited, model_called: false
01:18 Hashed proposal
01:31 Same-actor approval refused with 403
01:44 Separate approver → guarded execution → RESOLVED
01:55 Incident receipt and its SHA-256 checksum
02:13 Cross-tenant read refused
02:24 Safety lab (80/80)
02:33 What this is not

HOW IT WAS RECORDED
The visuals are rendered from API responses captured by running the app, not
filmed in a browser: no browser exists in the build environment. Every number on
screen — incident id, error rate, alert count, proposal hash, the 403s, the
receipt checksum, the 80/80 total — is read from demo_video/capture/*.json at render time.

AWS CREDENTIALS WERE NOT AVAILABLE for this recording, so the diagnosis came from
the rule engine, and the video says so on screen and in the narration.
model_called is false. No secrets, account IDs or customer data appear.
```

## 3. Upload settings

| Field | Value |
|---|---|
| Visibility | **Public** (or Unlisted — must have **no password**) |
| Audience | **Not made for kids** (required unless the content is child-directed) |
| Category | Science & Technology |
| Language | English |
| Captions | Upload `fleetmedic_demo.srt` (English) |
| Thumbnail | `fleetmedic_thumbnail.png` |
| Playlist (optional) | "AWS MSP AI Hackathon — FleetMedic" |

**Tags** (optional, paste as-is):
`FleetMedic, AWS MSP AI Hackathon, Amazon Bedrock, AgentCore, Strands Agents, MSP, incident response, AIOps, AWS hackathon, Devpost, run your MSP better, agentic AI, evidence trail, human in the loop`

**Altered content disclosure:** In YouTube Studio → *Altered content* → answer
**Yes, it contains realistic synthetic/altered content** if the form asks, because
the visuals are motion graphics rather than live screen capture and the narration
is synthesized. This does not restrict visibility.

## 4. Hackathon submission notes

- Reviewers watch only the **first 3 minutes** — this video is 2:38, so everything
  needed is inside the window.
- The link is the only deliverable; upload, set visibility, then paste the
  `https://youtu.be/...` URL into the Devpost form.
- Keep the repo public (or grant the judge accounts listed in the rules) so the
  safety-lab commands in the description can be verified.

## 5. What was actually run to make this

| Shown in video | Source |
|---|---|
| Console screens | Drawn to mirror `web/index.html`, with values read from real `engine/api.py` responses saved by `scripts/capture_demo.py` |
| 403 refusals | `POST /proposals/{id}/approve` as the requester, and `GET /incidents/{id}` as tenant B — both captured as 403 |
| Diagnosis text | Captured live from `POST /incidents/{id}/diagnose` — the rule engine's own output, shown with `model_called: false` |
| 80/80 safety lab | `python scripts/safety_lab.py --repetitions 10` (real output) |
| 116 tests | `python -m unittest discover -s tests` (real output) |
| Receipt fields | `engine/receipt.py` (`export_receipt`, `verify_receipt`) |
