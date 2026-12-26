#!/usr/bin/env python3
"""Native fail-closed repository gate. No service container or AI required."""
import argparse
import ast
import json
from pathlib import Path
import re
import subprocess
import sys
import zn_ops

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ("app/", "routes/", "config/", "database/", "bootstrap/", "public/")
FRONTEND = ("web/src/",)
TOOLING = ("tools/zn_",)


def changed_files(base, root=ROOT):
    if not re.fullmatch(r"[a-f0-9]{40}", base):
        raise ValueError("base must be a full Git commit SHA")
    subprocess.run(["git", "merge-base", "--is-ancestor", base, "HEAD"], cwd=root, check=True)
    out = subprocess.check_output(["git", "diff", "--no-renames", "--name-only", "-z", base, "HEAD"], cwd=root)
    return sorted(set(p for p in out.decode().split("\0") if p))


def shell_check_path(path):
    return path.as_posix()


def test_pairing(paths, test_paths=None):
    test_paths = paths if test_paths is None else test_paths
    backend = any(p.startswith(BACKEND) and p.endswith(".php") for p in paths)
    frontend = any(p.startswith(FRONTEND) and p.endswith((".ts", ".tsx", ".js", ".jsx")) and not p.endswith("routeTree.gen.ts") for p in paths)
    tooling = any(p.startswith(TOOLING) and p.endswith(".py") for p in paths)
    if backend and not any(p.startswith(("tests/Unit/", "tests/Feature/")) and p.endswith("Test.php") for p in test_paths):
        raise ValueError("backend behavior change requires a paired PHPUnit test")
    if frontend and not any(p in ("tools/p2_shared_tests.mjs", "tools/p2_components.mjs") for p in test_paths):
        raise ValueError("frontend behavior change requires a test in the executed shared or component suite")
    if tooling and not any(p.startswith("tools/tests/") and p.endswith(".py") for p in test_paths):
        raise ValueError("automation change requires a paired Python test")


def gate(base, root=ROOT):
    paths = changed_files(base, root)
    existing = [p for p in paths if (root / p).is_file()]
    # Test deletion alone does not count: an extant, changed test is required.
    test_pairing(paths,existing)
    _, findings = zn_ops.scan_paths(root, existing)
    if findings:
        zn_ops.print_findings(findings)
        raise ValueError("safety scan reported findings")
    tracked = zn_ops.tracked_paths(root)
    for name in tracked:
        path = root / name
        if not path.is_file():
            raise ValueError("tracked file unavailable")
        if name.endswith(".py"):
            ast.parse(path.read_text(encoding="utf-8"), filename=name)
        elif name.endswith(".sh"):
            subprocess.run(["bash", "-n", shell_check_path(Path(name))], cwd=root, check=True)
    data = json.loads((root / "docs/07-plan/plan-status.json").read_text(encoding="utf-8"))
    zn_ops.validate_plan(data)
    links = zn_ops.check_markdown_links(root, existing)
    print(f"PASS static syntax, ledger, {links} local documentation links, safety scan, change/test pairing ({len(paths)} changed paths)")
    print("Independent reviewer must still verify RED/GREEN evidence and actual runtime results.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    args = parser.parse_args()
    try:
        gate(args.base)
    except (ValueError, OSError, SyntaxError, subprocess.SubprocessError, zn_ops.OpsError) as exc:
        print(f"FAIL quality gate: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
