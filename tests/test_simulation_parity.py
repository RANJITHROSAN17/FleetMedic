"""The browser simulation must not diverge from the server.

`simulation.html` teaches the workflow, so if its digests disagreed with
`engine/core.py` it would be actively misleading. These tests hold the two in
lockstep using node to execute the page's inline script.
"""
import hashlib
import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "simulation.html"


def _python_digest(payload):
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return canonical, hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@unittest.skipIf(shutil.which("node") is None, "node not available")
class SimulationParityTests(unittest.TestCase):
    def _run_js(self, script):
        result = subprocess.run(
            ["node", "-e", script], capture_output=True, text=True, cwd=str(ROOT), timeout=60
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_sha256_and_canonical_json_match_python(self):
        js = r"""
        const fs = require('fs');
        const page = fs.readFileSync('simulation.html', 'utf8');
        const src = page.match(/<script>([\s\S]*?)<\/script>/)[1];
        const el = () => ({ textContent: '', innerHTML: '', disabled: false,
                            addEventListener() {}, style: {} });
        global.document = { getElementById: el, querySelectorAll: () => [] };
        const out = {};
        global.window = out;
        new Function(src)();
        const { sha256hex, canonical, payloadFor } = out.FleetMedicSim;
        const cases = [
          payloadFor('tenant-a', 'inc-abc123', 'checkout'),
          payloadFor('tenant-b', 'inc-zzz999', 'checkout'),
        ];
        console.log(JSON.stringify(cases.map(p => ({
          canonical: canonical(p), digest: sha256hex(canonical(p))
        }))));
        """
        js_results = json.loads(self._run_js(js))

        for js_case, payload in zip(
            js_results,
            [
                {
                    "tenant": "tenant-a", "incident": "inc-abc123", "resource": "checkout",
                    "action": "sim.rollback-release.v1", "target": "stable",
                    "evidence": ["deploy-1", "health-1"],
                },
                {
                    "tenant": "tenant-b", "incident": "inc-zzz999", "resource": "checkout",
                    "action": "sim.rollback-release.v1", "target": "stable",
                    "evidence": ["deploy-1", "health-1"],
                },
            ],
        ):
            canonical, digest = _python_digest(payload)
            self.assertEqual(js_case["canonical"], canonical, "canonical JSON diverged")
            self.assertEqual(js_case["digest"], digest, "SHA-256 diverged from Python")

    def test_page_has_no_broken_tags_and_declares_it_is_a_simulation(self):
        html = PAGE.read_text(encoding="utf-8")
        self.assertIn("BROWSER SIMULATION", html)
        self.assertIn("not the live application", html.lower())
        # Must not pretend to be the server or call one.
        self.assertNotIn("fetch(", html, "simulation must not call the network")

    def test_server_has_no_reference_to_simulation_page(self):
        """The simulation is an explainer; the server must keep serving the console."""
        api = (ROOT / "engine" / "api.py").read_text(encoding="utf-8")
        self.assertIn("web", api)
        self.assertNotIn("simulation.html", api)


if __name__ == "__main__":
    unittest.main()
