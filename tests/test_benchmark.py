"""The benchmark must produce real numbers and never invent them."""
import os
import unittest
from unittest import mock

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.benchmark import control_plane, pct, safety_lab  # noqa: E402


class BenchmarkTests(unittest.TestCase):
    def test_percentile_nearest_rank(self):
        self.assertEqual(pct([1, 2, 3, 4, 5], 50), 3)
        self.assertEqual(pct([1, 2, 3, 4, 5], 90), 5)
        self.assertEqual(pct([], 90), None)

    def test_control_plane_runs_real_workflow(self):
        out = control_plane(3)
        self.assertEqual(out["runs"], 3)
        self.assertEqual(out["outcome_states"], {"RESOLVED": 3})
        for step in ("propose", "approve", "execute_and_verify", "full_workflow"):
            self.assertEqual(out[step]["n"], 3)
            self.assertGreaterEqual(out[step]["median_ms"], 0.0)
            self.assertLessEqual(out[step]["min_ms"], out[step]["median_ms"])
            self.assertLessEqual(out[step]["median_ms"], out[step]["p90_ms"])

    def test_safety_lab_aggregates_everything_and_passes(self):
        out = safety_lab(2)
        self.assertEqual(out["scenarios"], 8)
        self.assertEqual(out["executions"], 16)
        self.assertEqual(out["passed"], 16)
        self.assertEqual(out["failed"], 0)

    def test_model_latency_is_absent_without_configuration(self):
        from scripts.benchmark import model_latency

        with mock.patch.dict(os.environ, {}, clear=True):
            out = model_latency(1)
        self.assertFalse(out["configured"])
        self.assertIn("reason", out)


if __name__ == "__main__":
    unittest.main()
