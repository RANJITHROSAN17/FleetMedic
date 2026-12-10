"""Tell the user exactly what is missing before they try to run real mode.

"Set AWS_PROFILE=your-profile" is useless advice if you do not know what a
profile is or where to get one. This script inspects the machine and reports,
step by step, what is already fine and what needs doing — with the exact place
to do it.

It is read-only: it calls STS to resolve your identity and Bedrock to list
models, and makes at most one tiny paid inference call when you ask it to.
It never modifies your AWS account, writes no files, and prints no secrets.

Usage
    python scripts/check_aws_setup.py              # checks only, no paid call
    python scripts/check_aws_setup.py --probe      # also send a ~1 cent prompt
    python scripts/check_aws_setup.py --region us-east-1
    python scripts/check_aws_setup.py --model us.amazon.nova-lite-v1:0

Exit codes
    0  everything needed for real mode is in place
    1  something is missing or failing (the output says what to do)
"""
import argparse
import os
import sys

OK, BAD, WARN = "PASS", "FAIL", "WARN"

# Must match the default in serve.py / run-real.sh / run-real.cmd.
DEFAULT_REGION = "ap-southeast-2"

# Model IDs that work with the Converse API, with the regions AWS documents
# them for. Cross-region prefixes route to the nearest region in the geography.
KNOWN_MODELS = [
    ("amazon.nova-lite-v1:0", "in-region; cheapest Nova tier"),
    ("us.amazon.nova-lite-v1:0", "US cross-region (us-east-1, us-east-2, us-west-2)"),
    ("eu.amazon.nova-lite-v1:0", "EU cross-region (eu-central-1, eu-west-1, eu-north-1, eu-west-3)"),
    ("apac.amazon.nova-lite-v1:0", "APAC cross-region (ap-southeast-2, ap-northeast-1, ...)"),
    ("amazon.nova-pro-v1:0", "stronger, more expensive"),
    ("anthropic.claude-3-5-haiku-20241022-v1:0", "Anthropic alternative, needs its own model access"),
]

REGION_HINT = """Common Bedrock regions:
    us-east-1        N. Virginia      widest model availability
    us-west-2        Oregon
    eu-central-1     Frankfurt
    ap-southeast-2   Sydney           (FleetMedic's default)
    ap-south-1       Mumbai"""


class Report:
    def __init__(self):
        self.rows = []

    def add(self, status, label, detail="", fix=""):
        self.rows.append((status, label, detail, fix))

    def ok(self, label, detail=""):
        self.add(OK, label, detail)

    def bad(self, label, detail="", fix=""):
        self.add(BAD, label, detail, fix)

    def warn(self, label, detail="", fix=""):
        self.add(WARN, label, detail, fix)

    def failed(self):
        return any(r[0] == BAD for r in self.rows)

    def render(self):
        width = max((len(r[1]) for r in self.rows), default=10)
        for status, label, detail, fix in self.rows:
            mark = {OK: "[ok]  ", BAD: "[FAIL]", WARN: "[warn]"}[status]
            line = f"{mark} {label.ljust(width)}"
            if detail:
                line += f"  {detail}"
            print(line)
            if fix:
                for f in fix.splitlines():
                    print(f"         {f}")


def check_sdk(rep):
    try:
        import boto3  # noqa: F401
        import botocore
        rep.ok("AWS SDK (boto3)", f"boto3 {boto3.__version__}")
        return True
    except ImportError:
        rep.bad(
            "AWS SDK (boto3)",
            "not installed",
            "Install it, then re-run:\n"
            "    pip install -r requirements.txt\n"
            "(run-real.cmd/run-demo.cmd install it automatically)",
        )
        return False


def check_region(rep, region, source):
    env_region = os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION")
    if source == "flag":
        rep.ok("Region", f"{region}  (from --region)")
        if env_region and env_region != region:
            rep.warn("Region", f"AWS_REGION={env_region} is also set and will be ignored by this check",
                     "run-real.cmd/run-real.sh use AWS_REGION, so keep the two consistent.")
        return True
    if env_region:
        rep.ok("Region", f"{env_region}  (from {'AWS_REGION' if os.getenv('AWS_REGION') else 'AWS_DEFAULT_REGION'})")
        return True
    # Not a blocker: every launcher and serve.py default to a region. Flagging
    # this as FAIL sent people chasing a setting that is not required.
    rep.warn(
        "Region",
        f"not set - will default to {DEFAULT_REGION}",
        "Optional, but worth setting so the model and region cannot disagree:\n"
        "    Windows:       set AWS_REGION=us-east-1\n"
        "    macOS/Linux:   export AWS_REGION=us-east-1\n" + REGION_HINT,
    )
    return True


def check_credentials(rep):
    """Resolve the identity the SDK would actually use."""
    import boto3

    keys = {
        "AWS_ACCESS_KEY_ID": os.getenv("AWS_ACCESS_KEY_ID"),
        "AWS_PROFILE": os.getenv("AWS_PROFILE"),
        "AWS_SESSION_TOKEN": os.getenv("AWS_SESSION_TOKEN"),
        "AWS_ROLE_ARN": os.getenv("AWS_ROLE_ARN"),
        "AWS_CONTAINER_CREDENTIALS_RELATIVE_URI": os.getenv("AWS_CONTAINER_CREDENTIALS_RELATIVE_URI"),
    }
    present = [k for k, v in keys.items() if v]
    cred_file = os.path.expanduser("~/.aws/credentials")
    shares_file = os.path.exists(cred_file)
    if present:
        rep.ok("Credential source", "env var(s): " + ", ".join(present))
    elif shares_file:
        rep.ok("Credential source", f"~/.aws/credentials exists" +
               (f" (profile: {os.getenv('AWS_PROFILE')})" if os.getenv("AWS_PROFILE") else ""))
    else:
        rep.warn("Credential source", "nothing obvious in env or ~/.aws/credentials",
                 "An instance/SSO role may still work; the identity check below is authoritative.")

    try:
        sts = boto3.client("sts")
        ident = sts.get_caller_identity()
        arn = ident.get("Arn", "")
        account = ident.get("Account", "")
        # Never print the full account id.
        rep.ok("AWS identity", f"account ...{account[-4:]}  arn type: {arn.split('/')[0]}")
        return True
    except Exception as exc:  # noqa: BLE001 - message only, no secrets
        msg = str(exc).split("\n")[0][:120]
        rep.bad(
            "AWS identity",
            f"could not resolve: {msg}",
            "Credentials are missing or invalid. Pick ONE of these:\n"
            "  A) AWS CLI (easiest):\n"
            "       aws configure\n"
            "       -> paste Access key ID + Secret access key + region\n"
            "       -> creates ~/.aws/credentials; boto3 picks it up automatically\n"
            "     Get keys at: AWS console > IAM > Users > <you> >\n"
            "       Security credentials > Create access key >\n"
            "       choose 'Command Line Interface (CLI)'\n"
            "  B) IAM Identity Center (better for orgs):\n"
            "       aws configure sso\n"
            "       aws sso login --profile <name>\n"
            "       set AWS_PROFILE=<name>\n"
            "  C) Env vars (quickest, least safe - do not commit them):\n"
            "       Windows:      set AWS_ACCESS_KEY_ID=...\n"
            "                     set AWS_SECRET_ACCESS_KEY=...\n"
            "       macOS/Linux:  export AWS_ACCESS_KEY_ID=...\n"
            "                     export AWS_SECRET_ACCESS_KEY=...\n"
            "Docs: https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-files.html",
        )
        return False


def check_model_access(rep, model, region, probe):
    """Model access is per-region and is the most common real-mode blocker."""
    import boto3

    try:
        client = boto3.client("bedrock", region_name=region)
        resp = client.list_foundation_models()
        available = {m["modelId"] for m in resp.get("modelSummaries", [])}
    except Exception as exc:  # noqa: BLE001
        msg = str(exc).split("\n")[0][:120]
        rep.warn(
            "Model catalogue",
            f"could not list models: {msg}",
            "This needs bedrock:ListFoundationModels and a real Bedrock region.\n"
            "It is only advisory - the invoke check below is what matters.",
        )
        available = None

    if available is not None:
        if model in available:
            rep.ok("Model listed", model)
        else:
            # A cross-region id (us./eu./apac.) is not a base model id.
            base = model.split(".", 1)[1] if model[:3] in ("us.", "eu.") or model[:5] == "apac." else model
            if base in available:
                rep.ok("Model listed", f"{model}  (cross-region profile of {base})")
            else:
                rep.bad(
                    "Model listed",
                    f"{model} is not available in {region}",
                    "Either enable it, or use a model this region has.\n"
                    "Enable model access: AWS console > Bedrock > left nav 'Model access'\n"
                    "  (some regions: Bedrock configurations > Model access)\n"
                    "  > 'Enable specific models' > tick the model > Next > Submit\n"
                    "Grant is usually immediate for Amazon's own Nova models.\n\n"
                    "Model IDs that work with this app:\n"
                    + "\n".join(f"    {mid:<48} {note}" for mid, note in KNOWN_MODELS),
                )
                return False

    if probe:
        try:
            rt = boto3.client("bedrock-runtime", region_name=region)
            out = rt.converse(
                modelId=model,
                messages=[{"role": "user", "content": [{"text": "Reply with the single word: ready"}]}],
                inferenceConfig={"maxTokens": 8},
            )
            text = ""
            for block in out["output"]["message"]["content"]:
                text += block.get("text", "")
            usage = out.get("usage", {})
            rep.ok("Live inference", f"model replied {text.strip()[:20]!r}  tokens={usage}")
            return True
        except Exception as exc:  # noqa: BLE001
            msg = str(exc).split("\n")[0][:160]
            rep.bad(
                "Live inference",
                f"call failed: {msg}",
                "Most likely causes, in order:\n"
                "  1. Model access not granted for THIS region (see 'Model listed' above)\n"
                "  2. Missing permission: bedrock:InvokeModel on the model ARN\n"
                "  3. The model id is wrong for this region (cross-region prefixes\n"
                "     are us./eu./apac. - check the 'Model listed' line)\n"
                "  4. A Service Control Policy or explicit Deny on the account",
            )
            return False
    return True


def main():
    ap = argparse.ArgumentParser(description="Check everything real mode needs.")
    ap.add_argument("--region", default=None,
                    help="Bedrock region; defaults to AWS_REGION or ap-southeast-2")
    ap.add_argument("--model", default=os.getenv("FLEETMEDIC_BEDROCK_MODEL") or "amazon.nova-lite-v1:0")
    ap.add_argument("--probe", action="store_true", help="also send one tiny paid request (~1 cent)")
    args = ap.parse_args()
    region_source = "flag" if args.region else "default"
    if not args.region:
        args.region = os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or DEFAULT_REGION

    print("FleetMedic - real-mode setup check")
    print("=" * 60)
    rep = Report()

    if not check_sdk(rep):
        rep.render()
        print("\nCannot continue without the AWS SDK.")
        return 1

    check_region(rep, args.region, region_source)
    have_creds = check_credentials(rep)

    if have_creds:
        check_model_access(rep, args.model, args.region, args.probe)
    else:
        rep.warn("Model access", "not checked - fix credentials first")

    rep.render()
    print()

    if rep.failed():
        print("Not ready. Fix the FAIL lines above, then run this again.")
        print("More detail: AWS_SETUP.md")
        return 1

    print("Ready for real mode. Start it with:")
    print(f"  Windows:      set FLEETMEDIC_BEDROCK_MODEL={args.model}")
    print(f"                set AWS_REGION={args.region}")
    print(f"                run-real.cmd")
    print(f"  macOS/Linux:  export FLEETMEDIC_BEDROCK_MODEL={args.model}")
    print(f"                export AWS_REGION={args.region}")
    print(f"                ./run-real.sh")
    if not args.probe:
        print()
        print("Tip: add --probe to send one ~1 cent request and prove inference works.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
