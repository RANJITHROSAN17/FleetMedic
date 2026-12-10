"""The setup checker and guide must stay truthful and never leak secrets.

Real mode is the part a judge or the owner is most likely to get stuck on, and
the failure mode is bad advice (or a printed credential). These tests pin the
properties that matter:

  - the checker runs and gives actionable guidance when nothing is configured;
  - it never prints the access key id, secret, or the full account number;
  - it fails closed with a non-zero exit code;
  - the guide documents every environment variable the code actually reads.
"""
import importlib.util
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check_aws_setup.py"
GUIDE = ROOT / "AWS_SETUP.md"

# Variables with no credentials set, so the checker takes its "nothing here" path.
CLEAN_ENV = {
    "PATH": os.environ.get("PATH", ""),
    "HOME": os.environ.get("HOME", "/tmp"),
    "PYTHONPATH": str(ROOT),
}


def run_checker(args=(), env=None):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True, text=True, env=env or CLEAN_ENV, timeout=120,
    )


class SetupCheckerTests(unittest.TestCase):
    def test_script_is_valid_python(self):
        proc = subprocess.run([sys.executable, "-m", "py_compile", str(SCRIPT)],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_help_works(self):
        proc = run_checker(["--help"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("--probe", proc.stdout)

    def test_without_credentials_it_fails_closed_with_guidance(self):
        proc = run_checker()
        self.assertEqual(proc.returncode, 1, "must exit non-zero when not ready")
        out = proc.stdout
        self.assertIn("AWS identity", out)
        # The guidance must name a concrete, followable action.
        self.assertIn("aws configure", out)
        self.assertIn("IAM", out)
        self.assertIn("AWS_SETUP.md", out)

    def test_region_is_advice_not_a_blocker(self):
        """Launchers default the region, so a missing one must warn, not fail.

        It was FAIL, which sent people chasing a setting that is not required.
        """
        env = {k: v for k, v in CLEAN_ENV.items()}
        env.pop("AWS_REGION", None)
        env.pop("AWS_DEFAULT_REGION", None)
        proc = run_checker(env=env)
        self.assertIn("[warn] Region", proc.stdout)
        self.assertNotIn("[FAIL] Region", proc.stdout)
        self.assertIn("will default to ap-southeast-2", proc.stdout)

    def test_missing_credentials_is_still_the_blocker(self):
        """Region being advisory must not soften the real requirement."""
        env = {k: v for k, v in CLEAN_ENV.items()}
        env.pop("AWS_REGION", None)
        proc = run_checker(env=env)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("[FAIL] AWS identity", proc.stdout)

    def test_it_reports_region_source(self):
        env = dict(CLEAN_ENV, AWS_REGION="us-east-1")
        proc = run_checker(env=env)
        self.assertIn("us-east-1", proc.stdout)
        self.assertIn("from AWS_REGION", proc.stdout)

    def test_flag_region_overrides_env_and_warns(self):
        env = dict(CLEAN_ENV, AWS_REGION="eu-central-1")
        proc = run_checker(["--region", "us-east-1"], env=env)
        self.assertIn("from --region", proc.stdout)
        self.assertIn("ignored", proc.stdout, "a conflicting AWS_REGION should be called out")

    def test_never_prints_secret_material(self):
        """Even with keys present, only the variable NAME may be echoed."""
        fake_id = "AKIAIOSFODNN7EXAMPLQ"
        fake_secret = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY1234"
        env = dict(CLEAN_ENV,
                   AWS_ACCESS_KEY_ID=fake_id,
                   AWS_SECRET_ACCESS_KEY=fake_secret,
                   AWS_REGION="us-east-1",
                   AWS_DEFAULT_REGION="us-east-1")
        proc = run_checker(env=env)
        combined = proc.stdout + proc.stderr
        self.assertNotIn(fake_id, combined, "access key id must never be printed")
        self.assertNotIn(fake_secret, combined, "secret key must never be printed")
        # It may say which variable is set.
        self.assertIn("AWS_ACCESS_KEY_ID", combined)

    def test_account_id_is_truncated(self):
        """Only the last 4 digits of an account id may appear."""
        src = SCRIPT.read_text()
        self.assertIn("account[-4:]", src,
                      "the account id must be truncated before printing")

    def test_no_hardcoded_credentials(self):
        src = SCRIPT.read_text()
        self.assertIsNone(re.search(r"AKIA[0-9A-Z]{16}", src))
        self.assertIsNone(re.search(r"aws_secret_access_key\s*=\s*['\"]", src))


class SetupGuideTests(unittest.TestCase):
    def test_guide_exists(self):
        self.assertTrue(GUIDE.exists(), "AWS_SETUP.md is missing")

    def test_guide_documents_every_variable_the_code_reads(self):
        guide = GUIDE.read_text()
        for var in ("AWS_REGION", "AWS_PROFILE", "FLEETMEDIC_BEDROCK_MODEL",
                    "FLEETMEDIC_RUNTIME_ARN", "AWS_ACCESS_KEY_ID",
                    "AWS_SECRET_ACCESS_KEY"):
            self.assertIn(var, guide, f"AWS_SETUP.md must document {var}")

    def test_guide_says_where_to_click_for_model_access(self):
        guide = GUIDE.read_text()
        self.assertIn("Model access", guide)
        self.assertIn("Enable specific models", guide)
        # Region scope is the subtle part people get wrong.
        self.assertIn("per region", guide.lower())

    def test_guide_covers_the_common_failures(self):
        guide = GUIDE.read_text()
        for symptom in ("Unable to locate credentials", "bedrock:InvokeModel",
                        "not available", "demo-rules"):
            self.assertIn(symptom, guide, f"troubleshooting must cover {symptom!r}")

    def test_guide_does_not_overclaim(self):
        guide = GUIDE.read_text()
        # It must keep the real/simulated distinction and avoid impact claims.
        self.assertIn("Simulated", guide)
        self.assertIn("not real auth", guide.lower())
        for banned in (r"MTTR\s*[:=]\s*\d", r"ROI\s*[:=]\s*\d", r"\$\s?\d[\d,]*\s*(?:saved|saving)"):
            self.assertIsNone(re.search(banned, guide, re.I))

    def test_launchers_offer_check_mode(self):
        for name in ("run-real.cmd", "run-real.sh"):
            text = (ROOT / name).read_text(errors="replace")
            self.assertIn("--check", text, f"{name} should support --check")
            self.assertIn("check_aws_setup.py", text)


if __name__ == "__main__":
    unittest.main()
