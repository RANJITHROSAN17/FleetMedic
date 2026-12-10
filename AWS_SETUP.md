# Real mode: where every value comes from

Scenario A (demo) needs nothing. **Scenario B** needs three things:

| Thing | Where it comes from |
|---|---|
| **Credentials** | your AWS account — an IAM user, SSO profile, or env vars |
| **Region** | a region where Bedrock has the model you want |
| **Model ID** | a fixed string, e.g. `amazon.nova-lite-v1:0` |

Run this first — it checks all three and tells you what is missing:

```bat
.\run-real.cmd --check
```

or directly:

```bash
python scripts/check_aws_setup.py            # check only
python scripts/check_aws_setup.py --probe    # also send one ~1 cent request
```

The rest of this page explains each value and how to obtain it.

---

## 1. Credentials — the part that confuses people

`AWS_PROFILE=your-profile` is not a value you invent. It names a **profile** in
a config file on your PC, and you create that profile with the AWS CLI.

### Option A — AWS CLI, access keys (most common, works everywhere)

**Step 1. Get an access key.**

1. Sign in to <https://console.aws.amazon.com/>
2. Search for **IAM** → open it
3. Left nav → **Users** → click your user (or **Create user** first)
4. Tab **Security credentials**
5. **Create access key**
6. Choose **Command Line Interface (CLI)**, tick the confirmation, **Next**
7. Copy both values **now** — the secret is shown once:
   - `Access key ID` — looks like `AKIA...`
   - `Secret access key` — a long random string

> If you are the account **root** user, do not create keys for root. Create an
> IAM user and use that. Root keys cannot be restricted and are the single most
> dangerous credential in an AWS account.

**Step 2. Store them.** Install the AWS CLI
(<https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html>)
then:

```bash
aws configure
```

It asks four questions:

```
AWS Access Key ID [None]:       AKIA...            <- paste from step 1
AWS Secret Access Key [None]:   ...                <- paste from step 1
Default region name [None]:     us-east-1          <- pick from the table below
Default output format [None]:   json
```

This writes two files in your home directory:

```
Windows:      C:\Users\<you>\.aws\credentials
macOS/Linux:  ~/.aws/credentials
```

`boto3` — and therefore FleetMedic — reads them automatically. **You do not need
to set `AWS_PROFILE` at all** if you used `aws configure` with no profile name;
it becomes the `default` profile.

**Step 3. Give that identity permission to call Bedrock.**

Attaching `AmazonBedrockFullAccess` is the quickest way to get unblocked. It is
broader than FleetMedic needs — for the narrow policy, see
[`infra/instance-role-policy.json`](infra/instance-role-policy.json), which allows
invoking one model and denies `s3`, `ec2`, `iam` and `organizations`.

To attach the managed policy: IAM → Users → your user → **Add permissions** →
**Add permissions** → search `AmazonBedrockFullAccess` → attach.

### Option B — IAM Identity Center / SSO (better for organisations)

If your company uses SSO you will not have access keys. Use:

```bash
aws configure sso
# SSO session name, start URL and region come from your IT team
aws sso login --profile my-profile
```

Then tell FleetMedic to use it:

```bat
set AWS_PROFILE=my-profile
```

SSO credentials expire (typically after a few hours). When a call suddenly fails,
`aws sso login` again.

### Option C — environment variables (fastest, least safe)

```bat
set AWS_ACCESS_KEY_ID=AKIA...
set AWS_SECRET_ACCESS_KEY=...
```

Never commit these, never paste them into chat, never put them in a browser. If
one leaks, deactivate it in IAM → Users → Security credentials → *Access keys* →
**Deactivate**, then delete it. `scripts/check_aws_setup.py` prints only which
variables are set — never their values.

---

## 2. Region — must have the model

Bedrock model availability is **per region**. Picking a region that lacks your
model is the single most common cause of `503` from real mode.

> **The region is optional.** Every launcher and `serve.py` default to
> `ap-southeast-2`. The setup check warns if it is unset rather than failing,
> because it is not required — but setting it explicitly is worth doing so the
> model and the region cannot disagree.

| Region | Code | Notes |
|---|---|---|
| N. Virginia | `us-east-1` | widest model availability; safest default |
| Oregon | `us-west-2` | good availability |
| Frankfurt | `eu-central-1` | EU data residency |
| Sydney | `ap-southeast-2` | FleetMedic's default |
| Mumbai | `ap-south-1` | |

```bat
set AWS_REGION=us-east-1
```

> Model access is granted **per region**. Enabling Nova in `us-east-1` does
> nothing for `ap-southeast-2`. If you change region, enable access there too.

---

## 3. Model ID — a fixed string, not something you look up

These work with this app. Set one:

```bat
set FLEETMEDIC_BEDROCK_MODEL=amazon.nova-lite-v1:0
```

| Model ID | Notes |
|---|---|
| `amazon.nova-lite-v1:0` | cheapest Nova; good default |
| `us.amazon.nova-lite-v1:0` | routes across US regions |
| `eu.amazon.nova-lite-v1:0` | routes across EU regions |
| `apac.amazon.nova-lite-v1:0` | routes across APAC regions |
| `amazon.nova-pro-v1:0` | stronger, costs more |
| `anthropic.claude-3-5-haiku-20241022-v1:0` | Anthropic alternative; needs its own model access |

The `us.` / `eu.` / `apac.` prefixes are **cross-region inference profiles**: one
call is served from whichever region in that geography has capacity. They are
often the easiest way to get a model working without chasing per-region access.

### Enable the model (do this once per region)

1. Open <https://console.aws.amazon.com/bedrock/>
2. **Switch to your target region** (top-right region selector) — this matters
3. Left nav → **Model access**
4. **Enable specific models** → tick **Nova Lite** (or your model) → **Next** → **Submit**
5. Refresh until the status reads **Access granted**

For Amazon's own Nova models the grant is usually immediate. Anthropic models may
ask for a use-case description.

---

## 4. Using AgentCore Runtime instead (optional)

There is a second real path. Instead of calling Bedrock directly, FleetMedic can
invoke an **AgentCore Runtime** that hosts a Strands agent. You need a deployed
runtime for this; you do not get one from `aws configure`.

```bat
set FLEETMEDIC_RUNTIME_ARN=arn:aws:bedrock-agentcore:REGION:ACCOUNT:runtime/NAME
```

Where the value comes from:

- If you deployed with `scripts/deploy_aws.sh`, the ARN is printed at the end.
- Otherwise: AWS console → **Bedrock** → **AgentCore** → **Runtimes** → open the
  runtime → copy its **ARN**.

Precedence, so you know which one wins: `FLEETMEDIC_RUNTIME_ARN` beats
`FLEETMEDIC_BEDROCK_MODEL`, which beats demo rules. If both are set, AgentCore
is used. The identity needs `bedrock-agentcore:InvokeAgentRuntime`.

If you do not have a runtime, ignore this section — direct Bedrock is simpler
and needs nothing beyond the three values above.

---

## Putting it together

```bat
cd FleetMedic-main
set FLEETMEDIC_BEDROCK_MODEL=amazon.nova-lite-v1:0
set AWS_REGION=us-east-1
.\run-real.cmd
```

`.\run-real.cmd` will, before starting the server:

1. find Python and install dependencies,
2. resolve your AWS identity and print the account suffix,
3. **probe the model with a tiny request** — so a permissions or model-access
   problem is caught *before* you start recording or demoing.

Only when all three succeed does it start the console. The badge must then read
**LIVE — AMAZON BEDROCK**.

Confirm independently:

```bash
curl -s http://127.0.0.1:8000/health
# {"status":"ok","mode":"SIMULATED","diagnosis_mode":"bedrock", ...}
```

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Unable to locate credentials` | nothing configured, or `AWS_PROFILE` names a profile that does not exist | `aws configure`, or `aws sso login --profile <name>` |
| `The security token included in the request is invalid` | wrong or expired keys | re-copy the key, or `aws sso login` again |
| `AccessDeniedException ... bedrock:InvokeModel` | identity lacks the permission | attach `AmazonBedrockFullAccess` |
| `ValidationException: The provided model identifier is invalid` | model id wrong for this region | try the `us.` / `apac.` prefix, or check the region |
| `ResourceNotFoundException ... model ... not available` | **model access not granted in this region** | enable it in the Bedrock console, in that region |
| `ThrottlingException` | rate limit on a new account | wait a minute, or request a quota increase |
| `/health` says `demo-rules` after starting real mode | no model env var reached the process | `set` them **in the same window** as the launcher |
| `Could not connect to the endpoint URL` | wrong region or no network egress | check `AWS_REGION`, try `us-east-1` |

`python scripts/check_aws_setup.py --probe` distinguishes most of these in one
run.

---

## What real mode does and does not do

Being precise here protects you from overclaiming:

- **Real:** the Amazon Bedrock model call that produces the diagnosis.
- **Simulated:** the remediation, the service it touches, and the verification
  step — they operate on an in-memory simulator, not your AWS resources.
- **Not authentication:** demo personas (`X-Demo-Actor`) are not real auth.
- **Read-only toward your account:** the app calls `bedrock-runtime` only. It
  creates, changes and deletes nothing in your AWS account.

Cost: a diagnosis is a few hundred tokens on Nova Lite — fractions of a cent.
`engine/guard.py` also caps paid calls at 5/hour per client and 300/day.
