# FleetMedic demo video — submission assets

Assets for the ~3-minute hackathon demo video (Track 1: Run Your MSP Better).
The finished video is **2:13**, so everything reviewers need is inside the first
3 minutes.

| File | Purpose |
|---|---|
| `fleetmedic_demo.mp4` | Final video, 1920×1080, 30 fps, H.264 + AAC narration. **Not committed** (large binary) — see Drive link below. |
| `fleetmedic_thumbnail.png` | YouTube thumbnail, 1280×720. |
| `fleetmedic_demo.srt` | English captions to upload alongside the video. |
| `youtube_kit.md` | Title options, full description, tags, upload settings. |

## Where the MP4 is

Google Drive: **`fleetmedic_demo.mp4`** (uploaded from this folder).
Upload that file to YouTube as **Public**, or **Unlisted with no password**.

## What the video covers

| Time | Section |
|---|---|
| 00:00 | Hook — FleetMedic, Track 1 |
| 00:04 | The MSP problem: evidence, chat approvals, lost reasoning |
| 00:23 | Track/stack title card |
| 00:26 | Live console: create incident → 20 alerts → advisory AI diagnosis |
| 00:49 | Hashed proposal → separate-persona approval → guarded simulated rollback |
| 01:08 | Evidence receipt: events, checksum, and its stated limits |
| 01:23 | Safety lab: 8 adversarial scenarios × 10 repetitions = 80/80 |
| 01:46 | As-built architecture: one crossing into AWS, nothing touches customers |
| 01:59 | Honest limitations and next steps |
| 02:12 | End card with repository URL |

## Reproducing the numbers shown

```bash
python -m unittest discover -s tests            # Ran 14 tests ... OK
python scripts/safety_lab.py --repetitions 10   # Scenarios passed: 80 / 80
```

No AWS account is needed for either command; both operate on the in-memory simulator.

## Accuracy notes

- The console frames are a faithful recreation of `web/index.html`, driven by real
  responses from `engine/api.py` and real incident/approval/receipt logic in
  `engine/core.py` and `engine/receipt.py`.
- The AI diagnosis is real Amazon Bedrock AgentCore output in the product. During
  recording the runtime call was stubbed so the video is deterministic and costs
  nothing; the on-screen text mirrors the agent's system prompt in
  `FleetMedicRuntime/app/agent/main.py`.
- Every limitation stated on camera matches `README.md` and `SUBMISSION_READINESS.md`:
  header personas are not authentication, telemetry is synthetic, and the receipt
  checksum is integrity-only, not a signature. No MTTR or savings claim is made.
