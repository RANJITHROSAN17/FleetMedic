"""Report which build of the project you are running.

This exists because a ZIP downloaded before a release does not contain files
added afterwards. The symptom is confusing: a documented command fails with
"not recognized" or "No such file or directory", which looks like a broken
project rather than an old copy.

Run it from the project folder:

    python scripts/check_build.py

It compares the files present against what this build expects, and tells you
which download link is current. Exit code 0 means everything expected is here.
"""
import json
import os
import sys
from pathlib import Path

# Which folder to inspect. The script lives inside the project, but a user may
# have copied it somewhere else, or run it from the wrong place. Inspecting the
# CURRENT directory is what answers "is the copy I am looking at complete?" -
# checking the script's own parent would always say yes and hide the problem.
SCRIPT_DIR = Path(__file__).resolve().parent


def project_root():
    """The folder to inspect.

    The current directory wins, because that is what the user is asking about
    ("is the copy I am looking at complete?"). The only exception is when the
    command was run from a subfolder of its own project, which happens if
    someone does `cd scripts && python check_build.py`.
    """
    cwd = Path.cwd()
    own_root = SCRIPT_DIR.parent

    # Running from inside this script's own project, but not at its root.
    try:
        cwd.relative_to(own_root)
        if cwd != own_root and (own_root / "serve.py").exists():
            return own_root
    except ValueError:
        pass          # a different tree entirely - inspect what the user sees

    return cwd

# Files a complete copy must contain. Grouped so the report can explain what a
# missing file costs you, rather than just listing a bare filename.
EXPECTED = [
    ("run-demo.sh", "macOS/Linux demo launcher"),
    ("run-demo.cmd", "Windows demo launcher (no execution-policy change needed)"),
    ("run-demo.ps1", "Windows PowerShell demo launcher"),
    ("run-real.sh", "macOS/Linux real-AWS launcher"),
    ("run-real.cmd", "Windows real-AWS launcher, with --check"),
    ("serve.py", "hosting entrypoint"),
    ("engine/api.py", "FastAPI routes"),
    ("engine/core.py", "incident/proposal/approval state machine"),
    ("engine/bedrock_direct.py", "real Amazon Bedrock call"),
    ("web/index.html", "operator console"),
    ("scripts/check_aws_setup.py", "AWS setup checker (run-real --check)"),
    ("scripts/check_docs.py", "docs-vs-code consistency checker"),
    ("scripts/capture_demo.py", "records the API responses the video renders"),
    ("scripts/render_demo_video.py", "renders the demo video from those captures"),
    ("requirements-video.txt", "video tooling for re-rendering the demo"),
    ("demo_video/capture/incident.json", "captured run the video renders from"),
    ("scripts/verify_aws.py", "real-AWS evidence generator"),
    ("scripts/demo_vs_real.py", "demo vs real comparison"),
    ("scripts/benchmark.py", "measured results"),
    ("AWS_SETUP.md", "where credentials/region/model come from"),
    ("DEMO_VS_REAL.md", "measured demo vs real output"),
    ("BENCHMARK_RESULTS.md", "measured timings"),
    ("index.html", "hosted landing page"),
    ("simulation.html", "browser workflow explainer"),
    ("architecture.html", "animated request flow"),
]


def build_info(root):
    """Best-effort build identity from files inside the download."""
    info = {"commit": None, "source": None}

    # A release workflow can write BUILD.json; prefer it.
    meta = root / "BUILD.json"
    if meta.exists():
        try:
            data = json.loads(meta.read_text())
            info["commit"] = data.get("commit")
            info["built"] = data.get("built")
            info["source"] = "BUILD.json"
            return info
        except (ValueError, OSError):
            pass

    # GitHub ZIPs do not include .git, so look for the marker file instead.
    marker = root / ".build-commit"
    if marker.exists():
        try:
            info["commit"] = marker.read_text().strip()
            info["source"] = ".build-commit"
        except OSError:
            pass
    return info


def main():
    root = project_root()
    print("FleetMedic - build check")
    print("=" * 62)
    print(f"inspecting: {root}")
    if root.resolve() != Path.cwd().resolve():
        print("  (this is the project folder, not your current directory)")
    try:
        print(f"python: {sys.version.split()[0]}  ({sys.executable})")
    except Exception:
        pass

    info = build_info(root)
    if info["commit"]:
        print(f"build commit: {info['commit'][:12]}  (from {info['source']})")
    else:
        print("build commit: unknown (this copy has no BUILD.json)")

    missing, present = [], 0
    for rel, why in EXPECTED:
        if (root / rel).exists():
            present += 1
        else:
            missing.append((rel, why))

    print(f"\nfiles present: {present}/{len(EXPECTED)}")
    if missing:
        print("\nMISSING - this copy is older than the docs you are reading:\n")
        width = max(len(r) for r, _ in missing)
        for rel, why in missing:
            print(f"  {rel.ljust(width)}  ({why})")
        print(
            "\nA downloaded ZIP does not update itself. Get a fresh copy:\n"
            "\n"
            "  https://github.com/RANJITHROSAN17/FleetMedic/archive/refs/heads/main.zip\n"
            "\n"
            "Unzip it to a NEW folder and run the commands there - Windows may\n"
            "otherwise keep using the old extracted files.\n"
            "\n"
            "Confirm what you have before running anything else:\n"
            "    python scripts/check_build.py"
        )
        return 1

    print("\nThis copy is complete.")
    print("Next: .\\run-demo.cmd          (Windows, demo mode)")
    print("      .\\run-real.cmd --check  (Windows, real-AWS setup check)")
    print("      ./run-demo.sh           (macOS/Linux)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
