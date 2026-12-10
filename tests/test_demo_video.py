"""The demo video must show what the code did, not what someone typed.

The previous recording admitted its model call was stubbed, which left a judge
unable to tell whether AWS was really used. The renderer reads every value from
JSON captured by `scripts/capture_demo.py`, so these tests assert that (a) the
renderer only uses data it was given, and (b) the capture still contains the
facts the narration states.
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAPTURE = ROOT / "demo_video" / "capture"
sys.path.insert(0, str(ROOT / "scripts"))

# Pillow is a video-rendering dependency, not a runtime one: the demo, the
# tests and CI all run without it. Importing the renderer must not turn a
# missing optional tool into a suite-wide failure, so the tests that need it
# skip instead.
try:
    import render_demo_video as render
    RENDERER_AVAILABLE = True
    RENDERER_ERROR = None
except ModuleNotFoundError as error:      # pragma: no cover - env dependent
    render = None
    RENDERER_AVAILABLE = False
    RENDERER_ERROR = error


def requires_renderer(test):
    return unittest.skipUnless(
        RENDERER_AVAILABLE,
        f"video renderer unavailable ({RENDERER_ERROR}); "
        f"install with: pip install -r requirements-video.txt")(test)


@unittest.skipUnless(CAPTURE.exists(), "no captured run in capture/")
class CaptureMatchesNarration(unittest.TestCase):
    """Every claim spoken in the video is checked against the captured run."""

    @classmethod
    def setUpClass(cls):
        if not RENDERER_AVAILABLE:
            raise unittest.SkipTest(f"renderer unavailable ({RENDERER_ERROR})")
        cls.data = render.load_capture(CAPTURE)

    def test_narration_says_twenty_alerts_and_capture_agrees(self):
        evidence = self.data["incident"]["evidence"]
        alerts = [e for e in evidence if e["type"] == "alert"]
        self.assertEqual(len(alerts), 20,
                         "the narration says 'twenty alerts'")

    def test_health_signal_reports_the_stated_error_rate(self):
        health = [e for e in self.data["incident"]["evidence"]
                  if e["type"] == "health"]
        self.assertTrue(health)
        # Scene 3 says 35%; it reads int(error_rate * 100) from this record.
        self.assertEqual(int(health[0]["error_rate"] * 100), 35)

    def test_diagnosis_is_labelled_as_not_a_model_call(self):
        """The honest label is the whole point of the current recording."""
        diagnosis = self.data["diagnose"]
        self.assertFalse(diagnosis["model_called"])
        self.assertIn("DEMO RULE ENGINE", diagnosis["source"])
        self.assertTrue(diagnosis["advisory_only"])

    def test_diagnosis_cites_evidence(self):
        cited = self.data["diagnose"]["evidence_cited"]
        self.assertGreaterEqual(len(cited), 4)
        known = {e["id"] for e in self.data["incident"]["evidence"]}
        self.assertTrue(set(cited) <= known, "cited ids must exist in the incident")

    def test_same_actor_approval_was_actually_refused(self):
        self.assertEqual(self.data["same_actor"]["status"], 403)
        self.assertEqual(self.data["same_actor"]["detail"], "Approver required")

    def test_cross_tenant_read_was_actually_refused(self):
        self.assertEqual(self.data["cross_tenant"]["status"], 403)

    def test_execution_ended_resolved_and_simulated(self):
        self.assertEqual(self.data["execute"]["state"], "RESOLVED")
        self.assertTrue(self.data["execute"]["simulated"])

    def test_receipt_checksum_is_sha256_length_and_matches_body(self):
        receipt = self.data["receipt"]
        self.assertRegex(receipt["sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(receipt["body"]["format"],
                         "fleetmedic-simulation-receipt-v1")
        self.assertIn("checksum is not a digital signature",
                      receipt["body"]["limitations"])

    def test_receipt_records_the_whole_chain(self):
        events = [e["event"] for e in self.data["receipt"]["body"]["events"]]
        for required in ("incident_created", "proposal_created", "approved",
                         "simulated_rollback", "verification"):
            self.assertIn(required, events)

    def test_safety_lab_was_run_and_passed(self):
        lab = self.data["safety_lab"]
        self.assertEqual(lab["passed"], lab["total"])
        self.assertEqual(lab["total"], 80)
        self.assertEqual(lab["repetitions"], 10)


@requires_renderer
class RendererUsesOnlyCapturedData(unittest.TestCase):
    """The renderer must not contain the numbers it claims to read."""

    def test_no_hardcoded_incident_or_proposal_ids(self):
        source = (ROOT / "scripts" / "render_demo_video.py").read_text()
        self.assertNotRegex(source, r"inc-[0-9a-f]{8}",
                            "incident ids must come from the capture")
        self.assertNotRegex(source, r"prop-[0-9a-f]{8}",
                            "proposal ids must come from the capture")

    def test_no_hardcoded_digests(self):
        source = (ROOT / "scripts" / "render_demo_video.py").read_text()
        self.assertNotRegex(source, r"\b[0-9a-f]{64}\b",
                            "checksums must come from the capture")

    def test_scene_count_matches_narration_count(self):
        scenes = render.build_scenes()
        self.assertEqual(len(scenes), len(render.NARRATION))
        for scene in scenes:
            self.assertIn(scene.name, render.NARRATION)

    def test_every_scene_has_a_narration_line(self):
        for scene in render.build_scenes():
            self.assertTrue(scene.narration.strip(),
                            f"{scene.name} has no voiceover text")


if __name__ == "__main__":
    unittest.main()
