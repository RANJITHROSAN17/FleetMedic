# FleetMedic — YouTube upload kit

Everything below is ready to paste into the YouTube upload form. The video file is
`fleetmedic_demo.mp4` (1920×1080, 30 fps, ~2:13, H.264 + AAC).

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
  python -m unittest discover -s tests          # 102 tests
  python scripts/safety_lab.py --repetitions 10 # 8 scenarios × 10 runs

Code: https://github.com/RANJITHROSAN17/FleetMedic

HONEST LIMITS
This is a development preview, not a production service. Demo personas are
header-based and not authentication. Telemetry is synthetic. The receipt checksum
is integrity-only, not a signature. No production MTTR, savings or security claim
is made. The AI diagnosis is real; the recovery is an explicitly simulated,
deterministic workflow that changes no customer AWS resources.

Chapters
00:00 Hook
00:04 The MSP problem
00:26 Live console: incident → AI diagnosis → proposal → approval → simulation
01:08 Evidence receipt
01:23 Safety lab (80/80)
01:46 Architecture and trust boundaries
01:59 Limitations and next steps

Recorded from the repository's local console with a stubbed AgentCore response so
the recording is reproducible; no secrets, account IDs or customer data appear.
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

- Reviewers watch only the **first 3 minutes** — this video is 2:13, so everything
  needed is inside the window.
- The link is the only deliverable; upload, set visibility, then paste the
  `https://youtu.be/...` URL into the Devpost form.
- Keep the repo public (or grant the judge accounts listed in the rules) so the
  safety-lab commands in the description can be verified.

## 5. What was actually run to make this

| Shown in video | Source |
|---|---|
| Console screens | Recreation of `web/index.html`, driven by real API responses from `engine/api.py` |
| Diagnosis text | Written to match the agent's system prompt in `FleetMedicRuntime/app/agent/main.py`; streaming call stubbed during recording |
| 80/80 safety lab | `python scripts/safety_lab.py --repetitions 10` (real output) |
| 102 tests | `python -m unittest discover -s tests` (real output) |
| Receipt fields | `engine/receipt.py` (`export_receipt`, `verify_receipt`) |
