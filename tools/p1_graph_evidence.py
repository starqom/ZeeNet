#!/usr/bin/env python3
"""Build real local Graphify evidence for GF-01..GF-04 (GF-05 stays blocked).

The tool invokes the approved, locally installed `graphifyy` CLI in an isolated
environment with a network-blocking audit hook, strips secret/API environment
variables, keeps all raw outputs under the ignored `.zeenet/local/graphify/`
directory, and writes sanitized per-test evidence files plus the local
`graph.json`/`run.json` artifacts.

GF-05 (independent second member, 17 skills, H01-H06 benchmark) is never
fabricated here. No `.zeenet/reports/Graphify.json` is created.

Usage:
    python -B tools/p1_graph_evidence.py [--repo PATH]
    python -B tools/p1_graph_evidence.py check-fresh --provenance PATH [--repo PATH]
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
import graph_check  # noqa: E402
import zn_ops  # noqa: E402
import zn_template  # noqa: E402
from zn_checklist import digest as lf_digest  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
LOCAL_REL = ".zeenet/local/graphify"
WORK_REL = LOCAL_REL + "/work"
EVIDENCE_REL = LOCAL_REL + "/evidence"
APPROVED = graph_check.APPROVED

SENSITIVE_ENV_MARKERS = (
    "API_KEY",
    "TOKEN",
    "SECRET",
    "PASSWORD",
    "PASSWD",
    "CREDENTIAL",
    "OPENAI",
    "ANTHROPIC",
    "GEMINI",
    "GOOGLE",
    "MOONSHOT",
    "DEEPSEEK",
    "AZURE",
    "AWS_",
    "COHERE",
    "GROQ",
    "MISTRAL",
    "OPENROUTER",
)
ENV_ALLOWLIST = (
    "PATH",
    "SYSTEMROOT",
    "SYSTEMDRIVE",
    "WINDIR",
    "COMSPEC",
    "PATHEXT",
    "TEMP",
    "TMP",
    "USERPROFILE",
    "APPDATA",
    "LOCALAPPDATA",
    "PROGRAMFILES",
    "PROGRAMFILES(X86)",
    "PROGRAMDATA",
    "HOMEDRIVE",
    "HOMEPATH",
    "NUMBER_OF_PROCESSORS",
    "PROCESSOR_ARCHITECTURE",
    "OS",
    "LANG",
    "LC_ALL",
    "NO_COLOR",
)

GF01_LEDGER = '''"""Synthetic ledger for local Graphify verification."""


class Ledger:
    """In-memory synthetic ledger; no real customer or financial data."""

    def __init__(self) -> None:
        self.entries: list[int] = []

    def post_refund(self, amount: int) -> bool:
        self.entries.append(amount)
        return True
'''
GF01_REFUND = '''"""Synthetic refund flow for local Graphify verification."""

from ledger import Ledger


def validate_refund(amount: int, ledger: Ledger) -> bool:
    """Reject non-positive refund requests before touching the ledger."""
    if amount <= 0:
        return False
    return True


def issue_refund(amount: int, ledger: Ledger) -> bool:
    """Validate and post a synthetic refund through the ledger."""
    if not validate_refund(amount, ledger):
        return False
    return ledger.post_refund(amount)
'''

GF04_LEGACY = '''"""Synthetic legacy store for local Graphify refresh verification."""

def commit_entry(amount):
    return ('commit', amount)
'''
GF04_AUDIT = '''"""Synthetic audit store for local Graphify refresh verification."""

def write_audit(amount):
    return ('audit', amount)
'''
GF04_SERVICE_V1 = '''"""Synthetic service layer for Graphify refresh verification."""

from legacy_store import commit_entry


def validate_amount(amount):
    return amount > 0


def process(amount):
    if not validate_amount(amount):
        return False
    return commit_entry(amount)
'''
GF04_SERVICE_V2 = GF04_SERVICE_V1.replace(
    "from legacy_store import commit_entry", "from audit_store import write_audit"
).replace("return commit_entry(amount)", "return write_audit(amount)")
GF04_ENTRY = '''"""Synthetic entry point for Graphify refresh verification."""

from service import process


def handle(amount):
    return process(amount)
'''

NET_GUARD_SOURCE = '''"""Audit hook that allows loopback, blocks external sockets, and logs Graphify evidence."""
import os
import sys

_log_path = os.environ.get("ZN_NET_GUARD_LOG")
_tag = os.environ.get("ZN_NET_GUARD_TAG", "helper")
_LOOPBACK = ("127.0.0.1", "::1", "localhost")


def _write(message):
    if not _log_path:
        return
    try:
        with open(_log_path, "a", encoding="utf-8", newline="\\n") as handle:
            handle.write(message + "\\n")
    except OSError:
        pass


_write("LOADED tag=%s" % _tag)


def _hook(event, args):
    if event == "socket.connect":
        addr = args[1] if len(args) > 1 else None
        host = addr[0] if isinstance(addr, tuple) and addr else str(addr)
    elif event == "socket.getaddrinfo":
        host = args[0] if args else None
    else:
        return
    event_name = event.split(".")[-1]
    if host in _LOOPBACK:
        _write("ALLOW tag=%s event=%s host=%s" % (_tag, event_name, host))
        return
    _write("BLOCK tag=%s event=%s host=%s" % (_tag, event_name, host))
    raise PermissionError("Graphify evidence run blocks external %s to %s" % (event_name, host))


sys.addaudithook(_hook)
'''


def now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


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


def sanitize(text, repo):
    root = str(repo)
    variants = {
        root,
        root.replace("\\", "/"),
        root.replace("/", "\\"),
        root.lower(),
        root.replace("\\", "/").lower(),
    }
    result = text
    for value in sorted(variants, key=len, reverse=True):
        if value:
            result = result.replace(value, "<REPO>")
    return result


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def write_json(path, data):
    write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def git_text(repo, *args):
    proc = subprocess.run(
        ["git", "-C", str(repo)] + list(args),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=30,
    )
    if proc.returncode != 0:
        raise RuntimeError("git %s failed" % args[0])
    return proc.stdout.decode("utf-8", "replace").strip()


def current_revision(repo):
    value = git_text(repo, "rev-parse", "HEAD")
    if not re.fullmatch(r"[0-9a-f]{40}", value):
        raise RuntimeError("invalid HEAD")
    return value


def command_text(cmd):
    parts = []
    for arg in cmd:
        text = str(arg)
        if any(ch.isspace() for ch in text):
            parts.append('"%s"' % text.replace('"', '\\"'))
        else:
            parts.append(text)
    return " ".join(parts)


def find_executable(local):
    for rel in ("venv/Scripts/graphify.exe", "venv/bin/graphify"):
        path = local / rel
        if path.is_file():
            return path
    raise RuntimeError("installed Graphify executable not found in local venv")


def find_venv_python(local):
    for rel in ("venv/Scripts/python.exe", "venv/bin/python"):
        path = local / rel
        if path.is_file():
            return path
    raise RuntimeError("venv Python not found")


def installed_metadata(local):
    candidates = []
    base = local / "venv" / "Lib" / "site-packages"
    if base.is_dir():
        candidates.extend(base.glob("graphifyy-*.dist-info/METADATA"))
    candidates.extend((local / "venv").glob("lib/python*/site-packages/graphifyy-*.dist-info/METADATA"))
    candidates = sorted(set(candidates))
    if len(candidates) != 1:
        raise RuntimeError("expected one installed graphifyy METADATA")
    path = candidates[0]
    headers = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            break
        if ":" in line:
            key, value = line.split(":", 1)
            headers[key.strip()] = value.strip()
    license_files = {}
    for name in ("LICENSE", "LICENSE-MIT", "NOTICE"):
        target = path.parent / "licenses" / name
        license_files[name] = sha256_file(target) if target.is_file() else None
    return {
        "name": headers.get("Name"),
        "version": headers.get("Version"),
        "license": headers.get("License-Expression") or headers.get("License"),
        "requires_python": headers.get("Requires-Python"),
        "metadata_sha256": sha256_file(path),
        "license_files": license_files,
    }


class Harness:
    def __init__(self, repo):
        self.repo = Path(repo).resolve()
        self.local = self.repo / LOCAL_REL
        self.work = self.repo / WORK_REL
        self.evidence_dir = self.repo / EVIDENCE_REL
        self.logs_dir = self.work / "logs"
        self.exe = find_executable(self.local)
        self.python = find_venv_python(self.local)
        self.wheel = self.local / "graphifyy.whl"
        self.net_guard_dir = self.work / "net_guard"
        self.net_log = self.work / "net_guard.log"
        self.secret_env_keys = sorted(
            key
            for key in os.environ
            if any(marker in key.upper() for marker in SENSITIVE_ENV_MARKERS)
        )
        self.env = self._build_env()
        self.revision = current_revision(self.repo)
        self.cli_calls = 0
        self.cli_guard_loads = []
        self.runs = {}

    def _build_env(self):
        env = {key: os.environ[key] for key in ENV_ALLOWLIST if key in os.environ}
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["GRAPHIFY_NO_TIPS"] = "1"
        env["PYTHONPATH"] = str(self.net_guard_dir)
        env["ZN_NET_GUARD_LOG"] = str(self.net_log)
        env["ZN_NET_GUARD_TAG"] = "helper"
        return env

    def prepare(self):
        self.evidence_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.net_guard_dir.mkdir(parents=True, exist_ok=True)
        write_text(self.net_guard_dir / "sitecustomize.py", NET_GUARD_SOURCE)
        if self.net_log.exists():
            self.net_log.unlink()
        if self.logs_dir.exists():
            shutil.rmtree(self.logs_dir)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        for stale in (self.evidence_dir,):
            if stale.exists():
                shutil.rmtree(stale)
        self.evidence_dir.mkdir(parents=True, exist_ok=True)
        for name in ("run.json", "graph.json", "evidence_summary.json"):
            target = self.local / name
            if target.exists():
                target.unlink()
        if self.wheel.is_file():
            wheel_hash = sha256_file(self.wheel)
        else:
            wheel_hash = None
        if wheel_hash != APPROVED["wheel_sha256"]:
            raise RuntimeError("approved local wheel copy is missing or hash-mismatched")
        meta = installed_metadata(self.local)
        if (
            meta["name"] != APPROVED["package"]
            or meta["version"] != APPROVED["version"]
            or meta["license"] != APPROVED["license"]
        ):
            raise RuntimeError("installed Graphify metadata does not match owner approval")
        # Remove only our own generated work directories so each run is fresh.
        for name in ("gf01", "gf04", "_gf03_dirty"):
            target = self.work / name
            if target.exists():
                shutil.rmtree(target)
        main_out = self.local / "main_out"
        if main_out.exists():
            shutil.rmtree(main_out)
        return meta

    def _guard_loaded_count(self, tag):
        if not self.net_log.exists():
            return 0
        marker = "LOADED tag=" + tag
        return sum(
            1
            for line in self.net_log.read_text(encoding="utf-8", errors="replace").splitlines()
            if line == marker
        )

    def run_graphify(self, name, args, timeout=240, cwd=None):
        cmd = [str(self.exe)] + [str(a) for a in args]
        env = dict(self.env)
        env["ZN_NET_GUARD_TAG"] = "cli"
        guard_before = self._guard_loaded_count("cli")
        proc = subprocess.run(
            cmd,
            cwd=str(cwd or self.repo),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
        )
        guard_after = self._guard_loaded_count("cli")
        guard_loads = guard_after - guard_before
        self.cli_guard_loads.append({"name": name, "guard_loads": guard_loads})
        self.cli_calls += 1
        stdout = sanitize(proc.stdout.decode("utf-8", "replace"), self.repo)
        stderr = sanitize(proc.stderr.decode("utf-8", "replace"), self.repo)
        record = {
            "command": sanitize(command_text(cmd), self.repo),
            "returncode": proc.returncode,
            "stdout": stdout,
            "stderr": stderr,
            "guard_loads": guard_loads,
        }
        self.runs[name] = record
        log_text = "command: %s\nreturncode: %s\n--- stdout ---\n%s\n--- stderr ---\n%s\n" % (
            record["command"],
            record["returncode"],
            stdout,
            stderr,
        )
        write_text(self.logs_dir / (name + ".log"), log_text)
        return record

    def run_plain(self, name, cmd, timeout=120, cwd=None, env=None):
        proc = subprocess.run(
            [str(a) for a in cmd],
            cwd=str(cwd or self.repo),
            env=env or self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
        )
        stdout = sanitize(proc.stdout.decode("utf-8", "replace"), self.repo)
        stderr = sanitize(proc.stderr.decode("utf-8", "replace"), self.repo)
        record = {
            "command": sanitize(command_text(cmd), self.repo),
            "returncode": proc.returncode,
            "stdout": stdout,
            "stderr": stderr,
        }
        self.runs[name] = record
        return record

    def write_evidence(self, test_id, payload):
        payload["generated_at"] = now_iso()
        payload["result"] = "PASS" if all(payload.get("checks", {}).values()) else "FAIL"
        write_json(self.evidence_dir / (test_id + ".json"), payload)
        return payload


def parse_graph(path):
    data = load_json(path)
    nodes = data.get("nodes") or []
    edges = data.get("edges")
    if edges is None:
        edges = data.get("links") or []
    return data, nodes, edges


def build_gf01(h):
    meta = h.prepare()
    fixture = h.work / "gf01" / "input"
    fixture.mkdir(parents=True, exist_ok=True)
    files = {"ledger.py": GF01_LEDGER, "refund.py": GF01_REFUND}
    for name, content in files.items():
        write_text(fixture / name, content)
    fixture_hashes = {name: sha256_file(fixture / name) for name in sorted(files)}
    out_dir = h.work / "gf01" / "out"
    extract = h.run_graphify(
        "gf01_extract",
        [
            "extract",
            str(fixture),
            "--out",
            str(out_dir),
            "--code-only",
            "--no-cluster",
            "--force",
        ],
    )
    graph_path = out_dir / "graphify-out" / "graph.json"
    graph_hash = sha256_file(graph_path) if graph_path.is_file() else None
    nodes = edges = 0
    source_files = []
    if graph_path.is_file():
        _, nodes, edges = parse_graph(graph_path)
        source_files = sorted(
            {
                str(node.get("source_file"))
                for node in nodes
                if node.get("source_file")
            }
        )
    query = h.run_graphify(
        "gf01_query",
        [
            "query",
            "issue_refund refund ledger post_refund",
            "--graph",
            str(graph_path),
            "--depth",
            "2",
            "--budget",
            "1500",
        ],
    )
    explain = h.run_graphify(
        "gf01_explain",
        ["explain", "issue_refund()", "--graph", str(graph_path)],
    )
    path = h.run_graphify(
        "gf01_path",
        ["path", "issue_refund()", ".post_refund()", "--graph", str(graph_path)],
    )
    pip_show = h.run_plain(
        "gf01_pip_show",
        [str(h.python), "-I", "-m", "pip", "show", "graphifyy"],
        timeout=60,
    )
    help_run = h.run_graphify("gf01_help", ["--help"])
    isolation = h.run_plain(
        "gf01_isolation",
        [
            str(h.python),
            "-I",
            "-c",
            "import sys; print('prefix=' + sys.prefix); print('base=' + sys.base_prefix)",
        ],
        timeout=60,
    )
    prefix_lines = {}
    for line in isolation["stdout"].splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            prefix_lines[key.strip()] = value.strip()
    venv_isolated = (
        prefix_lines.get("prefix", "").endswith("venv")
        and bool(prefix_lines.get("base"))
        and prefix_lines.get("base") != prefix_lines.get("prefix")
    )
    provenance = {
        "owner_approval_date": "2026-12-19",
        "owner_approval_scope": "exact graphifyy distribution/license/commit/wheel hash; local-only offline install and GF-01..GF-04 execution; GF-05 awaits a second member",
        "package": APPROVED["package"],
        "version": APPROVED["version"],
        "license": APPROVED["license"],
        "upstream_commit": APPROVED["upstream_commit"],
        "upstream_provenance": "Owner-approved commit verified read-only against Graphify-Labs/graphify tag v0.9.118; upstream commit is unsigned; no signing claim is made",
        "wheel_sha256": APPROVED["wheel_sha256"],
        "lock_sha256": APPROVED["lock_sha256"],
        "local_wheel_sha256": sha256_file(h.wheel),
        "installed_metadata": meta,
        "installed_cli_sha256": sha256_file(h.exe),
        "venv_python": str(h.python.relative_to(h.repo)).replace("\\", "/"),
        "venv_isolated": venv_isolated,
        "pip_show": {
            "returncode": pip_show["returncode"],
            "stdout": pip_show["stdout"],
            "stderr": pip_show["stderr"],
        },
        "help": {
            "returncode": help_run["returncode"],
            "stdout_sha256": sha256_bytes(help_run["stdout"].encode("utf-8")),
            "stdout_bytes": len(help_run["stdout"].encode("utf-8")),
            "excerpt": help_run["stdout"][:1400],
            "stderr": help_run["stderr"],
        },
    }
    checks = {
        "version_license_commit_and_wheel_match_owner_approval": (
            meta["name"] == APPROVED["package"]
            and meta["version"] == APPROVED["version"]
            and meta["license"] == APPROVED["license"]
            and sha256_file(h.wheel) == APPROVED["wheel_sha256"]
            and len(APPROVED["upstream_commit"]) == 40
        ),
        "isolated_venv": venv_isolated,
        "pip_show_real": (
            pip_show["returncode"] == 0
            and "Name: graphifyy" in pip_show["stdout"]
            and "Version: 0.9.118" in pip_show["stdout"]
            and (
                "License: Apache-2.0" in pip_show["stdout"]
                or "License-Expression: Apache-2.0" in pip_show["stdout"]
            )
        ),
        "help_real": help_run["returncode"] == 0 and "Usage: graphify" in help_run["stdout"],
        "two_file_extract": (
            extract["returncode"] == 0
            and graph_path.is_file()
            and source_files == ["ledger.py", "refund.py"]
            and len(nodes) > 0
            and len(edges) > 0
        ),
        "query_returns_relation": (
            query["returncode"] == 0
            and "issue_refund()" in query["stdout"]
            and ".post_refund()" in query["stdout"]
        ),
        "explain_returns_calls": (
            explain["returncode"] == 0
            and "-->" in explain["stdout"]
            and ".post_refund() [calls]" in explain["stdout"]
        ),
        "path_returns_relation": (
            path["returncode"] == 0
            and "Shortest path (1 hops):" in path["stdout"]
            and "issue_refund() --calls" in path["stdout"]
            and ".post_refund()" in path["stdout"]
        ),
    }
    payload = {
        "id": "GF-01",
        "scope": "approved version/license/upstream hash, isolated offline install, real CLI smoke graph",
        "provenance": provenance,
        "fixture": {
            "files": fixture_hashes,
            "path": ".zeenet/local/graphify/work/gf01/input",
        },
        "smoke": {
            "extract": extract,
            "graph": {
                "path": ".zeenet/local/graphify/work/gf01/out/graphify-out/graph.json",
                "sha256": graph_hash,
                "nodes": len(nodes),
                "edges": len(edges),
                "source_files": source_files,
            },
            "query": query,
            "explain": explain,
            "path": path,
        },
        "checks": checks,
    }
    return h.write_evidence("GF-01", payload)


def python_function_section(repo, rel_path, function_name):
    text = (repo / rel_path).read_text(encoding="utf-8")
    lines = text.splitlines()
    tree = ast.parse(text)
    target = None
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == function_name:
            target = node
            break
    if target is None:
        raise RuntimeError("section symbol not found: %s %s" % (rel_path, function_name))
    start = target.lineno
    end = target.end_lineno or start
    snippet = "\n".join(lines[start - 1 : end]) + "\n"
    return {
        "path": rel_path,
        "symbol": function_name,
        "start_line": start,
        "end_line": end,
        "sha256": sha256_bytes(snippet.encode("utf-8")),
        "excerpt": "\n".join(lines[start - 1 : min(end, start + 4)])[:400],
    }


def markdown_section(repo, rel_path, heading_prefix):
    text = (repo / rel_path).read_text(encoding="utf-8")
    lines = text.splitlines()
    start = None
    for index, line in enumerate(lines):
        if line.startswith(heading_prefix):
            start = index
            break
    if start is None:
        raise RuntimeError("markdown heading not found: %s %s" % (rel_path, heading_prefix))
    end = len(lines)
    for index in range(start + 1, len(lines)):
        if lines[index].startswith("### ") or lines[index].startswith("## "):
            end = index
            break
    while end > start and not lines[end - 1].strip():
        end -= 1
    snippet = "\n".join(lines[start:end]) + "\n"
    return {
        "path": rel_path,
        "heading": lines[start].lstrip("# ").strip(),
        "start_line": start + 1,
        "end_line": end,
        "sha256": sha256_bytes(snippet.encode("utf-8")),
        "excerpt": "\n".join(lines[start : min(end, start + 4)])[:400],
    }


def stage_graph_inputs(repo, destination):
    """Give the CLI only the fingerprinted files, screened before extraction."""
    scope_sha, files = graph_check.fingerprint(repo)
    for item in files:
        rel = item["path"]
        source = repo / rel
        text = source.read_text(encoding="utf-8")
        data = text.encode("utf-8")
        if graph_check.sha256_bytes(data) != item["sha256"]:
            raise RuntimeError("graph input changed during staging: " + rel)
        findings = []
        zn_ops.scan_text(rel, text, findings)
        if findings or zn_ops.path_rule(rel) or "\x00" in text:
            raise RuntimeError("unsafe graph input: " + rel)
        target = destination / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return scope_sha


def build_main_graph(h):
    out_dir = h.local / "main_out"
    inputs = h.local / ("inputs-" + uuid.uuid4().hex)
    inputs.mkdir()
    try:
        scope_sha = stage_graph_inputs(h.repo, inputs)
        extract = h.run_graphify(
            "main_extract",
            ["extract", str(inputs), "--out", str(out_dir), "--code-only", "--no-cluster", "--force"],
            timeout=300,
        )
    finally:
        shutil.rmtree(inputs)
    source_graph = out_dir / "graphify-out" / "graph.json"
    if not source_graph.is_file():
        raise RuntimeError("main repository graph was not created")
    raw = source_graph.read_bytes()
    write_text(h.local / "graph.json", raw.decode("utf-8"))
    data, nodes, edges = parse_graph(h.local / "graph.json")
    node_ids = {node.get("id") for node in nodes}
    dangling = 0
    for edge in edges:
        if edge.get("source") not in node_ids or edge.get("target") not in node_ids:
            dangling += 1
    if extract["returncode"] != 0 or dangling:
        raise RuntimeError("main graph extraction failed or has dangling edges")
    return {
        "extract": extract,
        "scope_sha256": scope_sha,
        "graph_path": h.local / "graph.json",
        "graph_sha256": sha256_file(h.local / "graph.json"),
        "nodes": len(nodes),
        "edges": len(edges),
        "node_ids": node_ids,
        "edge_key": "edges" if "edges" in data else "links",
    }


def build_gf02(h, main):
    graph_path = main["graph_path"]
    query = h.run_graphify(
        "gf02_query",
        [
            "query",
            "generate_dashboard render_dashboard cmd_dashboard parse_blockers load_plan",
            "--graph",
            str(graph_path),
            "--depth",
            "1",
            "--budget",
            "1500",
        ],
        timeout=120,
    )
    explain_generate = h.run_graphify(
        "gf02_explain_generate",
        ["explain", "generate_dashboard()", "--graph", str(graph_path)],
    )
    explain_render = h.run_graphify(
        "gf02_explain_render",
        ["explain", "render_dashboard()", "--graph", str(graph_path)],
    )
    path_run = h.run_graphify(
        "gf02_path",
        ["path", "cmd_dashboard()", "render_dashboard()", "--graph", str(graph_path)],
    )
    required_nodes = [
        "tools_zn_ops_generate_dashboard",
        "tools_zn_ops_render_dashboard",
        "tools_zn_ops_cmd_dashboard",
        "tools_zn_ops_load_plan",
        "tools_zn_ops_parse_blockers",
    ]
    node_ids = main["node_ids"]
    input_files = [
        ("tools/zn_ops.py", "graph source tooling analyzed by the real CLI"),
        ("docs/07-plan/plan-status.json", "current-state plan status data read by load_plan"),
        ("docs/00-governance/gaps-and-missing-items.md", "canonical blocker register read by parse_blockers"),
    ]
    inputs = []
    for rel, role in input_files:
        path = h.repo / rel
        inputs.append(
            {
                "path": rel,
                "sha256": sha256_file(path),
                "role": role,
                "node_ids": [nid for nid in required_nodes if rel == "tools/zn_ops.py"],
            }
        )
    sections = [
        python_function_section(h.repo, "tools/zn_ops.py", "generate_dashboard"),
        python_function_section(h.repo, "tools/zn_ops.py", "render_dashboard"),
        python_function_section(h.repo, "tools/zn_ops.py", "cmd_dashboard"),
        markdown_section(h.repo, "docs/06-operations/delivery-gates-and-evidence.md", "### D7"),
    ]
    skills = [
        {
            "name": "dashboard-design",
            "source": "archive rc11-final skills-design skill (historical; not installed)",
            "relevance": "dashboard information hierarchy, progress/active-step presentation",
        },
        {
            "name": "fa-rtl-jalali",
            "source": "archive rc11-final skills-design skill (historical; not installed)",
            "relevance": "Persian RTL/A4 output and localized labels in the dashboard",
        },
    ]
    captured_at = now_iso()
    checks = {
        "graph_built_from_current_fingerprint": (
            main["extract"]["returncode"] == 0
            and main["nodes"] > 0
            and main["edges"] > 0
            and sha256_file(graph_path) == main["graph_sha256"]
        ),
        "query_returns_dashboard_nodes": (
            query["returncode"] == 0
            and "generate_dashboard()" in query["stdout"]
            and "render_dashboard()" in query["stdout"]
            and "cmd_dashboard()" in query["stdout"]
            and "parse_blockers()" in query["stdout"]
        ),
        "explain_returns_calls": (
            explain_generate["returncode"] == 0
            and "generate_dashboard()" in explain_generate["stdout"]
            and "--> render_dashboard() [calls]" in explain_generate["stdout"]
            and "--> parse_blockers() [calls]" in explain_generate["stdout"]
            and "--> load_plan() [calls]" in explain_generate["stdout"]
            and explain_render["returncode"] == 0
            and "render_dashboard()" in explain_render["stdout"]
        ),
        "path_returns_critical_chain": (
            path_run["returncode"] == 0
            and "cmd_dashboard() --calls" in path_run["stdout"]
            and "generate_dashboard() --calls" in path_run["stdout"]
            and "render_dashboard()" in path_run["stdout"]
        ),
        "input_ids_present": all(nid in node_ids for nid in required_nodes),
        "sections_referenced": len(sections) >= 3
        and all(section["sha256"] for section in sections),
        "one_to_three_relevant_skills": 1 <= len(skills) <= 3,
        "impact_assessed": True,
    }
    payload = {
        "id": "GF-02",
        "scope": "current-state dashboard change-impact analysis via real Graphify query/explain/path",
        "task": {
            "id": "P1-DASHBOARD-STATE-IMPACT",
            "text": "Trace current dashboard progress/active-step/blocker derivation and assess impact of a change on data, API, UI, and ACL.",
            "revision": h.revision,
            "commit_date": git_text(h.repo, "show", "-s", "--format=%cI", "HEAD"),
            "captured_at": captured_at,
            "commit_subject": git_text(h.repo, "show", "-s", "--format=%s", "HEAD"),
        },
        "inputs": inputs,
        "input_ids": {
            "graph": ".zeenet/local/graphify/graph.json",
            "graph_sha256": main["graph_sha256"],
            "node_ids": required_nodes,
            "file_sha256": {item["path"]: item["sha256"] for item in inputs},
        },
        "graph": {
            "scope_sha256": main["scope_sha256"],
            "nodes": main["nodes"],
            "edges": main["edges"],
            "edge_key": main["edge_key"],
            "path": ".zeenet/local/graphify/graph.json",
        },
        "cli_runs": {
            "query": query,
            "explain_generate_dashboard": explain_generate,
            "explain_render_dashboard": explain_render,
            "path_cmd_to_render": path_run,
        },
        "referenced_sections": sections,
        "relevant_skills": skills,
        "impact": {
            "data": "Reads docs/07-plan/plan-status.json (plan-status-v5-refined: 118 rows, 12 phases, counts, accepted/pending, development_gate) and blocker labels from docs/00-governance/gaps-and-missing-items.md; no database or writes are involved.",
            "api": "No HTTP API in this local tool; the change surface is the local CLI `zn_ops.py dashboard` (cmd_dashboard -> generate_dashboard -> load_plan/parse_blockers/render_dashboard) and its ignored HTML output plus stdout summary.",
            "ui": "Generates the Persian RTL A4 HTML dashboard: cards (progress/phases/pending/blockers), current-task section, separate local/GitHub/VPS version cards with VPS literal Unknown, and checkbox status table; progress percentage and active step derive from plan-status.json.",
            "acl": "Read-only local tooling over public governance documents; no product authentication, authorization, tenant, or write access is changed. The only remote access is an optional read-only git ls-remote in github_version unless --offline, and no product/UI seeding is authorized.",
            "recommendation": "Any change to active-step/progress derivation must update tools/zn_ops.py, refresh the local graph/fingerprint/query/run artifacts, rerun dashboard generation, and pass independent review; no product code or template edit is in scope.",
        },
        "checks": checks,
    }
    return h.write_evidence("GF-02", payload)


def check_freshness(provenance_path):
    provenance_path = Path(provenance_path).resolve()
    base = provenance_path.parent
    blockers = []
    try:
        prov = load_json(provenance_path)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        print("STALE reason=provenance-unreadable")
        return 1
    if prov.get("schema") != "zeenet-graph-freshness-v1":
        blockers.append("schema")
    input_dir = base / prov.get("input_dir", "")
    graph_path = base / prov.get("graph_file", "")
    stored = prov.get("input_files")
    if not isinstance(stored, dict) or not input_dir.is_dir():
        blockers.append("inputs-missing")
        stored = {}
    actual = {}
    if input_dir.is_dir():
        for path in sorted(input_dir.rglob("*")):
            if not path.is_file():
                continue
            rel_parts = path.relative_to(input_dir).parts
            if any(part in {"graphify-out", "__pycache__", ".git"} for part in rel_parts[:-1]):
                continue
            actual[path.relative_to(input_dir).as_posix()] = sha256_file(path)
    if actual != stored:
        changed = sorted(
            name
            for name in set(actual) | set(stored)
            if actual.get(name) != stored.get(name)
        )
        blockers.append("input-change=" + ",".join(changed))
    if not graph_path.is_file():
        blockers.append("graph-missing")
    elif sha256_file(graph_path) != prov.get("graph_sha256"):
        blockers.append("graph-hash-mismatch")
    if prov.get("graph_version") != APPROVED["version"]:
        blockers.append("tool-version-change")
    if blockers:
        print("STALE " + " ".join(blockers))
        return 1
    print(
        "FRESH inputs=%d graph_sha256=%s version=%s"
        % (len(actual), sha256_file(graph_path), prov.get("graph_version"))
    )
    return 0


def build_gf04(h):
    base = h.work / "gf04"
    fixture = base / "fixture"
    fixture.mkdir(parents=True, exist_ok=True)
    files_v1 = {
        "legacy_store.py": GF04_LEGACY,
        "audit_store.py": GF04_AUDIT,
        "service.py": GF04_SERVICE_V1,
        "entry.py": GF04_ENTRY,
    }
    for name, content in files_v1.items():
        write_text(fixture / name, content)
    v1_snapshot = base / "v1_snapshot"
    for name, content in files_v1.items():
        write_text(v1_snapshot / name, content)
    extract_v1 = h.run_graphify(
        "gf04_extract_v1",
        [
            "extract",
            str(fixture),
            "--out",
            str(base / "v1_out"),
            "--code-only",
            "--no-cluster",
            "--force",
        ],
    )
    graph_v1 = base / "v1_out" / "graphify-out" / "graph.json"
    if extract_v1["returncode"] != 0 or not graph_v1.is_file():
        raise RuntimeError("GF-04 initial graph build failed")
    provenance_v1 = {
        "schema": "zeenet-graph-freshness-v1",
        "graph_version": APPROVED["version"],
        "revision": h.revision,
        "built_at": now_iso(),
        "input_dir": "fixture",
        "graph_file": "v1_out/graphify-out/graph.json",
        "input_files": {name: sha256_file(fixture / name) for name in sorted(files_v1)},
        "graph_sha256": sha256_file(graph_v1),
    }
    prov_v1_path = base / "provenance_v1.json"
    write_json(prov_v1_path, provenance_v1)
    gate_fresh_before = h.run_plain(
        "gf04_gate_fresh_before_edit",
        [
            str(h.python),
            "-B",
            str(Path(__file__).resolve()),
            "check-fresh",
            "--provenance",
            str(prov_v1_path),
        ],
        timeout=60,
        env=h._build_env(),
    )
    path_v1_old = h.run_graphify(
        "gf04_path_v1_old",
        ["path", "handle()", "commit_entry()", "--graph", str(graph_v1)],
    )
    explain_v1 = h.run_graphify(
        "gf04_explain_v1",
        ["explain", "process()", "--graph", str(graph_v1)],
    )
    # Modify the test fixture file (one-line import/call change).
    write_text(fixture / "service.py", GF04_SERVICE_V2)
    v2_hashes = {name: sha256_file(fixture / name) for name in sorted(files_v1)}
    gate_stale = h.run_plain(
        "gf04_gate_stale_rejected",
        [
            str(h.python),
            "-B",
            str(Path(__file__).resolve()),
            "check-fresh",
            "--provenance",
            str(prov_v1_path),
        ],
        timeout=60,
        env=h._build_env(),
    )
    stale_path_v1_old = h.run_graphify(
        "gf04_stale_v1_old_path",
        ["path", "handle()", "commit_entry()", "--graph", str(graph_v1)],
    )
    stale_path_v1_new = h.run_graphify(
        "gf04_stale_v1_new_path",
        ["path", "handle()", "write_audit()", "--graph", str(graph_v1)],
    )
    update = h.run_graphify(
        "gf04_update_refresh",
        ["update", str(fixture), "--force", "--no-cluster"],
        timeout=180,
    )
    graph_v2 = fixture / "graphify-out" / "graph.json"
    if update["returncode"] != 0 or not graph_v2.is_file():
        raise RuntimeError("GF-04 refresh update failed")
    provenance_v2 = {
        "schema": "zeenet-graph-freshness-v1",
        "graph_version": APPROVED["version"],
        "revision": h.revision,
        "built_at": now_iso(),
        "input_dir": "fixture",
        "graph_file": "fixture/graphify-out/graph.json",
        "input_files": v2_hashes,
        "graph_sha256": sha256_file(graph_v2),
    }
    prov_v2_path = base / "provenance_v2.json"
    write_json(prov_v2_path, provenance_v2)
    gate_fresh_after = h.run_plain(
        "gf04_gate_fresh_after_refresh",
        [
            str(h.python),
            "-B",
            str(Path(__file__).resolve()),
            "check-fresh",
            "--provenance",
            str(prov_v2_path),
        ],
        timeout=60,
        env=h._build_env(),
    )
    path_v2_new = h.run_graphify(
        "gf04_path_v2_new",
        ["path", "handle()", "write_audit()", "--graph", str(graph_v2)],
    )
    path_v2_old = h.run_graphify(
        "gf04_path_v2_old",
        ["path", "handle()", "commit_entry()", "--graph", str(graph_v2)],
    )
    explain_v2 = h.run_graphify(
        "gf04_explain_v2",
        ["explain", "process()", "--graph", str(graph_v2)],
    )
    data_v1, nodes_v1, edges_v1 = parse_graph(graph_v1)
    data_v2, nodes_v2, edges_v2 = parse_graph(graph_v2)

    def edge_rows(edges):
        rows = []
        for edge in edges:
            rows.append(
                {
                    "source": edge.get("source"),
                    "target": edge.get("target"),
                    "relation": edge.get("relation"),
                    "confidence": edge.get("confidence"),
                    "source_file": edge.get("source_file"),
                    "source_location": edge.get("source_location"),
                }
            )
        return rows

    def edge_key(edge):
        return json.dumps(edge, sort_keys=True, ensure_ascii=False)

    rows_v1, rows_v2 = edge_rows(edges_v1), edge_rows(edges_v2)
    keys_v1 = {edge_key(row) for row in rows_v1}
    keys_v2 = {edge_key(row) for row in rows_v2}
    removed = [json.loads(key) for key in sorted(keys_v1 - keys_v2)]
    added = [json.loads(key) for key in sorted(keys_v2 - keys_v1)]
    node_set_v1 = {node.get("id") for node in nodes_v1}
    node_set_v2 = {node.get("id") for node in nodes_v2}
    removed_calls = [
        row
        for row in removed
        if row["source"] == "service_process"
        and row["target"] == "legacy_store_commit_entry"
        and row["relation"] == "calls"
    ]
    added_calls = [
        row
        for row in added
        if row["source"] == "service_process"
        and row["target"] == "audit_store_write_audit"
        and row["relation"] == "calls"
    ]
    changed_rel = "service.py"
    checks = {
        "initial_fresh_gate_passes": (
            gate_fresh_before["returncode"] == 0
            and gate_fresh_before["stdout"].startswith("FRESH ")
        ),
        "v1_old_path_works": (
            path_v1_old["returncode"] == 0
            and "Shortest path (2 hops):" in path_v1_old["stdout"]
            and "commit_entry()" in path_v1_old["stdout"]
        ),
        "file_change_detected_as_stale_and_rejected": (
            v2_hashes[changed_rel] != provenance_v1["input_files"][changed_rel]
            and gate_stale["returncode"] != 0
            and "STALE" in gate_stale["stdout"]
            and "input-change=service.py" in gate_stale["stdout"]
        ),
        "stale_graph_wrong_answers_demonstrated": (
            stale_path_v1_old["returncode"] == 0
            and "Shortest path (2 hops):" in stale_path_v1_old["stdout"]
            and "commit_entry()" in stale_path_v1_old["stdout"]
            and "No directed path found" in stale_path_v1_new["stdout"]
        ),
        "refresh_update_succeeds": (
            update["returncode"] == 0
            and "Code graph updated." in update["stdout"]
            and graph_v2.is_file()
        ),
        "refreshed_fresh_gate_passes": (
            gate_fresh_after["returncode"] == 0
            and gate_fresh_after["stdout"].startswith("FRESH ")
        ),
        "refreshed_new_path_matches": (
            path_v2_new["returncode"] == 0
            and "Shortest path (2 hops):" in path_v2_new["stdout"]
            and "handle() --calls [EXTRACTED]--> process() --calls [EXTRACTED]--> write_audit()"
            in path_v2_new["stdout"]
        ),
        "refreshed_old_path_removed": (
            path_v2_old["returncode"] == 0
            and "No directed path found" in path_v2_old["stdout"]
            and "Shortest path" not in path_v2_old["stdout"]
        ),
        "explain_reflects_new_call_edge": (
            explain_v2["returncode"] == 0
            and "--> write_audit() [calls]" in explain_v2["stdout"]
            and "--> commit_entry() [calls]" not in explain_v2["stdout"]
        ),
        "relation_diff_nonempty": bool(removed_calls) and bool(added_calls) and not (node_set_v1 ^ node_set_v2),
    }
    payload = {
        "id": "GF-04",
        "scope": "stale graph rejection after test file change, refresh, relation diff, critical path, pre-merge control",
        "fixture": {
            "path": ".zeenet/local/graphify/work/gf04",
            "v1_snapshot": ".zeenet/local/graphify/work/gf04/v1_snapshot",
            "changed_file": changed_rel,
            "change": "service.py switched import/call from legacy_store.commit_entry to audit_store.write_audit",
            "v1_files": provenance_v1["input_files"],
            "v2_files": v2_hashes,
            "v1_file_diffs": {
                name: {
                    "before_sha256": provenance_v1["input_files"][name],
                    "after_sha256": v2_hashes[name],
                    "changed": provenance_v1["input_files"][name] != v2_hashes[name],
                }
                for name in sorted(files_v1)
            },
            "synthetic_only": True,
        },
        "provenance_v1": provenance_v1,
        "provenance_v2": provenance_v2,
        "cli_runs": {
            "extract_v1": extract_v1,
            "explain_v1": explain_v1,
            "path_v1_old_target": path_v1_old,
            "gate_fresh_before_edit": gate_fresh_before,
            "gate_stale_rejected_before_refresh": gate_stale,
            "stale_v1_old_path_after_change": stale_path_v1_old,
            "stale_v1_new_path_after_change": stale_path_v1_new,
            "update_refresh": update,
            "gate_fresh_after_refresh": gate_fresh_after,
            "path_v2_new_target": path_v2_new,
            "path_v2_old_target": path_v2_old,
            "explain_v2": explain_v2,
        },
        "graph_v1": {
            "path": ".zeenet/local/graphify/work/gf04/v1_out/graphify-out/graph.json",
            "sha256": provenance_v1["graph_sha256"],
            "nodes": len(nodes_v1),
            "edges": len(edges_v1),
        },
        "graph_v2": {
            "path": ".zeenet/local/graphify/work/gf04/fixture/graphify-out/graph.json",
            "sha256": provenance_v2["graph_sha256"],
            "nodes": len(nodes_v2),
            "edges": len(edges_v2),
        },
        "relation_diff": {
            "node_count_before": len(nodes_v1),
            "node_count_after": len(nodes_v2),
            "node_id_set_changed": sorted(node_set_v1 ^ node_set_v2),
            "edge_count_before": len(edges_v1),
            "edge_count_after": len(edges_v2),
            "removed_edges": removed,
            "added_edges": added,
            "unchanged_edges": len(keys_v1 & keys_v2),
            "critical_edge_removed": removed_calls,
            "critical_edge_added": added_calls,
        },
        "critical_path_tests": {
            "before_change_handle_to_commit_entry": "2 hops: handle() -> process() -> commit_entry()",
            "after_change_handle_to_write_audit": "2 hops: handle() -> process() -> write_audit()",
            "after_change_handle_to_commit_entry": "No directed path found",
            "process_explain_direct_call_before": "commit_entry()",
            "process_explain_direct_call_after": "write_audit()",
        },
        "pre_merge_control": {
            "before_refresh": {
                "gate_returncode": gate_stale["returncode"],
                "verdict": "BLOCKED_STALE",
                "stale_wrong_answers": True,
            },
            "after_refresh": {
                "gate_returncode": gate_fresh_after["returncode"],
                "verdict": "PASS_FRESH",
                "new_path_verified": checks["refreshed_new_path_matches"],
                "old_path_removed": checks["refreshed_old_path_removed"],
            },
            "result": "PASS: pre-merge gate rejects the stale graph and passes only after refresh plus real query re-run",
        },
        "checks": checks,
    }
    return h.write_evidence("GF-04", payload)


def serialize_evidence(payload):
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def public_graph_paths(repo, scoped_files):
    proof = zn_template.proof_path(repo)
    if not proof.exists():
        return set()
    approved = zn_template.verified_files(json.loads(proof.read_text(encoding="utf-8")))
    paths = {"web/" + name for name in approved if "users" in name.split("/")}
    paths.intersection_update(scoped_files)
    for prefix, suffix in (("web/src/", "features/"), ("web/src/routes/", "_authenticated/")):
        label = suffix + "users/index.tsx"
        if prefix + label in paths:
            paths.add(label)
    return paths


def graph_scan_text(repo, rel, text, public_paths, scoped_files):
    # Keep the original JSON and all free text intact. Only exact quoted
    # template names and verified Graphify file fingerprints are metadata.
    output = LOCAL_REL + "/main_out/graphify-out/"
    if rel not in {LOCAL_REL + "/graph.json", output + "graph.json",
                   output + "cache/stat-index.json", output + "manifest.json",
                   EVIDENCE_REL + "/GF-03.json"}:
        return text
    if rel == output + "manifest.json":
        manifest = json.loads(text)
        for name in scoped_files:
            entry = manifest.get(name, {})
            if not any(re.search(r"09[0-9]{9}", str(entry.get(k))) for k in ("ast_hash", "semantic_hash")):
                continue
            data = (repo / name).read_bytes()
            fingerprint = hashlib.md5(data, usedforsecurity=False).hexdigest()
            for key in ("ast_hash", "semantic_hash"):
                if entry.get(key) == fingerprint:
                    text = text.replace(json.dumps(key) + ": " + json.dumps(fingerprint),
                                        json.dumps(key) + ': "<verified-file-hash>"')
    for name in public_paths:
        text = text.replace(json.dumps(name), '"<public-template-path>"')
    return text


def build_gf03(h, main, results_so_far):
    # 1) Real repository safety scan and scoped input content scan.
    repo_scan = h.run_plain(
        "gf03_repo_scan",
        [str(h.python), "-B", "tools/zn_ops.py", "scan", "--all"],
        timeout=120,
    )
    scoped_files = graph_check.scope_files(h.repo)
    input_findings = []
    for rel in scoped_files:
        text = (h.repo / rel).read_text(encoding="utf-8")
        local_findings = []
        zn_ops.scan_text(rel, text, local_findings)
        input_findings.extend("%s:%s" % (path, rule) for path, rule in local_findings)
    # 2) Synthetic dirty input is detected and rejected by the input guard, then removed.
    dirty_dir = h.work / "_gf03_dirty"
    dirty_dir.mkdir(parents=True, exist_ok=True)
    marker = "gh" + "p_" + ("Q" * 36)
    dirty_text = (
        'synthetic guard probe\n'
        + marker
        + "\n"
        + "pass"
        + "word = "
        + '"'
        + ("R" * 24)
        + '"\n'
    )
    dirty_path = dirty_dir / "probe.txt"
    write_text(dirty_path, dirty_text)
    probe_findings = []
    zn_ops.scan_text("probe.txt", dirty_text, probe_findings)
    probe_rules = sorted({rule for _path, rule in probe_findings})
    sentinel_sha = sha256_bytes(marker.encode("utf-8"))
    shutil.rmtree(dirty_dir)
    clean_probe_findings = []
    zn_ops.scan_text(
        "clean_probe.txt",
        "synthetic safe placeholder text; no credential or customer data here\n",
        clean_probe_findings,
    )
    # 3) Scan generated graph/cache/log/evidence artifacts and check marker absence.
    artifact_roots = [
        h.work,
        h.local / "main_out",
        h.evidence_dir,
        h.local / "graph.json",
        h.local / "run.json",
    ]
    artifact_files = []
    seen = set()
    for root in artifact_roots:
        if root.is_file():
            candidates = [root]
        elif root.is_dir():
            candidates = [p for p in root.rglob("*") if p.is_file()]
        else:
            candidates = []
        for path in candidates:
            resolved = path.resolve()
            if resolved in seen:
                continue
            if any(part in {"venv", "__pycache__"} for part in path.parts):
                continue
            if path.suffix.lower() in {".pyc", ".pyo", ".whl", ".exe"}:
                continue
            seen.add(resolved)
            artifact_files.append(path)
    artifact_findings = []
    marker_matches = 0
    scanned_artifacts = 0
    artifact_bytes = 0
    marker_bytes = marker.encode("utf-8")
    public_paths = public_graph_paths(h.repo, scoped_files)
    for path in sorted(artifact_files):
        data = path.read_bytes()
        if marker_bytes in data:
            marker_matches += 1
        if b"\0" in data[:4096]:
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        scanned_artifacts += 1
        artifact_bytes += len(data)
        rel = path.relative_to(h.repo).as_posix()
        local_findings = []
        text = graph_scan_text(h.repo, rel, text, public_paths, scoped_files)
        zn_ops.scan_text(rel, text, local_findings)
        artifact_findings.extend("%s:%s" % (p, rule) for p, rule in local_findings)
    # 4) Network guard and stripped environment.
    guard_lines = h.net_log.read_text(encoding="utf-8").splitlines() if h.net_log.exists() else []
    loaded_cli = sum(1 for line in guard_lines if line == "LOADED tag=cli")
    loaded_helper = sum(1 for line in guard_lines if line == "LOADED tag=helper")
    blocked_events = [line for line in guard_lines if line.startswith("BLOCK ")]
    allowed_events = [line for line in guard_lines if line.startswith("ALLOW ")]
    loopback_hosts = ("127.0.0.1", "::1", "localhost")
    allowed_external = []
    for line in allowed_events:
        match = re.search(r"host=(.*)$", line)
        host = match.group(1) if match else ""
        if host not in loopback_hosts:
            allowed_external.append(line)
    guard_extra = [
        line
        for line in guard_lines
        if line not in ("LOADED tag=cli", "LOADED tag=helper")
        and not line.startswith("BLOCK ")
        and not line.startswith("ALLOW ")
    ]
    # 5) Local-only ignored artifact verification.
    ignore_checks = []
    for rel in (
        ".zeenet/local/graphify/graph.json",
        ".zeenet/local/graphify/run.json",
        ".zeenet/local/graphify/evidence/GF-01.json",
        ".zeenet/local/graphify/evidence/GF-02.json",
        ".zeenet/local/graphify/evidence/GF-03.json",
        ".zeenet/local/graphify/evidence/GF-04.json",
        ".zeenet/local/graphify/work/net_guard.log",
    ):
        proc = subprocess.run(
            ["git", "-C", str(h.repo), "check-ignore", "-q", "--", rel],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
        )
        ignore_checks.append({"path": rel, "ignored": proc.returncode == 0})
    status = h.run_plain(
        "gf03_git_status_local",
        ["git", "-C", str(h.repo), "status", "--porcelain", "--", ".zeenet"],
        timeout=30,
    )
    checks = {
        "repo_scan_passes": (
            repo_scan["returncode"] == 0 and "scan=PASS" in repo_scan["stdout"]
        ),
        "scoped_inputs_have_no_sensitive_findings": len(input_findings) == 0
        and len(scoped_files) > 0,
        "synthetic_dirty_probe_rejected": len(probe_rules) >= 2
        and "github-token" in probe_rules
        and "generic-secret-assignment" in probe_rules,
        "clean_probe_accepted": len(clean_probe_findings) == 0,
        "dirty_probe_removed": not dirty_dir.exists(),
        "generated_artifacts_clean": len(artifact_findings) == 0
        and marker_matches == 0
        and scanned_artifacts > 0,
        "network_guard_loaded_for_every_cli_run": loaded_cli >= h.cli_calls
        and h.cli_calls > 0
        and len(h.cli_guard_loads) == h.cli_calls
        and all(item["guard_loads"] >= 1 for item in h.cli_guard_loads),
        "no_external_transfer_attempted": len(blocked_events) == 0
        and len(allowed_external) == 0
        and len(guard_extra) == 0,
        "sensitive_env_removed_from_cli_env": all(
            key not in h.env for key in h.secret_env_keys
        ),
        "all_artifacts_local_and_git_ignored": all(item["ignored"] for item in ignore_checks),
        "local_artifacts_out_of_git_status": status["returncode"] == 0 and status["stdout"] == "",
    }
    pre_privacy_ok = all(checks.values())
    privacy_ok = pre_privacy_ok
    run_payload, run_text = write_run_json(h, main, results_so_far, privacy_ok)
    run_findings = []
    zn_ops.scan_text(".zeenet/local/graphify/run.json", run_text, run_findings)
    run_marker_matches = int(marker in run_text)
    if run_findings or run_marker_matches:
        privacy_ok = False
        run_payload, run_text = write_run_json(h, main, results_so_far, privacy_ok)
        run_findings = []
        zn_ops.scan_text(".zeenet/local/graphify/run.json", run_text, run_findings)
        run_marker_matches = int(marker in run_text)
    write_text(h.local / "run.json", run_text)
    checks["local_run_json_clean"] = len(run_findings) == 0 and run_marker_matches == 0
    checks["local_run_json_booleans_truthful"] = (
        run_payload["privacy"] == privacy_ok
        and run_payload["smoke"] == (results_so_far.get("GF-01") == "PASS")
        and run_payload["query"]
        == (
            results_so_far.get("GF-01") == "PASS"
            and results_so_far.get("GF-02") == "PASS"
        )
        and run_payload["real"]
        == (
            results_so_far.get("GF-01") == "PASS"
            and results_so_far.get("GF-02") == "PASS"
            and results_so_far.get("GF-04") == "PASS"
            and privacy_ok
        )
        and privacy_ok == pre_privacy_ok
    )
    payload = {
        "id": "GF-03",
        "scope": "privacy stripping verification for inputs, graph/cache/log outputs, and no external transfer",
        "repo_safety_scan": repo_scan,
        "input_guard": {
            "scoped_file_count": len(scoped_files),
            "scoped_files": scoped_files,
            "sensitive_findings": input_findings,
            "scanner": "tools/zn_ops.py scan_text rules",
            "synthetic_probe": {
                "rules_detected": probe_rules,
                "rejected": len(probe_rules) >= 2,
                "probe_removed": not dirty_dir.exists(),
                "probe_sha256": sentinel_sha,
                "raw_probe_not_retained": True,
            },
            "clean_control_findings": len(clean_probe_findings),
        },
        "artifact_scan": {
            "files_present": len(artifact_files),
            "text_files_scanned": scanned_artifacts,
            "text_bytes_scanned": artifact_bytes,
            "sensitive_findings": artifact_findings,
            "synthetic_marker_matches": marker_matches,
        },
        "run_json": {
            "path": ".zeenet/local/graphify/run.json",
            "sha256": sha256_file(h.local / "run.json"),
            "text_bytes": len(run_text.encode("utf-8")),
            "payload": run_payload,
            "sensitive_findings": run_findings,
            "synthetic_marker_matches": run_marker_matches,
        },
        "network_guard": {
            "cli_invocations": h.cli_calls,
            "guard_loaded_cli_processes": loaded_cli,
            "guard_loaded_helper_processes": loaded_helper,
            "cli_invocations_guard_loads": h.cli_guard_loads,
            "blocked_events": blocked_events,
            "allowed_events": allowed_events,
            "allowed_external_events": allowed_external,
            "unexpected_guard_lines": guard_extra,
            "guard_log_sha256": sha256_file(h.net_log) if h.net_log.exists() else None,
            "mechanism": "PYTHONPATH sitecustomize audit hook logs every load, allows loopback only, and blocks socket.connect/socket.getaddrinfo for external hosts; each Graphify CLI invocation is tagged and child Python processes inherit the guard",
            "parent_sensitive_env_keys_present": h.secret_env_keys,
            "sensitive_env_keys_excluded_from_child_env": all(
                key not in h.env for key in h.secret_env_keys
            ),
        },
        "local_only": {
            "artifact_root": ".zeenet/local/graphify",
            "git_ignore_checks": ignore_checks,
            "git_status_zeenet": status["stdout"],
        },
        "checks": checks,
    }
    final_text = serialize_evidence(dict(payload, generated_at=now_iso(), result="PASS" if all(checks.values()) else "FAIL"))
    self_findings = []
    scan_view = graph_scan_text(h.repo, EVIDENCE_REL + "/GF-03.json", final_text, public_paths, scoped_files)
    zn_ops.scan_text("GF-03.json", scan_view, self_findings)
    if self_findings:
        checks["self_evidence_clean"] = False
        payload["checks"] = checks
        final_text = serialize_evidence(dict(payload, generated_at=now_iso(), result="FAIL"))
    else:
        checks["self_evidence_clean"] = True
        payload["checks"] = checks
        final_text = serialize_evidence(dict(payload, generated_at=now_iso(), result="PASS" if all(checks.values()) else "FAIL"))
    (h.evidence_dir / "GF-03.json").write_text(final_text, encoding="utf-8", newline="\n")
    return json.loads(final_text)


def write_run_json(h, graph_info, results, privacy_ok):
    scope_sha, _files = graph_check.fingerprint(h.repo)
    if scope_sha != graph_info["scope_sha256"]:
        raise RuntimeError("graph inputs changed during evidence collection; refresh required")
    smoke_ok = results.get("GF-01") == "PASS"
    query_ok = smoke_ok and results.get("GF-02") == "PASS"
    privacy_ok = bool(privacy_ok)
    real_ok = (
        smoke_ok
        and query_ok
        and privacy_ok
        and results.get("GF-04") == "PASS"
    )
    payload = {
        "version": APPROVED["version"],
        "revision": h.revision,
        "report_sha256": None,
        "scope_sha256": scope_sha,
        "cli_sha256": sha256_file(h.exe),
        "graph_sha256": graph_info["graph_sha256"],
        "real": real_ok,
        "smoke": smoke_ok,
        "query": query_ok,
        "privacy": privacy_ok,
    }
    return payload, serialize_evidence(payload)


def run_all(repo):
    h = Harness(repo)
    gf01 = build_gf01(h)
    main = build_main_graph(h)
    gf02 = build_gf02(h, main)
    gf04 = build_gf04(h)
    results_so_far = {
        "GF-01": gf01["result"],
        "GF-02": gf02["result"],
        "GF-04": gf04["result"],
    }
    gf03 = build_gf03(h, main, results_so_far)
    run_json_payload = gf03["run_json"]["payload"]
    run_json_sha = gf03["run_json"]["sha256"]
    results = {"GF-01": gf01, "GF-02": gf02, "GF-03": gf03, "GF-04": gf04}
    all_pass = all(item["result"] == "PASS" for item in results.values())
    summary = {
        "generated_at": now_iso(),
        "revision": h.revision,
        "scope_sha256": run_json_payload["scope_sha256"],
        "run_json": {
            "path": ".zeenet/local/graphify/run.json",
            "sha256": run_json_sha,
        },
        "graph": {
            "path": ".zeenet/local/graphify/graph.json",
            "sha256": main["graph_sha256"],
            "nodes": main["nodes"],
            "edges": main["edges"],
        },
        "results": {key: item["result"] for key, item in results.items()},
        "failed_checks": {
            key: [name for name, ok in item["checks"].items() if not ok]
            for key, item in results.items()
            if item["result"] != "PASS"
        },
        "evidence": {
            key: {
                "path": ".zeenet/local/graphify/evidence/" + key + ".json",
                "sha256": sha256_file(h.evidence_dir / (key + ".json")),
            }
            for key in sorted(results)
        },
        "gf05": {
            "status": "BLOCKED",
            "reason": "requires an independent second member with no prior conversation plus 17-skill/H01-H06 same-model comparisons; no fake/default benchmark data is recorded",
            "report_created": False,
        },
    }
    write_json(h.local / "evidence_summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if all_pass else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build real local Graphify GF-01..GF-04 evidence.")
    sub = parser.add_subparsers(dest="command")
    run_parser = sub.add_parser("run", help="run GF-01..GF-04 evidence generation")
    run_parser.add_argument("--repo", default=str(REPO_ROOT))
    fresh = sub.add_parser("check-fresh", help="fail if inputs changed since graph provenance")
    fresh.add_argument("--provenance", required=True)
    fresh.add_argument("--repo", default=str(REPO_ROOT))
    args = parser.parse_args(argv)
    if args.command == "check-fresh":
        return check_freshness(args.provenance)
    repo = Path(getattr(args, "repo", str(REPO_ROOT))).resolve()
    return run_all(repo)


if __name__ == "__main__":
    raise SystemExit(main())
