"""Offline Graphify admission for template seeding. Does not launch third-party code."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile
from email.parser import BytesParser

REPORT = ".zeenet/reports/Graphify.json"
LOCAL = ".zeenet/local/graphify"
ROWS = ("P1-02", "P1-03", "P1-04")
GATES = {f"GF-{n:02}" for n in range(1, 6)}
DRILLS = {f"H{n:02}" for n in range(1, 7)}
SCOPES = ("tools", "tests", "web", "backend", "docs_addendum", ".opencode", "AGENTS.md", "CLAUDE.md")
TYPES = {".py", ".sh", ".tsx", ".jsx", ".js", ".ts", ".md", ".css", ".html", ".sql"}
ROOT = Path(__file__).resolve().parents[1]


def need(value, message):
    if not value:
        raise ValueError("Graphify: " + message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file(root, rel):
    path = root / rel
    need(path.resolve() == path and path.is_relative_to(root) and path.is_file(),
         "required evidence missing or linked")
    return path


def unique(pairs):
    result = dict(pairs)
    need(len(result) == len(pairs), "duplicate JSON key")
    return result


def read(root, rel):
    p = file(root, rel)
    need(p.stat().st_size <= 256 * 1024, "oversize evidence")
    obj = json.loads(p.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    need(type(obj) is dict, "expected object")
    return obj


def git(root, *args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=root,
                                   stderr=subprocess.DEVNULL, timeout=30)


def fingerprint(root: Path):
    """Exclude changing handoff, checklist, generated reports and all private inputs."""
    names = git(root, "ls-files", "-co", "--exclude-standard", "-z", "--", *SCOPES)
    entries = []
    for name in sorted(set(names.decode("utf-8").split("\0")) - {""}):
        if Path(name).suffix.lower() not in TYPES:
            continue
        path = root / name
        need(not path.is_symlink(), "linked source")
        if not path.exists():
            continue
        data = file(root, name).read_bytes().replace(b"\r\n", b"\n")
        entries.append(name.encode() + b"\0" + sha(data).encode() + b"\n")
    need(entries, "empty input scope")
    return sha(b"".join(entries))


def digest(value):
    need(type(value) is str and re.fullmatch("[a-f0-9]{64}", value)
         and len(set(value)) > 1, "invalid SHA-256")


def valid_report(root, doc):
    expected = {"package", "version", "upstream_commit", "wheel_sha256", "license",
                "backend", "at", "revision", "scope_sha256", "real", "checks", "benchmark"}
    need(set(doc) == expected and doc["real"] is True, "incomplete baseline")
    need(doc["package"] == "graphifyy" and doc["backend"] == "local", "unapproved source or backend")
    need(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", doc["version"]), "release pin required")
    need(re.fullmatch(r"[a-zA-Z0-9.+-]{1,60}", doc["license"]), "license identifier required")
    for field in ("upstream_commit", "revision"):
        need(re.fullmatch("[0-9a-f]{40}", doc[field]) and len(set(doc[field])) > 1, "missing commit")
    git(root, "merge-base", "--is-ancestor", doc["revision"], "HEAD")
    when = dt.datetime.fromisoformat(doc["at"].replace("Z", "+00:00"))
    need(when.tzinfo and when <= dt.datetime.now(dt.timezone.utc), "invalid time")
    digest(doc["wheel_sha256"])
    digest(doc["scope_sha256"])
    need(set(doc["checks"]) == GATES, "GF-01 through GF-05 required")
    for result in doc["checks"].values():
        need(set(result) == {"passed", "evidence_sha256"} and result["passed"] is True,
             "failed Graphify check")
        digest(result["evidence_sha256"])
    need(len({r["evidence_sha256"] for r in doc["checks"].values()}) == 5,
         "separate evidence required")
    bench = doc["benchmark"]
    need(set(bench) == {"model", "tokenizer", "cold_handoff", "index_tokens", "tasks"}
         and bench["cold_handoff"] is True and set(bench["tasks"]) == DRILLS, "missing handoff")
    for key in ("model", "tokenizer"):
        need(re.fullmatch(r"[A-Za-z0-9_./+-]{2,100}", bench[key]), "fixed model and tokenizer required")
    need(type(bench["index_tokens"]) is int and bench["index_tokens"] >= 0, "missing index cost")
    for pair in bench["tasks"].values():
        need(set(pair) == {"on", "off"}, "missing benchmark comparison")
        for run in pair.values():
            need(set(run) == {"input", "output", "cached", "correct"} and run["correct"] is True,
                 "incorrect benchmark result")
            need(all(type(run[k]) is int and run[k] >= 0 for k in ("input", "output", "cached"))
                 and min(run["input"], run["output"]) > 0 and run["cached"] <= run["input"],
                 "invalid token counts")


def verify_local(root, doc, report_hash):
    folder = root / LOCAL
    wheel = file(folder, "graphifyy.whl")
    need(sha(wheel.read_bytes()) == doc["wheel_sha256"], "local wheel mismatch")
    with zipfile.ZipFile(wheel) as package:
        entries = [n for n in package.namelist() if n.endswith(".dist-info/METADATA")]
        need(len(entries) == 1 and package.getinfo(entries[0]).file_size < 1_000_000, "wheel metadata")
        metadata = BytesParser().parsebytes(package.read(entries[0]))
        need(metadata["Name"].lower() == "graphifyy" and metadata["Version"] == doc["version"],
             "wheel version mismatch")
    cli = file(folder, "venv/Scripts/graphify.exe" if os.name == "nt" else "venv/bin/graphify")
    need(os.access(cli, os.X_OK), "isolated CLI unavailable")
    run = read(root, LOCAL + "/run.json")
    need(run["real"] is True and run["report_sha256"] == report_hash
         and run["version"] == doc["version"] and run["cli_sha256"] == sha(cli.read_bytes())
         and run["smoke"] is True and run["query"] is True and run["privacy"] is True,
         "local smoke/query evidence missing")
    need(run["scope_sha256"] == fingerprint(root), "stale graph, refresh the approved scope")
    need(re.fullmatch("[0-9a-f]{40}", run["revision"]), "run revision required")
    git(root, "merge-base", "--is-ancestor", doc["revision"], run["revision"])
    git(root, "merge-base", "--is-ancestor", run["revision"], "HEAD")
    path = file(folder, "graph.json")
    need(path.stat().st_size <= 128 * 1024 * 1024, "review graph size")
    raw = path.read_bytes()
    need(sha(raw) == run["graph_sha256"], "local graph digest mismatch")
    graph = json.loads(raw, object_pairs_hook=unique)
    nodes = graph.get("nodes")
    edges = graph.get("links", graph.get("edges"))
    need(isinstance(nodes, list) and len(nodes) > 1 and isinstance(edges, list) and edges,
         "empty or unsupported graph")
    ids = {n["id"] for n in nodes}
    need(len(ids) == len(nodes) and None not in ids
         and all(e["source"] in ids and e["target"] in ids for e in edges), "broken graph edges")


def require_ready(root: Path):
    """Require the independently reviewed baseline and this machine's current graph."""
    try:
        if __package__:
            from . import zn_checklist as ck
        else:
            import zn_checklist as ck
        root = root.resolve()
        need(root == ck.ROOT.resolve(), "repository mismatch")
        state = ck.load()
        ck.check(state)
        for key in ROWS:
            need(state["rows"].get(key, {}).get("s") == "ok", key + " pending")
        report_hash = ck.digest(REPORT)
        for key in ROWS:
            evidence = read(root, state["rows"][key]["receipt"])["items"][key]
            need(evidence["facts"]["graph_sha256"] == report_hash, "baseline not reviewed")
        report = read(root, REPORT)
        valid_report(root, report)
        verify_local(root, report, report_hash)
    except ValueError as exc:
        if str(exc).startswith("Graphify: "):
            raise
        raise ValueError("Graphify: invalid data or checklist") from None
    except (OSError, KeyError, TypeError, AttributeError, RuntimeError, OverflowError,
            zipfile.BadZipFile, subprocess.SubprocessError, ImportError) as exc:
        raise ValueError("Graphify: evidence or tool unavailable (" + type(exc).__name__ + ")") from None


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fingerprint", action="store_true")
    try:
        if parser.parse_args().fingerprint:
            print(fingerprint(ROOT))
        else:
            require_ready(ROOT)
            print("Graphify evidence accepted. Identity and raw execution require independent review.")
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        sys.exit(str(error) if str(error).startswith("Graphify: ") else "Graphify: check failed")
