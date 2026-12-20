#!/usr/bin/env python3
"""Local structural check for the ZeeNet V5 D7 Graphify gate.

This tool performs the local, fail-closed check described by the owner
contract in `docs/06-operations/delivery-gates-and-evidence.md` and the
approved `Graphify_FA.md` contract. It validates only structure, hashes, and
receipt linkage. It does not and cannot prove tool attribution, raw input
contents, or benchmark correctness; an independent reviewer must verify those.

Commands:
    python -B tools/graph_check.py --fingerprint
    python -B tools/graph_check.py [--repo PATH]

A missing report, any failed/half-complete GF check, a stale fingerprint,
missing local artifacts, or a receipt whose `facts.graph_sha256` does not
match the report makes the command exit non-zero (blocked).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from zn_checklist import digest as lf_digest  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent

# Material input scope for the Graphify fingerprint. Evidence artifacts,
# handoff material, and the graph/output directory live under `.zeenet/` and
# are intentionally outside these scopes.
SCOPES = (
    "infra", "release", "tools", "app", "bootstrap", "config", "database",
    "lang", "resources", "routes", "tests", "web",
)
ROOT_FILES = {"artisan", "composer.json", "composer.lock", "phpunit.xml", "public/index.php"}
TYPES = (
    ".py", ".sh", ".php", ".yaml", ".yml", ".json", ".conf",
    ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".css", ".html",
)
FILENAMES = ("Dockerfile",)
PUBLIC_PROFILES = {"infra/env/dev.env", "infra/env/test.env", "infra/env/staging.env"}
SKIP_DIR_NAMES = {
    "__pycache__", "secrets", "credentials", "vendor", "node_modules", "dist", "build",
    "coverage", "playwright-report", "test-results", "uploads", "backups", "private-files",
}
SKIP_FILES = {"auth.json", "google-services.json", "credentials.json", "secrets.json", "routetree.gen.ts"}
MAX_TEXT_BYTES = 4 * 1024 * 1024

APPROVED = {
    "package": "graphifyy",
    "version": "0.9.118",
    "license": "Apache-2.0",
    "upstream_commit": "5ce8fceff41d1b636f872b6206b917ec2af7ac54",
    "wheel_sha256": "f572453c275e82dcc052f6cf7fa79c0a5a14eaefab08ac9112e31edf7b9d75aa",
    "lock_sha256": "4dd7753ff213ccc380df64181b2b92f3127c3af60cc2f7ac7734e43cf7a7ad13",
}

REPORT_REL = ".zeenet/reports/Graphify.json"
LOCAL_REL = ".zeenet/local/graphify"
EVIDENCE_REL = ".zeenet/local/graphify/evidence"
PLAN_REL = "docs/07-plan/plan-status.json"
CHECK_IDS = ("GF-01", "GF-02", "GF-03", "GF-04", "GF-05")
TASK_IDS = ("H01", "H02", "H03", "H04", "H05", "H06")
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
ISO_TZ = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def normalize_lf(text):
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _walk_error(error):
    raise error


def _linked(path):
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def scope_files(repo):
    repo = Path(repo)
    selected = []

    def include(path):
        if _linked(path) or not path.is_file():
            return
        rel = path.relative_to(repo).as_posix()
        if path.stat().st_size > MAX_TEXT_BYTES:
            raise ValueError("scoped file exceeds size bound: %s" % rel)
        selected.append(rel)

    for name in ROOT_FILES:
        path = repo / name
        if not _linked(path.parent):
            include(path)
    for scope in SCOPES:
        root = repo / scope
        if _linked(root) or not root.is_dir():
            continue
        for parent, dirs, names in os.walk(root, onerror=_walk_error):
            base = Path(parent)
            dirs[:] = [
                d for d in dirs if not d.startswith(".") and d.lower() not in SKIP_DIR_NAMES
                and (base / d).relative_to(repo).as_posix().lower() != "bootstrap/cache"
                and not _linked(base / d)
            ]
            for name in names:
                if name.startswith(".") or name.lower() in SKIP_FILES or ".env." in name.lower():
                    continue
                path = base / name
                if (path.suffix.lower() in TYPES or name in FILENAMES
                        or path.relative_to(repo).as_posix() in PUBLIC_PROFILES):
                    include(path)
    return sorted(set(selected))


def fingerprint(repo):
    repo = Path(repo)
    digest = hashlib.sha256()
    files = []
    for rel in scope_files(repo):
        data = (repo / rel).read_bytes()
        text = data.decode("utf-8")
        normalized = normalize_lf(text).encode("utf-8")
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        digest.update(len(normalized).to_bytes(8, "big"))
        digest.update(normalized)
        files.append({"path": rel, "bytes": len(normalized), "sha256": sha256_bytes(normalized)})
    return digest.hexdigest(), files


def load_json_object(path, blockers, label):
    if not path.is_file():
        blockers.append("%s is missing: %s" % (label, path.name))
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        blockers.append("%s is not valid UTF-8 JSON: %s" % (label, type(exc).__name__))
        return None
    if not isinstance(data, dict):
        blockers.append("%s root must be a JSON object" % label)
        return None
    return data


def git(args, repo):
    proc = subprocess.run(
        ["git", "-C", str(repo)] + list(args),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=20,
    )
    return proc.returncode, proc.stdout.decode("utf-8", "replace").strip(), proc.stderr.decode("utf-8", "replace").strip()


def current_revision(repo, blockers):
    code, out, err = git(["rev-parse", "HEAD"], repo)
    if code != 0 or not HEX40.match(out):
        blockers.append("cannot determine full repository HEAD revision")
        return None
    return out


def revision_is_ancestor(repo, revision, head, blockers, label):
    if not isinstance(revision, str) or not HEX40.match(revision):
        blockers.append("%s is not a full 40-hex lowercase commit" % label)
        return False
    code, _, _ = git(["cat-file", "-e", revision + "^{commit}"], repo)
    if code != 0:
        blockers.append("%s commit is not present in local Git history" % label)
        return False
    code, _, _ = git(["merge-base", "--is-ancestor", revision, head], repo)
    if code != 0:
        blockers.append("%s commit is not in the main/HEAD history" % label)
        return False
    return True


def validate_graph(path, blockers):
    if not path.is_file():
        blockers.append("local graph.json is missing")
        return None
    raw = path.read_bytes()
    graph_hash = sha256_bytes(raw)
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        blockers.append("local graph.json is not valid UTF-8 JSON: %s" % type(exc).__name__)
        return None
    if not isinstance(data, dict):
        blockers.append("local graph.json root is not an object")
        return None
    nodes = data.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        blockers.append("local graph.json must contain a non-empty nodes array")
        return None
    node_ids = set()
    for index, node in enumerate(nodes):
        if not isinstance(node, dict):
            blockers.append("local graph.json node %d is not an object" % index)
            continue
        node_id = node.get("id")
        if not isinstance(node_id, str) or not node_id:
            blockers.append("local graph.json node %d has no string id" % index)
        elif node_id in node_ids:
            blockers.append("local graph.json has a duplicate node id")
        else:
            node_ids.add(node_id)
    edges = None
    for key in ("edges", "links"):
        if key in data:
            if not isinstance(data[key], list):
                blockers.append("local graph.json %s must be an array" % key)
                return None
            edges = data[key]
            break
    if edges is None:
        blockers.append("local graph.json must contain edges or links")
        return None
    edge_ids = set()
    for index, edge in enumerate(edges):
        if not isinstance(edge, dict):
            blockers.append("local graph.json edge %d is not an object" % index)
            continue
        source, target = edge.get("source"), edge.get("target")
        if not isinstance(source, str) or source not in node_ids:
            blockers.append("local graph.json edge %d has invalid source" % index)
        if not isinstance(target, str) or target not in node_ids:
            blockers.append("local graph.json edge %d has invalid target" % index)
        if "id" in edge:
            edge_id = edge.get("id")
            if not isinstance(edge_id, str) or not edge_id or edge_id in edge_ids:
                blockers.append("local graph.json edge %d has invalid or duplicate id" % index)
            else:
                edge_ids.add(edge_id)
    return {
        "sha256": graph_hash,
        "nodes": len(nodes),
        "edges": len(edges),
        "node_ids": node_ids,
    }


def find_installed_metadata(venv, blockers):
    candidates = []
    for base in (venv / "Lib" / "site-packages",):
        if base.is_dir():
            candidates.extend(base.glob("graphifyy-*.dist-info/METADATA"))
    for base in venv.glob("lib/python*/site-packages"):
        if base.is_dir():
            candidates.extend(base.glob("graphifyy-*.dist-info/METADATA"))
    candidates = sorted(set(candidates))
    if len(candidates) != 1:
        blockers.append("expected exactly one installed graphifyy dist-info METADATA, found %d" % len(candidates))
        return None
    path = candidates[0]
    headers = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            break
        if ":" in line:
            key, value = line.split(":", 1)
            headers[key.strip()] = value.strip()
    return {"path": path, "dist_info": path.parent, "headers": headers}


def validate_provenance(repo, approved, blockers):
    local = repo / LOCAL_REL
    result = {}
    wheel = local / "graphifyy.whl"
    if not wheel.is_file():
        blockers.append("local approved wheel copy is missing: .zeenet/local/graphify/graphifyy.whl")
    else:
        wheel_hash = sha256_file(wheel)
        result["wheel_sha256"] = wheel_hash
        if wheel_hash != approved["wheel_sha256"]:
            blockers.append("local wheel SHA-256 does not match the approved wheel hash")
    venv = local / "venv"
    meta = find_installed_metadata(venv, blockers)
    if meta:
        headers = meta["headers"]
        result["metadata"] = {
            "name": headers.get("Name"),
            "version": headers.get("Version"),
            "license": headers.get("License-Expression") or headers.get("License"),
            "requires_python": headers.get("Requires-Python"),
        }
        if headers.get("Name") != approved["package"]:
            blockers.append("installed distribution name is not %s" % approved["package"])
        if headers.get("Version") != approved["version"]:
            blockers.append("installed distribution version is not %s" % approved["version"])
        license_value = headers.get("License-Expression") or headers.get("License")
        if license_value != approved["license"]:
            blockers.append("installed license metadata is not %s" % approved["license"])
        for license_file in ("LICENSE", "LICENSE-MIT", "NOTICE"):
            if not (meta["dist_info"] / "licenses" / license_file).is_file():
                blockers.append("installed distribution is missing license file %s" % license_file)
    executables = [p for p in (venv / "Scripts" / "graphify.exe", venv / "bin" / "graphify") if p.is_file()]
    if len(executables) != 1:
        blockers.append("expected one installed Graphify executable, found %d" % len(executables))
    else:
        result["executable"] = executables[0]
        result["cli_sha256"] = sha256_file(executables[0])
    return result


def validate_run(repo, run, provenance, graph_info, scope_sha, head, approved, blockers):
    required = (
        "version",
        "revision",
        "report_sha256",
        "scope_sha256",
        "cli_sha256",
        "graph_sha256",
        "real",
        "smoke",
        "query",
        "privacy",
    )
    for key in required:
        if key not in run:
            blockers.append("local run.json is missing key %s" % key)
    if run.get("version") != approved["version"]:
        blockers.append("run.json version does not match approved version")
    revision = run.get("revision")
    if head:
        revision_is_ancestor(repo, revision, head, blockers, "run.json revision")
    if run.get("scope_sha256") != scope_sha:
        blockers.append("run.json scope_sha256 does not match the current fingerprint")
    if provenance.get("cli_sha256") and run.get("cli_sha256") != provenance["cli_sha256"]:
        blockers.append("run.json cli_sha256 does not match the exact executable bytes")
    if graph_info and run.get("graph_sha256") != graph_info["sha256"]:
        blockers.append("run.json graph_sha256 does not match the exact graph.json bytes")
    i = run.get("version")
    if i is not None and (not isinstance(run.get("version"), str) or not SEMVER.match(str(i))):
        blockers.append("run.json version is not a three-part semver")
    for key in ("real", "smoke", "query", "privacy"):
        value = run.get(key)
        if not isinstance(value, bool):
            blockers.append("run.json %s must be a boolean" % key)
        elif value is not True:
            blockers.append("run.json %s is not true for real completed results" % key)
    report_sha = run.get("report_sha256")
    if report_sha is not None:
        if not isinstance(report_sha, str) or not HEX64.match(report_sha):
            blockers.append("run.json report_sha256 must be a lowercase 64-hex SHA-256 or null before the report exists")
    return report_sha


def validate_benchmark(benchmark, blockers):
    if not isinstance(benchmark, dict):
        blockers.append("report benchmark must be an object")
        return
    if not isinstance(benchmark.get("model"), str) or not benchmark["model"].strip():
        blockers.append("report benchmark.model must be a non-empty string")
    if not isinstance(benchmark.get("tokenizer"), str) or not benchmark["tokenizer"].strip():
        blockers.append("report benchmark.tokenizer must be a non-empty string")
    if not isinstance(benchmark.get("cold_handoff"), bool):
        blockers.append("report benchmark.cold_handoff must be a boolean")
    index_tokens = benchmark.get("index_tokens")
    if isinstance(index_tokens, bool) or not isinstance(index_tokens, int) or index_tokens < 0:
        blockers.append("report benchmark.index_tokens must be a non-negative integer")
    tasks = benchmark.get("tasks")
    if not isinstance(tasks, dict):
        blockers.append("report benchmark.tasks must be an object")
        return
    if set(tasks) != set(TASK_IDS):
        blockers.append("report benchmark.tasks must contain exactly H01..H06")
    for task_id in TASK_IDS:
        task = tasks.get(task_id)
        if not isinstance(task, dict):
            blockers.append("report benchmark task %s must be an object" % task_id)
            continue
        for mode in ("on", "off"):
            record = task.get(mode)
            if not isinstance(record, dict):
                blockers.append("report benchmark task %s.%s must be an object" % (task_id, mode))
                continue
            for field in ("input", "output", "cached"):
                value = record.get(field)
                if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                    blockers.append("report benchmark task %s.%s.%s must be a non-negative integer" % (task_id, mode, field))
            if isinstance(record.get("input"), int) and isinstance(record.get("cached"), int):
                if record["cached"] > record["input"]:
                    blockers.append("report benchmark task %s.%s.cached must be counted within input" % (task_id, mode))
            if not isinstance(record.get("correct"), bool):
                blockers.append("report benchmark task %s.%s.correct must be a boolean" % (task_id, mode))


def validate_report(repo, approved, graph_info, scope_sha, head, blockers):
    report_path = repo / REPORT_REL
    if not report_path.is_file():
        blockers.append(
            "blocked: .zeenet/reports/Graphify.json is absent; it may be created only after real GF-01..GF-05 tests pass "
            "(GF-05 awaits an independent second member and H01-H06 benchmark)"
        )
        return None
    try:
        raw = report_path.read_bytes()
        report = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        blockers.append("report is not valid UTF-8 JSON: %s" % type(exc).__name__)
        return None
    if not isinstance(report, dict):
        blockers.append("report root must be an object")
        return None
    if report.get("package") != approved["package"]:
        blockers.append("report package is not %s" % approved["package"])
    version = report.get("version")
    if not isinstance(version, str) or not SEMVER.match(version) or version != approved["version"]:
        blockers.append("report version is not the approved semver release")
    if report.get("license") != approved["license"]:
        blockers.append("report license does not match approved license")
    if report.get("upstream_commit") != approved["upstream_commit"]:
        blockers.append("report upstream_commit does not match the approved full commit")
    if report.get("wheel_sha256") != approved["wheel_sha256"]:
        blockers.append("report wheel_sha256 does not match the approved wheel hash")
    if report.get("backend") != "local":
        blockers.append("report backend must be local")
    if report.get("real") is not True:
        blockers.append("report real must be boolean true for completed real tests")
    revision = report.get("revision")
    if head:
        revision_is_ancestor(repo, revision, head, blockers, "report revision")
    at = report.get("at")
    if not isinstance(at, str) or not ISO_TZ.match(at):
        blockers.append("report at must be an ISO-8601 timestamp with timezone")
    else:
        try:
            parsed = datetime.fromisoformat(at.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                blockers.append("report at timestamp has no timezone")
        except ValueError:
            blockers.append("report at is not a valid ISO-8601 timestamp")
    if report.get("scope_sha256") != scope_sha:
        blockers.append("report scope_sha256 does not match the current fingerprint")
    checks = report.get("checks")
    if not isinstance(checks, dict):
        blockers.append("report checks must be an object")
    else:
        if set(checks) != set(CHECK_IDS):
            blockers.append("report checks must contain exactly GF-01..GF-05")
        for check_id in CHECK_IDS:
            entry = checks.get(check_id)
            if not isinstance(entry, dict):
                blockers.append("report check %s must be an object" % check_id)
                continue
            passed = entry.get("passed")
            if not isinstance(passed, bool):
                blockers.append("report check %s passed must be a boolean" % check_id)
            elif passed is not True:
                blockers.append("report check %s is not passed; gate remains blocked" % check_id)
            evidence_sha = entry.get("evidence_sha256")
            if not isinstance(evidence_sha, str) or not HEX64.match(evidence_sha):
                blockers.append("report check %s evidence_sha256 must be lowercase 64-hex" % check_id)
            else:
                evidence_path = repo / EVIDENCE_REL / (check_id + ".json")
                if not evidence_path.is_file():
                    blockers.append("local evidence file is missing for %s" % check_id)
                else:
                    try:
                        actual = lf_digest(evidence_path)
                    except (OSError, UnicodeDecodeError):
                        blockers.append("local evidence file for %s is unreadable" % check_id)
                    else:
                        if actual != evidence_sha:
                            blockers.append("evidence_sha256 for %s does not match the local evidence file" % check_id)
    validate_benchmark(report.get("benchmark"), blockers)
    try:
        report_digest = lf_digest(report_path)
    except (OSError, UnicodeDecodeError):
        blockers.append("report could not be digested as LF/UTF-8 text")
        report_digest = None
    return report_digest


def validate_receipts(repo, report_digest, blockers):
    plan_path = repo / PLAN_REL
    if not plan_path.is_file():
        return
    try:
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        blockers.append("plan-status.json is not readable UTF-8 JSON")
        return
    if not isinstance(plan, dict) or not isinstance(plan.get("phases"), list):
        return
    rows = {}
    for phase in plan["phases"]:
        if isinstance(phase, dict) and isinstance(phase.get("rows"), list):
            for row in phase["rows"]:
                if isinstance(row, dict) and row.get("id") in ("P1-02", "P1-03", "P1-04"):
                    rows[row["id"]] = row
    for row_id in ("P1-02", "P1-03", "P1-04"):
        row = rows.get(row_id)
        if not row or row.get("status") != "accepted":
            continue
        receipt = row.get("receipt")
        if not isinstance(receipt, dict):
            blockers.append("%s is accepted without a receipt object" % row_id)
            continue
        facts = receipt.get("facts")
        graph_sha = facts.get("graph_sha256") if isinstance(facts, dict) else None
        if not isinstance(graph_sha, str) or not HEX64.match(graph_sha):
            blockers.append("%s receipt is missing facts.graph_sha256" % row_id)
            continue
        if report_digest is None:
            blockers.append("%s receipt requires facts.graph_sha256 of an existing report" % row_id)
        elif graph_sha != report_digest:
            blockers.append("%s receipt facts.graph_sha256 does not match the report digest" % row_id)


def check_repo(repo, approved=None):
    repo = Path(repo).resolve()
    approved = dict(APPROVED if approved is None else approved)
    blockers = []
    try:
        scope_sha, files = fingerprint(repo)
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        blockers.append("fingerprint failed: %s" % type(exc).__name__)
        scope_sha, files = None, []
    head = current_revision(repo, blockers)
    local = repo / LOCAL_REL
    if not local.is_dir():
        blockers.append("local Graphify directory is missing: .zeenet/local/graphify")
    provenance = validate_provenance(repo, approved, blockers)
    graph_info = validate_graph(local / "graph.json", blockers)
    run_path = local / "run.json"
    run_report_sha = None
    run = load_json_object(run_path, blockers, "local run.json")
    if run is not None:
        run_report_sha = validate_run(
            repo, run, provenance, graph_info, scope_sha, head, approved, blockers
        )
    report_digest = validate_report(repo, approved, graph_info, scope_sha, head, blockers)
    if report_digest is not None and run is not None and run_report_sha is not None:
        if run_report_sha != report_digest:
            blockers.append("run.json report_sha256 does not match the LF/UTF-8 digest of the report")
    validate_receipts(repo, report_digest, blockers)
    return {
        "repo": str(repo),
        "scope_sha256": scope_sha,
        "files": len(files),
        "head": head,
        "graph": graph_info,
        "blockers": blockers,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate local Graphify gate artifacts (fail-closed).")
    parser.add_argument("--repo", default=str(REPO_ROOT), help="repository root (default: project root)")
    parser.add_argument("--fingerprint", action="store_true", help="print the LF-normalized scope fingerprint and exit")
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()
    if args.fingerprint:
        try:
            digest, files = fingerprint(repo)
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            print("fingerprint_error=%s" % type(exc).__name__, file=sys.stderr)
            return 2
        print("scope_sha256=%s files=%d" % (digest, len(files)))
        return 0
    result = check_repo(repo)
    if result["blockers"]:
        for blocker in result["blockers"]:
            print("blocker=%s" % blocker)
        print(
            "graph_check=BLOCKED scope_sha256=%s files=%d blockers=%d"
            % (result["scope_sha256"], result["files"], len(result["blockers"]))
        )
        return 1
    print(
        "graph_check=PASS scope_sha256=%s files=%d nodes=%d edges=%d"
        % (
            result["scope_sha256"],
            result["files"],
            result["graph"]["nodes"],
            result["graph"]["edges"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
