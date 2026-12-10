# FleetMedic demo video — submission assets

A 2:48 narrated walkthrough of the demo path (Track 1: Run Your MSP Better).

| File | Purpose |
|---|---|
| `fleetmedic_demo.mp4` | Final video, 1920×1080, 30 fps, H.264 + AAC narration. **Not committed** (large binary) — see Drive link below. |
| `fleetmedic_thumbnail.png` | YouTube thumbnail, 1280×720. |
| `fleetmedic_demo.srt` | English captions, generated from the same scene timings as the video. |
| `youtube_kit.md` | Title options, full description, tags, upload settings. |

## How this video was made

It is **not** a screen recording — this environment has no browser. The video is
rendered from **real captured API responses**:

```bash
# 1. run the app
FLEETMEDIC_DEMO_MODE=1 FLEETMEDIC_ALLOW_RESET=1 \
    .venv/bin/python -m uvicorn engine.api:app --port 8010 &

# 2. drive it through every endpoint and save what came back
python scripts/capture_demo.py --base http://127.0.0.1:8010 --out demo_video/capture

# 3. render frames from those files
python scripts/render_demo_video.py --capture demo_video/capture \
    --out demo_video/fleetmedic_demo.mp4 --srt demo_video/fleetmedic_demo.srt
```

Every value on screen — the incident id, the 35% error rate, the 20 alerts, the
proposal hash, the 403s, the receipt checksum, the 80/80 total — is read from
`demo_video/capture/*.json` at render time. `tests/test_demo_video.py` asserts this: it
fails if an incident id, proposal id or SHA-256 digest appears literally in the
renderer, and it re-checks each spoken claim against the captured run.

That is why the narration says *"this is refused with a 403"* rather than
describing what should happen — the 403 was captured first.

## Accuracy notes

- **The diagnosis shown is not a live model call, and the video says so out
  loud.** The frame states `DEMO MODE — NO AWS` and the response's own
  `source` field reads `DEMO RULE ENGINE (no model call, no AWS)`; the voiceover
  explains that credentials were unavailable. `model_called: false` is visible
  on screen.
- To record the real path, deploy with `FLEETMEDIC_BEDROCK_MODEL` or
  `FLEETMEDIC_RUNTIME_ARN` set (see `DEPLOY.md` Option D), then re-run capture
  and render. Nothing in the renderer changes: it displays whatever
  `/diagnose` returned, so `model_called: true` and the Bedrock source string
  would appear automatically.
- The console layout mirrors `web/index.html` but is drawn, not filmed.
- Every limitation on camera matches `README.md` and `SUBMISSION_CHECKLIST.md`:
  demo personas are not authentication, telemetry is synthetic, remediation is
  simulated, and the receipt checksum is integrity-only, not a signature. No
  MTTR, savings or ROI claim is made.

## Where the MP4 is

Google Drive: **`fleetmedic_demo.mp4`**.
Upload that file to YouTube as **Public**, or **Unlisted with no password**.

## Chapter map

Times are generated from the same scene durations the renderer uses
(`--srt` writes them), so this table cannot drift from the file.

| Time | Section |
|---|---|
| 00:00 | Hook — what an MSP loses when the reasoning disappears |
| 00:16 | Evidence → reviewed action → verified outcome |
| 00:30 | Synthetic checkout incident: 22 evidence records |
| 00:42 | **Where Amazon Bedrock is called** — the only crossing into AWS |
| 01:03 | Advisory diagnosis, evidence cited, `model_called: false` |
| 01:18 | Hashed proposal |
| 01:31 | Same-actor approval refused with 403 |
| 01:44 | Separate approver → guarded execution → RESOLVED |
| 01:55 | Incident receipt and its SHA-256 checksum |
| 02:13 | Cross-tenant read refused |
| 02:24 | Safety lab: 8 scenarios × 10 repetitions = 80/80 |
| 02:33 | What this is not |
| 02:41 | End card |

Total **2:48**.

## Reproducing the numbers shown

```bash
python -m unittest discover -s tests            # Ran 116 tests ... OK
python scripts/safety_lab.py --repetitions 10   # Scenarios passed: 80 / 80
```

No AWS account is needed for either command; both operate on the in-process
simulator.
