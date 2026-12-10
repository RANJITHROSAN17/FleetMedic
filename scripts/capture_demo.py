"""Capture the live API responses the demo video renders.

The video must not show numbers anyone typed in. This script drives the real
app through its real endpoints and saves each response, so the renderer can
only display what the code actually returned.

Run it with the server up:

    FLEETMEDIC_DEMO_MODE=1 FLEETMEDIC_ALLOW_RESET=1 \
        .venv/bin/python -m uvicorn engine.api:app --port 8010 &
    python scripts/capture_demo.py --base http://127.0.0.1:8010 --out demo_video/capture

Every field the video shows comes from these files; re-running this against a
live AWS deployment would show a real model call instead of the rule engine,
with no change to the renderer.
"""
import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

OPERATOR = "a-operator"
APPROVER = "a-approver"
OTHER_TENANT = "b-operator"


class Client:
    def __init__(self, base):
        self.base = base.rstrip("/")

    def call(self, path, method="GET", actor=None):
        """Return (status, parsed body) without raising on 403."""
        request = urllib.request.Request(self.base + path, method=method)
        if actor:
            request.add_header("X-Demo-Actor", actor)
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = response.read()
                status = response.status
        except urllib.error.HTTPError as error:
            raw = error.read()
            status = error.code
        try:
            body = json.loads(raw)
        except json.JSONDecodeError:
            body = {"raw": raw.decode("utf-8", "replace")}
        return status, body


def save(folder, name, payload):
    path = Path(folder) / f"{name}.json"
    path.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    print(f"  {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8010")
    parser.add_argument("--out", default="demo_video/capture")
    args = parser.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    client = Client(args.base)

    status, health = client.call("/health")
    print(f"/health -> {status}")
    save(out, "health", health)

    status, reset = client.call("/local-admin/reset", method="POST")
    print(f"/local-admin/reset -> {status}")
    save(out, "reset", reset)

    status, trigger = client.call("/incidents", method="POST", actor=OPERATOR)
    print(f"/incidents -> {status}")
    save(out, "trigger", trigger)
    if status != 200:
        print(f"could not create an incident: {trigger}", file=sys.stderr)
        return 1

    incident = trigger["incident_id"]
    (out / "incident_id.txt").write_text(incident + "\n", encoding="utf-8")
    print(f"  incident {incident}")

    for name, path, method, actor in [
        ("incident", f"/incidents/{incident}", "GET", OPERATOR),
        ("diagnose", f"/incidents/{incident}/diagnose", "POST", OPERATOR),
        ("proposal", f"/incidents/{incident}/proposal", "POST", OPERATOR),
    ]:
        status, body = client.call(path, method=method, actor=actor)
        print(f"{path} -> {status}")
        save(out, name, body)

    proposal = json.loads((out / "proposal.json").read_text())["proposal_id"]

    # The refusal is the point of the scene, so capture the 403 as evidence.
    status, body = client.call(f"/proposals/{proposal}/approve", method="POST",
                               actor=OPERATOR)
    print(f"same-actor approve -> {status} (expected 403)")
    save(out, "same_actor", {"status": status, **body})

    status, body = client.call(f"/proposals/{proposal}/approve", method="POST",
                               actor=APPROVER)
    print(f"approve as {APPROVER} -> {status}")
    save(out, "approve", body)

    status, body = client.call(f"/proposals/{proposal}/execute", method="POST",
                               actor=OPERATOR)
    print(f"execute -> {status}")
    save(out, "execute", body)

    status, body = client.call(f"/incidents/{incident}/receipt", actor=OPERATOR)
    print(f"receipt -> {status}")
    save(out, "receipt", body)

    status, body = client.call(f"/incidents/{incident}", actor=OTHER_TENANT)
    print(f"cross-tenant read -> {status} (expected 403)")
    save(out, "cross_tenant", {"status": status, **body})

    print("\nCaptured. Render with:")
    print(f"  python scripts/render_demo_video.py --capture {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
