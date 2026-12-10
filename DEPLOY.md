# Deploying the FleetMedic judge demo

This directory contains everything needed to put a **working, judge-accessible
build** online. It runs with **no AWS account, no credentials and no secrets**.

> The demo is a simulation. It uses synthetic tenants, a labelled rule-based
> "diagnosis" (clearly marked as *not* a model call), and never touches real
> customer infrastructure. When you supply a real AgentCore Runtime ARN, the
> app automatically switches to the real AgentCore + Strands + Bedrock path.

---

## Option A — Render (recommended, free tier, ~5 minutes)

1. Sign in at <https://render.com> and connect your GitHub account.
2. **New +** → **Blueprint** → choose `RANJITHROSAN17/FleetMedic`.
3. Render reads [`render.yaml`](render.yaml) automatically. Click **Apply**.
4. Wait for the first build, then copy the URL, e.g.
   `https://fleetmedic-demo.onrender.com`.
5. Check `https://<your-url>/health` returns `"diagnosis_mode":"demo-rules"`.

Free instances sleep after inactivity, so the **first load may take ~50s**.
Put that note in your submission form so judges don't think it is broken.

## Option B — Any Docker host (Fly.io, Railway, Cloud Run, ECS…)

```bash
docker build -t fleetmedic-demo .
docker run -p 8000:8000 -e FLEETMEDIC_DEMO_MODE=1 fleetmedic-demo
```

The container binds `0.0.0.0`, honours `$PORT`, seeds a fresh synthetic
database at boot and exposes `GET /health`.

## Option C — Run locally (any OS, no AWS)

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
FLEETMEDIC_DEMO_MODE=1 python serve.py
```

Open <http://127.0.0.1:8000>.

---

## Judge walkthrough (what to click, in order)

| Step | Button | What it proves |
|---|---|---|
| 1 | **Create incident** | Synthetic deploy + 20 alert records seeded |
| 2 | **Run diagnosis** | Advisory diagnosis — the badge says whether it came from AgentCore or the demo rule engine |
| 3 | **Create proposal** → **Approve as demo approver** → **Execute simulation** | Separation of duties, action integrity, approval expiry |
| 4 | **Check tenant B** → **View evidence receipt** | Tenant isolation is intact; checksum-protected receipt |

`POST /local-admin/reset` restarts the walkthrough at any time.

**Try to break it** (these are the interesting demos):

- Click **Execute simulation** *before* approving → denied.
- Approve using the same persona that created the proposal → denied
  (separation of duties).
- Create an incident, then create a second one → the first is no longer
  executable because preconditions changed.

---

## Honest limitations (do not remove from the submission)

- `X-Demo-Actor` headers are **not authentication**. The public demo is
  acceptable only because it holds solely synthetic data and can mutate
  nothing outside its own SQLite file.
- All evidence, recovery and verification are simulated.
- The receipt uses an unkeyed SHA-256 checksum — it detects accidental
  tampering, it is **not** a signature and proves no authorship.
- The demo rule engine is deterministic, not a language model, and every
  response says so.
- Do **not** put real customer data, AWS credentials or secrets into this
  deployment.

## Enabling the real model path

Set `FLEETMEDIC_RUNTIME_ARN` (the full AgentCore Runtime ARN) plus AWS
credentials with permission to invoke it. The app will then use
`engine/runtime_client.py` and the UI badge switches to `AGENTCORE + BEDROCK`.
Never expose long-lived AWS keys to a public URL; use a scoped role.
