# Deploying the FleetMedic judge demo

Everything needed to put a **working, judge-accessible build** online.

There are two levels, and they differ only in whether a **real model** answers:

| Mode | Judges need AWS? | Diagnosis | Badge |
|---|---|---|---|
| Fastest (Option A) | No | Labelled rule engine, **not** a model call | `DEMO MODE — RULES` |
| **Real model (Option D)** | **No** | **Real Amazon Bedrock / AgentCore output** | `LIVE — AMAZON BEDROCK` |

Use **Option D** if you want judges to test the real thing: the server holds the
IAM permission, judges just get a URL, and a cost guard caps spend.

The recovery workflow stays explicitly simulated in both modes, and no customer
AWS resource is ever modified. Diagnosis is always advisory.

---

## Option A — Render free tier (fastest; demo rule engine only)

1. Sign in at <https://render.com> and connect your GitHub account.
2. **New +** → **Blueprint** → choose `RANJITHROSAN17/FleetMedic`.
3. Render reads [`render.yaml`](render.yaml) automatically. Click **Apply**.
4. Wait for the first build, then copy the URL, e.g.
   `https://fleetmedic-demo.onrender.com`.
5. Check `https://<your-url>/health` returns `"diagnosis_mode":"demo-rules"`.

Free instances sleep after inactivity, so the **first load may take ~50s**.
Put that note in your submission form so judges don't think it is broken.

## Option E — one command (fastest path to a real-model URL)

If the AWS CLI is configured and Docker is running:

```bash
./scripts/deploy_aws.sh --dry-run     # prints every action, changes nothing
./scripts/deploy_aws.sh               # creates roles, ECR, image, App Runner service
```

It creates a Bedrock-only instance role (no stored keys), builds and pushes the
image, creates the App Runner service, waits for `RUNNING`, then prints the URL
and verifies `/health` reports `"diagnosis_mode":"bedrock"`.

If `/health` still says `demo-rules`, Bedrock is not reachable from the instance:
almost always the model is not enabled for that region. Enable model access in
the Bedrock console, then re-run.

App Runner bills hourly while running. Stop the charges when judging ends:

```bash
./scripts/deploy_aws.sh --teardown
```

---

## Option D — REAL model, judges need no AWS account (recommended)

This is the setup that lets a judge click a URL and get **real Amazon Bedrock
output**, while the bill stays yours and capped.

The trick: the server calls Bedrock using an **IAM role**, never a stored key.
Judges never see or need credentials.

### D1 — AWS App Runner (builds from this repo, IAM role, HTTPS URL)

1. Create the instance role and attach [`infra/instance-role-policy.json`](infra/instance-role-policy.json)
   (replace `ACCOUNT_ID` / `REGION`). That policy allows *only* invoking your one
   diagnosis Runtime or the one Bedrock model — no S3, no EC2, no IAM writes.
2. App Runner → **Create service** → Source: GitHub → this repo, branch `main`.
3. Configuration source: **Use a configuration file** → [`apprunner.yaml`](apprunner.yaml).
4. Security → **Instance role**: the role from step 1.
5. In `apprunner.yaml`, uncomment **one** of:
   - `FLEETMEDIC_BEDROCK_MODEL` → calls Bedrock Converse directly, **or**
   - `FLEETMEDIC_RUNTIME_ARN` → calls your deployed AgentCore Runtime (Strands).
6. Deploy, then confirm `https://<service>/health` shows
   `"diagnosis_mode":"bedrock"` (or `"agentcore"`).

### D2 — Any Docker host with credentials (Render paid, Fly, ECS, Cloud Run)

Use the `Dockerfile`. Set `FLEETMEDIC_BEDROCK_MODEL` + `AWS_REGION` and supply
credentials as **platform secrets** (cloud IAM role, or instance profile — avoid
long-lived keys if the platform offers roles). Uncomment the mode-2 block in
[`render.yaml`](render.yaml) if you stay on Render.

> **Render's free tier cannot do this** — free instances have no IAM role, so the
> server can't call Bedrock. Free tier = demo rule engine only.

### What judges see

- Badge reads **LIVE — AMAZON BEDROCK** and `/health` reports the mode.
- Each diagnosis shows a `_VERIFIED` marker with the model ID and token counts.
- Rate limit: `FLEETMEDIC_MAX_MODEL_CALLS_PER_CLIENT` per window (default 5/hour)
  and `FLEETMEDIC_MAX_MODEL_CALLS_PER_DAY` globally (default 300). Exhausted
  calls return HTTP 429 with a readable message — it does not fail silently.

### Cost maths (do this before you publish)

With `amazon.nova-lite-v1:0`, 300 calls/day at ~400 output tokens is on the order
of **cents per day**. Set `FLEETMEDIC_MAX_MODEL_CALLS_PER_DAY` to a number whose
worst case you are happy to pay, and put an AWS Budget *alert* on the account.
Reports in your submission should use the real numbers you observe, not a guess.

### Honest limitation

The guard is **in-process**: a per-client rolling window plus a global daily
ceiling. On a single instance that is a real cap. It is not a distributed rate
limiter and does not survive horizontal scaling. The server also cannot verify
who is calling: `X-Demo-Actor` is not authentication. Publish only synthetic data.

---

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
