"""The demo-vs-real report must stay honest and reproducible.

These tests exist because the report shows judges two columns of results. If the
script drifts, or silently starts inventing a real-path success, the submission
loses credibility. So the properties that matter are asserted directly:
  - the demo column always really runs, in demo mode, with no model called;
  - the real column never claims success it did not observe;
  - the report states its own scope and does not invent business metrics.
"""
import importlib
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

try:
    import fastapi  # noqa: F401
    import httpx    # noqa: F401
    HAVE_CLIENT = True
except ImportError:
    HAVE_CLIENT = False


@unittest.skipUnless(HAVE_CLIENT, "fastapi/httpx not installed")
class DemoVsRealTests(unittest.TestCase):
    def setUp(self):
        self._saved = dict(os.environ)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._saved)

    def _script(self):
        spec = importlib.util.spec_from_file_location(
            "demo_vs_real", ROOT / "scripts" / "demo_vs_real.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_demo_run_really_runs_in_demo_mode(self):
        mod = self._script()
        rec = mod.run_once("demo")
        self.assertEqual(rec["health"]["diagnosis_mode"], "demo-rules")
        self.assertEqual(rec["diagnose_status"], 200)
        # The whole point of demo mode: the model is never called.
        self.assertIs(rec["diagnose_body"]["model_called"], False)

    def test_demo_run_carries_the_real_evidence_volume(self):
        mod = self._script()
        rec = mod.run_once("demo")
        self.assertEqual(rec["evidence_count"], 22)
        self.assertIn("deployment", rec["evidence_types"])
        self.assertIn("health", rec["evidence_types"])
        self.assertIn("alert", rec["evidence_types"])

    def test_controls_run_when_diagnosis_succeeds(self):
        mod = self._script()
        rec = mod.run_once("demo")
        con = rec["controls"]
        self.assertEqual(con["propose_status"], 200)
        # Separation of duties must be enforced, not merely documented.
        self.assertEqual(con["self_approval_status"], 403)
        self.assertEqual(con["separate_approval_status"], 200)
        self.assertEqual(con["execute_status"], 200)
        self.assertEqual(con["execute_body"]["state"], "RESOLVED")
        # The receipt verifies with the project's own verifier.
        self.assertIs(con["receipt_valid"], True)

    def test_real_path_never_fabricates_success(self):
        """Without usable credentials it must report a non-200, not a fake result."""
        mod = self._script()
        for var in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_PROFILE",
                    "AWS_SESSION_TOKEN", "AWS_CONTAINER_CREDENTIALS_RELATIVE_URI",
                    "AWS_WEB_IDENTITY_TOKEN_FILE", "AWS_ROLE_ARN"):
            os.environ.pop(var, None)
        rec = mod.run_once("real")
        if rec["diagnose_status"] == 200:
            # Genuine credentials exist in this environment; the model must have
            # actually been called for that to be a success.
            self.assertIs(rec["diagnose_body"].get("model_called"), True)
        else:
            # Fail closed: an error status, and no diagnostic text presented.
            self.assertGreaterEqual(rec["diagnose_status"], 500)
            self.assertNotIn("diagnosis", rec["diagnose_body"])
            self.assertIn("controls", rec)
            self.assertIn("skipped", rec["controls"])

    def test_report_does_not_invent_business_metrics(self):
        """Mentioning a metric to disclaim it is fine; asserting a value is not."""
        md = (ROOT / "DEMO_VS_REAL.md").read_text()
        for metric in ("MTTR", "ROI"):
            for pattern in (rf"{metric}\s*[:=]\s*\d", rf"{metric}\s*(?:of|was|is)\s*\d"):
                self.assertIsNone(re.search(pattern, md, re.I),
                                  f"{metric} must never be given a numeric value")
        # And the scope disclaimer must actually be present.
        self.assertIn("No MTTR", md)
        # No invented currency figures either.
        self.assertIsNone(re.search(r"\$\s?\d[\d,.]*", md),
                          "no dollar figures may appear without a real cost run")


class RenderedReportTests(unittest.TestCase):
    """Checks on the committed report, so a stale version cannot ship."""

    def test_committed_report_exists_and_is_scoped(self):
        path = ROOT / "DEMO_VS_REAL.md"
        self.assertTrue(path.exists(), "run scripts/demo_vs_real.py and commit the report")
        text = path.read_text()
        self.assertIn("Nothing is asserted, estimated or copied from a plan", text)
        self.assertIn("no production traffic exists", text)

    def test_committed_report_matches_its_json(self):
        md = (ROOT / "DEMO_VS_REAL.md").read_text()
        data = json.loads((ROOT / "DEMO_VS_REAL.json").read_text())
        demo = next(r for r in data["runs"] if r["mode"] == "demo")
        self.assertEqual(demo["health"]["diagnosis_mode"], "demo-rules")
        # The checksum printed in the markdown is the one in the JSON.
        checksum = demo["controls"].get("receipt_sha256")
        if checksum:
            self.assertIn(checksum, md)
        # And the reported real-path status matches.
        real = next(r for r in data["runs"] if r["mode"] == "real")
        self.assertIn(str(real["diagnose_status"]), md)


if __name__ == "__main__":
    unittest.main()
