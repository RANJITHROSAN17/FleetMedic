"""The docs checker must fail when the docs drift, not just pass when they agree.

Context: `demo_video/` claimed "14 tests" long after the suite had 91, and it
survived several rounds of editing because nothing compared the docs to the
code. A checker that only ever prints "agree" would repeat that failure, so
these tests mutate a throwaway copy of the tree and assert the checker notices.
"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check_docs.py"

# Only what the checker reads. Copying .venv or node_modules would make the
# test slow without changing what is exercised.
NEEDED = ("tests", "scripts", "engine", "BENCHMARK_RESULTS.json",
          "FleetMedicRuntime")


def copy_tree(dest):
    for name in NEEDED:
        source = ROOT / name
        target = Path(dest) / name
        if source.is_dir():
            shutil.copytree(source, target)
        else:
            shutil.copy2(source, target)


def actual_test_count():
    """Count test methods exactly as the checker does, so these tests do not
    themselves go stale when someone adds a test."""
    return sum(len(re.findall(r"^\s+def test_\w+", path.read_text(encoding="utf-8"),
                              re.MULTILINE))
               for path in sorted((ROOT / "tests").glob("test_*.py")))


def run(folder):
    return subprocess.run([sys.executable, str(Path(folder) / "scripts" / "check_docs.py")],
                          capture_output=True, text=True, cwd=str(folder), timeout=120)


class CheckDocsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        copy_tree(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_doc(self, name, body):
        (Path(self.tmp) / name).write_text(body, encoding="utf-8")

    def test_real_repository_passes(self):
        proc = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True,
                              text=True, cwd=str(ROOT), timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("agrees with the code", proc.stdout)

    def test_stale_test_count_is_caught(self):
        """The exact bug that motivated the checker."""
        stale = actual_test_count() - 77          # the old "14 tests" claim
        self.write_doc("stale.md", f"Run the suite:\n\n    # {stale} tests, all green\n")
        proc = run(self.tmp)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("stale.md", proc.stdout)
        self.assertIn(f"says {stale} tests", proc.stdout)

    def test_wrong_rate_limit_is_caught(self):
        self.write_doc("limits.md", "Paid calls are capped at 20 calls/hour.\n")
        proc = run(self.tmp)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("says 20 calls/hour", proc.stdout)
        self.assertIn("engine/guard.py says 5", proc.stdout)

    def test_wrong_daily_cap_is_caught(self):
        self.write_doc("limits.md", "The ceiling is 1000 calls/day.\n")
        proc = run(self.tmp)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("says 1000 calls/day", proc.stdout)

    def test_wrong_approval_window_is_caught(self):
        self.write_doc("guards.md", "An approval stays valid for 60 seconds.\n")
        proc = run(self.tmp)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("says 60 seconds", proc.stdout)

    def test_correct_numbers_pass(self):
        self.write_doc("good.md",
                       f"{actual_test_count()} tests, 5 calls/hour per client, "
                       "300 calls/day.\n")
        proc = run(self.tmp)
        self.assertEqual(proc.returncode, 0, proc.stdout)

    def test_dead_relative_link_is_caught(self):
        self.write_doc("links.md", "See [the guide](NO_SUCH_FILE.md).\n")
        proc = run(self.tmp)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("NO_SUCH_FILE.md", proc.stdout)

    def test_evidence_file_without_provenance_is_caught(self):
        self.write_doc("claim.md", "Results are in `REAL_AWS_EVIDENCE.md`.\n")
        proc = run(self.tmp)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("operator must generate it", proc.stdout)

    def test_repo_wide_python_requirement_is_caught(self):
        """A blanket "required" hides that the floor is 3.10."""
        self.write_doc("setup.md", "Python 3.14 is required.\n")
        proc = run(self.tmp)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("requires Python 3.14", proc.stdout)
        self.assertIn(">=3.10", proc.stdout)

    def test_scoped_runtime_pin_passes(self):
        """The AgentCore runtime pin is legitimate and must not be flagged."""
        self.write_doc("runtime.md",
                       "Python 3.14 is required for this deployable runtime only.\n")
        proc = run(self.tmp)
        self.assertEqual(proc.returncode, 0, proc.stdout)

    def test_evidence_file_with_provenance_passes(self):
        self.write_doc("claim.md",
                       "Results are in `REAL_AWS_EVIDENCE.md`, which you generate "
                       "by running `scripts/verify_aws.py`.\n")
        proc = run(self.tmp)
        self.assertEqual(proc.returncode, 0, proc.stdout)


if __name__ == "__main__":
    unittest.main()
