"""The build checker must tell a stale copy from a broken one.

Context: a ZIP downloaded before a release lacks files added afterwards. The
symptom looks like a broken project ("command not recognized", "No such file or
directory") rather than an old copy. This checker names the cause.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check_build.py"


def run_in(folder):
    return subprocess.run([sys.executable, str(SCRIPT)], capture_output=True,
                          text=True, cwd=str(folder), timeout=120)


class CheckBuildTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_complete_copy_passes(self):
        proc = run_in(ROOT)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("This copy is complete", proc.stdout)
        self.assertIn("files present:", proc.stdout)

    def test_empty_folder_fails_and_names_the_download_link(self):
        proc = run_in(self.tmp)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("MISSING", proc.stdout)
        # The user must be told how to fix it, not just that it is broken.
        self.assertIn("archive/refs/heads/main.zip", proc.stdout)
        self.assertIn("check_build.py", proc.stdout)

    def test_it_flags_the_specific_new_file_that_was_missing(self):
        """Reproduces the reported failure: check_aws_setup.py absent."""
        partial = Path(self.tmp) / "partial"
        partial.mkdir()
        for name in ("serve.py", "run-demo.sh", "run-demo.ps1"):
            shutil.copy(ROOT / name, partial / name)
        proc = run_in(partial)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("scripts/check_aws_setup.py", proc.stdout)
        self.assertIn("run-real.cmd", proc.stdout)

    def test_reports_which_folder_it_inspected(self):
        """The user must be able to see that it looked at the folder they are in."""
        proc = run_in(self.tmp)
        self.assertIn("inspecting:", proc.stdout)
        self.assertIn(str(Path(self.tmp).resolve()), proc.stdout)

    def test_stamped_build_reports_its_commit(self):
        """BUILD.json is written by the release workflow."""
        copy = Path(self.tmp) / "stamped"
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(
            ".git", ".venv", "__pycache__", "*.pyc"))
        commit = "0123456789abcdef0123456789abcdef01234567"
        (copy / "BUILD.json").write_text(json.dumps({"commit": commit, "short": commit[:12]}))
        proc = subprocess.run([sys.executable, "scripts/check_build.py"],
                              capture_output=True, text=True, cwd=str(copy), timeout=120)
        self.assertIn(commit[:12], proc.stdout)
        self.assertIn("from BUILD.json", proc.stdout)

    def test_marker_file_also_works(self):
        copy = Path(self.tmp) / "marker"
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(
            ".git", ".venv", "__pycache__", "*.pyc"))
        (copy / ".build-commit").write_text("deadbeef1234\n")
        proc = subprocess.run([sys.executable, "scripts/check_build.py"],
                              capture_output=True, text=True, cwd=str(copy), timeout=120)
        self.assertIn("deadbeef1234", proc.stdout)
        self.assertIn("from .build-commit", proc.stdout)

    def test_release_workflow_exists_and_stamps(self):
        wf = ROOT / ".github" / "workflows" / "release-zip.yml"
        self.assertTrue(wf.exists(), "release-zip.yml missing")
        text = wf.read_text()
        self.assertIn("BUILD.json", text)
        self.assertIn("check_build.py", text,
                      "the workflow must verify the stamped zip passes its own check")

    def test_docs_tell_users_to_verify_the_build(self):
        readme = (ROOT / "README.md").read_text()
        self.assertIn("check_build.py", readme)


if __name__ == "__main__":
    unittest.main()
