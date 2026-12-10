"""Verify that what the docs claim matches what the code actually does.

The project describes itself with numbers: how many tests there are, how many
safety scenarios pass, how many paid model calls the guard allows, how long an
approval stays valid. Those numbers live in a dozen Markdown files, an HTML
page and the JSON reports. Every time one of them changed, a stale copy was
left behind somewhere - `demo_video/` still claimed 14 tests long after there
were 91, because a human can only grep so many files.

This script derives each number from its source of truth (the test suite, the
guard's defaults, the generated reports) and then looks for every place that
states a different value. It also checks that relative links resolve, so a
renamed file cannot leave a judge with a dead link.

Run it from the project folder:

    python scripts/check_docs.py

Exit code 0 means the docs agree with the code. Exit code 1 lists each
disagreement with the file and line, so it can be fixed rather than argued
about.

It is deliberately stdlib-only and does not import the app, so it runs before
dependencies are installed and in CI without credentials.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Folders that are not part of the shipped narrative: vendored code, the
# virtualenv, and generated caches.
SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", "dist", "build",
             ".mypy_cache", ".pytest_cache"}


def walk(suffixes):
    """Every tracked-looking file with one of these suffixes, repo-relative."""
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or path.suffix not in suffixes:
            continue
        parts = set(path.relative_to(ROOT).parts)
        if parts & SKIP_DIRS:
            continue
        yield path


# --------------------------------------------------------------------------
# Source-of-truth measurements
# --------------------------------------------------------------------------

def count_tests():
    """Number of test methods, counted the same way unittest discovers them."""
    total = 0
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        text = path.read_text(encoding="utf-8")
        total += len(re.findall(r"^\s+def test_\w+", text, re.MULTILINE))
    return total


def count_scenarios():
    """Distinct adversarial scenarios the safety lab can run."""
    text = (ROOT / "scripts" / "safety_lab.py").read_text(encoding="utf-8")
    return len(set(re.findall(r"name\s*==\s*['\"]([a-z_]+)['\"]", text)))


def guard_defaults():
    """The guard's documented defaults, read from the class that enforces them."""
    text = (ROOT / "engine" / "guard.py").read_text(encoding="utf-8")
    values = {}
    for name, env in (
        ("per_client", "FLEETMEDIC_MAX_MODEL_CALLS_PER_CLIENT"),
        ("window", "FLEETMEDIC_MODEL_WINDOW_SECONDS"),
        ("daily_total", "FLEETMEDIC_MAX_MODEL_CALLS_PER_DAY"),
    ):
        match = re.search(
            rf'self\.{name}\b.*?_int_env\(\s*"{env}"\s*,\s*(\d+)\s*\)', text)
        if match:
            values[name] = int(match.group(1))
    return values


def approval_window():
    """Seconds an approval stays valid, from the code that stamps the expiry."""
    text = (ROOT / "engine" / "core.py").read_text(encoding="utf-8")
    match = re.search(r"time\.time\(\)\s*\+\s*(\d+)", text)
    return int(match.group(1)) if match else None


def min_python():
    """The lowest Python the project claims to support, from packaging metadata."""
    text = (ROOT / "FleetMedicRuntime" / "app" / "agent" / "pyproject.toml").read_text(
        encoding="utf-8")
    match = re.search(r'requires-python\s*=\s*"[>=~^]*([\d.]+)"', text)
    return match.group(1) if match else None


def benchmark_totals():
    """Scenario totals from the generated benchmark report."""
    data = json.loads((ROOT / "BENCHMARK_RESULTS.json").read_text(encoding="utf-8"))

    def pluck(node):
        """Find (passed, total) pairs anywhere in the report's shape."""
        found = []
        if isinstance(node, dict):
            passed, total = node.get("passed"), node.get("total")
            if isinstance(passed, int) and isinstance(total, int):
                found.append((passed, total))
            for value in node.values():
                found.extend(pluck(value))
        elif isinstance(node, list):
            for value in node:
                found.extend(pluck(value))
        return found

    pairs = pluck(data)
    return max(pairs, key=lambda p: p[1]) if pairs else None


# --------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------

class Problem:
    def __init__(self, where, message):
        self.where = where
        self.message = message

    def __str__(self):
        return f"{self.where}\n    {self.message}"


def check_counts(problems):
    """No document may state a test count other than the real one."""
    actual = count_tests()
    pattern = re.compile(r"(\d+)\s+tests?\b")
    for path in walk({".md", ".html"}):
        rel = path.relative_to(ROOT)
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for match in pattern.finditer(line):
                claimed = int(match.group(1))
                if claimed == actual:
                    continue
                # "Ran 91 tests" style lines are the shape we care about; a
                # stray "3 tests" in prose would also be wrong, so flag it.
                problems.append(Problem(
                    f"{rel}:{lineno}",
                    f"says {claimed} tests, the suite has {actual}"))


def check_scenarios(problems):
    """Safety-lab totals must match the scenarios times the stated repetitions."""
    actual = count_scenarios()
    # "80/80 (8 scenarios x 10 reps)" - the per-repetition number must divide
    # cleanly by the real scenario count.
    pattern = re.compile(r"(\d+)\s*/\s*(\d+)")
    for path in walk({".md", ".html"}):
        rel = path.relative_to(ROOT)
        if rel.name.lower().startswith("demo_vs_real"):
            continue
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if "scenario" not in line.lower():
                continue
            for match in pattern.finditer(line):
                passed, total = int(match.group(1)), int(match.group(2))
                if passed != total:
                    problems.append(Problem(
                        f"{rel}:{lineno}",
                        f"says {passed}/{total} but a passing lab reports n/n"))
                elif total % actual:
                    problems.append(Problem(
                        f"{rel}:{lineno}",
                        f"says {total} executions, not a multiple of the "
                        f"{actual} scenarios in scripts/safety_lab.py"))


def check_guard(problems):
    """Documented rate limits and approval window must equal the code."""
    defaults = guard_defaults()
    window_seconds = defaults.get("window")
    if window_seconds and window_seconds >= 3600 and window_seconds % 3600 == 0:
        per_hour = window_seconds // 3600
        expected_hour = f"{defaults['per_client']} calls/hour"
        alternatives = {expected_hour, f"{defaults['per_client']} per hour",
                        f"{defaults['per_client']}/{per_hour} hour".replace(
                            f"{per_hour} hour", "hour")}
        patterns = [
            (re.compile(r"(\d+)\s*(?:paid\s*)?(?:model\s*)?calls?\s*/\s*hour", re.I),
             defaults["per_client"], "calls/hour"),
            (re.compile(r"(\d+)\s*(?:paid\s*)?calls?\s+per\s+hour", re.I),
             defaults["per_client"], "calls per hour"),
            (re.compile(r"(\d+)\s*/\s*hour\s+per\s+client", re.I),
             defaults["per_client"], "/hour per client"),
        ]
        _scan_numbers(problems, patterns, "engine/guard.py")
        del alternatives, expected_hour

    if "daily_total" in defaults:
        _scan_numbers(problems, [
            (re.compile(r"(\d+)\s*(?:calls?\s*)?/\s*day", re.I),
             defaults["daily_total"], "calls/day"),
            (re.compile(r"(\d+)\s*(?:paid\s*)?calls?\s+per\s+day", re.I),
             defaults["daily_total"], "calls per day"),
        ], "engine/guard.py")

    window = approval_window()
    if window:
        _scan_numbers(problems, [
            (re.compile(r"(\d+)[\s-]*(?:second|sec)s?\b", re.I),
             window, "seconds"),
        ], "engine/core.py", only_lines_with=("approval", "window", "expire"))


def _scan_numbers(problems, patterns, source, only_lines_with=None):
    """Report any stated number that differs from the code's value."""
    for path in walk({".md", ".html"}):
        rel = path.relative_to(ROOT)
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if only_lines_with and not any(
                    word in line.lower() for word in only_lines_with):
                continue
            for pattern, expected, unit in patterns:
                for match in pattern.finditer(line):
                    claimed = int(match.group(1))
                    if claimed != expected:
                        problems.append(Problem(
                            f"{rel}:{lineno}",
                            f"says {claimed} {unit}, {source} says {expected}"))


def check_python_version(problems):
    """No document may claim a minimum Python the packaging metadata contradicts.

    Two different claims are legitimate: the project-wide floor (from
    `requires-python`) and a pin scoped to the deployable AgentCore runtime
    (`.python-version`). Both must be stated, and a repo-wide "required" that
    disagrees with `requires-python` is the confusing case.
    """
    floor = min_python()
    if not floor:
        return
    runtime_pin = (ROOT / "FleetMedicRuntime" / "app" / "agent" /
                   ".python-version")
    pinned = (runtime_pin.read_text(encoding="utf-8").strip()
              if runtime_pin.exists() else None)

    claim = re.compile(r"Python\s+(\d+\.\d+)")
    for path in walk({".md", ".html"}):
        rel = path.relative_to(ROOT)
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            lowered = line.lower()
            for version in claim.findall(line):
                # A pin inside the runtime's own folder is the documented,
                # scoped exception - it describes the runtime image.
                if str(rel).startswith("FleetMedicRuntime") and pinned:
                    continue
                if "required" not in lowered:
                    continue
                # "required ... for this deployable runtime only" is scoped and
                # therefore fine; anything broader contradicts the floor.
                if any(word in lowered for word in
                       ("only", "this deployable runtime", "runtime image")):
                    continue
                if _newer(version, floor):
                    problems.append(Problem(
                        f"{rel}:{lineno}",
                        f"requires Python {version}, but "
                        f"FleetMedicRuntime/app/agent/pyproject.toml accepts "
                        f">={floor}"))


def _newer(claimed, floor):
    """True when the claimed minimum is stricter than the declared floor."""
    def parts(text):
        return tuple(int(piece) for piece in text.split(".") if piece.isdigit())
    try:
        return parts(claimed) > parts(floor)
    except ValueError:
        return False


def check_links(problems):
    """Relative Markdown links must resolve to a file that exists."""
    pattern = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
    for path in walk({".md"}):
        rel = path.relative_to(ROOT)
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for target in pattern.findall(line):
                target = target.split("#", 1)[0].strip()
                if not target or "://" in target or target.startswith(("mailto:", "#")):
                    continue
                resolved = (path.parent / target).resolve()
                if not resolved.exists():
                    # The AWS evidence files are produced by the operator, and
                    # every doc that names them says so. They are allowed to be
                    # absent; anything else is a dead link.
                    if resolved.name in ("REAL_AWS_EVIDENCE.md",
                                         "REAL_AWS_EVIDENCE.json",
                                         "config.json"):
                        continue
                    problems.append(Problem(
                        f"{rel}:{lineno}",
                        f"links to {target}, which does not exist"))


def check_evidence_labelling(problems):
    """A doc that names the evidence file must say the operator generates it."""
    marker = "REAL_AWS_EVIDENCE"
    for path in walk({".md"}):
        rel = path.relative_to(ROOT)
        text = path.read_text(encoding="utf-8")
        if marker not in text:
            continue
        lowered = text.lower()
        if not any(word in lowered for word in
                   ("generate", "produced by", "not included", "not committed",
                    "writes it", "once you run", "after you run", "your own",
                    "operator")):
            problems.append(Problem(
                str(rel),
                f"mentions {marker} without saying the operator must generate it"))


def _runtime_pin():
    pin = ROOT / "FleetMedicRuntime" / "app" / "agent" / ".python-version"
    return pin.read_text(encoding="utf-8").strip() if pin.exists() else None


def main():
    problems = []
    check_counts(problems)
    check_scenarios(problems)
    check_guard(problems)
    check_python_version(problems)
    check_links(problems)
    check_evidence_labelling(problems)

    tests = count_tests()
    scenarios = count_scenarios()
    defaults = guard_defaults()
    window = approval_window()

    print("docs vs code")
    print(f"  tests             {tests}")
    print(f"  safety scenarios  {scenarios}")
    print(f"  guard             {defaults.get('per_client')}/window "
          f"({defaults.get('window')}s), {defaults.get('daily_total')}/day "
          f"(engine/guard.py)")
    print(f"  approval window   {window}s (engine/core.py)")
    print(f"  python floor      >={min_python()} (AgentCore runtime pins "
          f"{(_runtime_pin() or 'n/a')})")

    if problems:
        print(f"\n{len(problems)} disagreement(s):\n")
        for problem in problems:
            print(f"  {problem}")
        print("\nEach one is a place a reader would be told something the code "
              "contradicts.")
        return 1

    print("\nThe documentation agrees with the code.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
