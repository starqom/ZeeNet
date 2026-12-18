#!/usr/bin/env python3
"""Deterministic verification for the ZeeNet V5 P0-17 template provenance inspector.

Verifies the read-only inspector against the approved local shadcn-admin mirror
(when --mirror is supplied) and against a temporary synthetic Git repository
for negative/mismatch behavior. It never seeds web/, never copies template
source, and never writes tracked files. The witness snapshot stays under the
ignored .zeenet/local/template/ path.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "zn_template.py"
PY = [sys.executable, "-X", "utf8", "-B"]
PINNED_COMMIT = "0217f8cb73af66f3cbf4141d5e0d00e1c5c30434"
PINNED_TREE = "c8e5f576543190e4f69d85ea27e2cfbc0935d1eb"
PINNED_LICENSE = "63b1aedf88a65b5e99de5b9d61fe87eb8422dcb0"
PINNED_PACKAGE = "f59aad354a9cbd08a01c6abab592e292c7e6e8e4"
PINNED_LOCK = "d36237c3a6984aaf728aa946e38b656608dbe704"
WITNESS_REL = ".zeenet/local/template/witness.json"


def base_env():
    blocked = {
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_COMMON_DIR",
        "GIT_AUTHOR_NAME",
        "GIT_AUTHOR_EMAIL",
        "GIT_COMMITTER_NAME",
        "GIT_COMMITTER_EMAIL",
    }
    env = {key: value for key, value in os.environ.items() if key not in blocked}
    env.update(
        {
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "PYTHONUNBUFFERED": "1",
            "NO_COLOR": "1",
        }
    )
    return env


def run(args, cwd=None, check=True, timeout=120):
    proc = subprocess.run(
        [str(arg) for arg in args],
        cwd=str(cwd) if cwd else None,
        env=base_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        check=False,
    )
    stdout = proc.stdout.decode("utf-8", "replace")
    stderr = proc.stderr.decode("utf-8", "replace")
    if check and proc.returncode != 0:
        raise AssertionError(
            "command failed (exit %d): %s\nstdout: %s\nstderr: %s"
            % (proc.returncode, " ".join(str(arg) for arg in args), stdout, stderr)
        )
    return proc, stdout, stderr


def git(repo, *args, check=True):
    return run(["git", "-C", str(repo)] + list(args), check=check)


def write_commit(repo: Path, files: dict, message: str) -> str:
    repo.mkdir(parents=True, exist_ok=True)
    run(["git", "init", "-q", "-b", "main"], cwd=repo)
    git(repo, "config", "user.name", "ZeeNet Verify")
    git(repo, "config", "user.email", "verify@zeenet.invalid")
    git(repo, "config", "core.autocrlf", "false")
    for rel, content in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    git(repo, "add", "--all")
    git(repo, "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD")[1].strip()


def tree_fingerprint(repo: Path) -> str:
    entries = []
    for path in sorted(repo.rglob("*")):
        if ".git" in path.parts:
            continue
        if path.is_file():
            entries.append((path.relative_to(repo).as_posix(), hashlib.sha256(path.read_bytes()).hexdigest()))
    return hashlib.sha256(json.dumps(entries).encode("utf-8")).hexdigest()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Verify P0-17 template provenance inspector and witness snapshot.")
    parser.add_argument("--mirror", required=True, help="Approved local shadcn-admin Git mirror/clone path")
    parser.add_argument("--witness-out", default=WITNESS_REL, help="Ignored witness JSON output path")
    args = parser.parse_args(argv)
    mirror = Path(args.mirror)
    if not mirror.exists():
        print("P0-17 deterministic verification: FAIL reason=approved local mirror not found", file=sys.stderr)
        return 1
    if (ROOT / "web").exists():
        raise AssertionError("web/ must not exist during P0-17 provenance verification")
    if (ROOT / ".zeenet" / "template" / "base.json").exists():
        raise AssertionError("no template baseline seed receipt may exist in P0-17")

    tmp = Path(tempfile.mkdtemp(prefix="zn-p017-"))
    try:
        # Negative synthetic repository: wrong pinned identity must fail closed and stay untouched.
        fixture = tmp / "synthetic"
        synthetic_files = {
            "LICENSE": b"MIT License\n\nPermission is hereby granted, free of charge\n",
            "package.json": b'{"name":"synthetic","version":"0.0.0","private":false,"type":"module"}\n',
            "index.html": b"<!doctype html>\n",
            "vite.config.ts": b"export default {};\n",
            "pnpm-lock.yaml": b"lockfileVersion: '9.0'\n",
            "src/main.ts": b"export {};\n",
            "public/.gitkeep": b"",
        }
        fake_commit = write_commit(fixture, synthetic_files, "synthetic fixture")
        before_tree = tree_fingerprint(fixture)
        before_head = git(fixture, "rev-parse", "HEAD")[1].strip()
        proc, out, err = run(PY + [str(TOOL), "inspect", "--repo", str(fixture), "--commit", fake_commit], check=False)
        combined = out + err
        assert proc.returncode == 2 and "template_inspect=FAIL" in combined and "commit id does not match approved pin" in combined, combined
        assert tree_fingerprint(fixture) == before_tree, "inspector wrote to the inspected repository"
        assert git(fixture, "rev-parse", "HEAD")[1].strip() == before_head, "inspector moved HEAD"
        assert git(fixture, "status", "--porcelain")[1].strip() == "", "inspector dirtied worktree"
        print("negative_mismatch_blocked=PASS exit=2 write_scope=read_only")

        # Malformed object id is also rejected read-only.
        proc, out, err = run(PY + [str(TOOL), "inspect", "--repo", str(fixture), "--commit", "not-a-commit"], check=False)
        assert proc.returncode == 2 and "commit must be a full 40-hex object id" in (out + err), out + err
        print("negative_malformed_commit_blocked=PASS exit=2")

        # Positive actual upstream mirror inspection and witness snapshot.
        proc, out, err = run(PY + [str(TOOL), "inspect", "--repo", str(mirror), "--commit", PINNED_COMMIT, "--json"])
        assert proc.returncode == 0, out + err
        report = json.loads(out)
        assert report["schema"] == "zeenet-template-inspect-v1" and report["result"] == "PASS"
        assert report["commit"] == PINNED_COMMIT and report["tree"] == PINNED_TREE
        assert report["parent"] == "3e7d44e8ca0eaaa2f38719698d6c01e08601f50a"
        assert report["author"] == "satnaing" and report["committer"] == "satnaing"
        assert report["files"] == 247 and report["license"] == "MIT"
        assert report["license_blob"] == PINNED_LICENSE
        assert report["package_blob"] == PINNED_PACKAGE and report["lock_blob"] == PINNED_LOCK
        assert report["package_name"] == "shadcn-admin" and report["package_version"] == "2.2.1"
        assert report["package_private"] is False and report["package_type"] == "module"
        assert report["lockfile"] == "pnpm-lock.yaml" and report["lock_version"] == "9.0"
        assert report["dependencies"] == 43 and report["dev_dependencies"] == 21
        assert report["install_lifecycle_scripts"] == []
        assert report["banned_versions_found"] == ["vite@7.1.11", "axios@1.12.2"]
        assert report["install_status"] == "blocked_before_P1_install_until_banned_versions_are_reviewed_and_replaced"
        assert report["env_file"] == "absent" and report["env_example"] == "present"
        assert report["source_writes"] == "none" and report["seed_performed"] is False
        assert report["web_dir_touched"] is False
        print("upstream_inspect=PASS commit=%s tree=%s files=247 license=MIT blobs=verified" % (
            report["commit"], report["tree"]))

        witness = dict(report)
        witness["witness_schema"] = "zeenet-template-witness-v1"
        witness["witness_generated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        witness["witness_method"] = "read_only_local_git_objects"
        witness["witness_banned_versions_note"] = "upstream lock contains banned versions; P1 install remains blocked"
        witness_path = Path(args.witness_out)
        if not witness_path.is_absolute():
            witness_path = ROOT / witness_path
        witness_path.parent.mkdir(parents=True, exist_ok=True)
        witness_path.write_bytes((json.dumps(witness, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("utf-8"))
        parsed = json.loads(witness_path.read_text(encoding="utf-8"))
        assert parsed["witness_schema"] == "zeenet-template-witness-v1" and parsed["seed_performed"] is False
        assert parsed["source_writes"] == "none" and parsed["web_dir_touched"] is False
        display = witness_path.relative_to(ROOT).as_posix() if witness_path.is_relative_to(ROOT) else witness_path.name
        # P0-17: witness snapshot digest and ignored output path.
        witness_sha = hashlib.sha256(witness_path.read_bytes()).hexdigest()
        ignored = run(["git", "-C", str(ROOT), "check-ignore", "-q", "--", display], check=False, timeout=30)
        assert ignored[0].returncode == 0, "P0-17 witness output path is not Git-ignored"
        print("witness_snapshot=PASS path=%s sha256=%s seed_performed=no source_writes=none" % (display, witness_sha))
        print("P0-17 deterministic verification: PASS scope=read_only_local_git_objects seed_performed=no source_writes=none")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001
        print("P0-17 deterministic verification: FAIL reason=%s" % exc, file=sys.stderr)
        sys.exit(1)
