#!/usr/bin/env python3
"""Inspect and seed upstream sources, compare files and check UI review evidence."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

PINNED_COMMIT = "0217f8cb73af66f3cbf4141d5e0d00e1c5c30434"
# Canonical JSON of the approved commit metadata and every path/blob pair.
PINNED_BASE_SHA256 = "1dd78a7e9a15e4f594cdff7d072a26b2090d214fc79f357fcdffcbe2c080ce72"
PINNED_TREE = "c8e5f576543190e4f69d85ea27e2cfbc0935d1eb"
PINNED_PARENT = "3e7d44e8ca0eaaa2f38719698d6c01e08601f50a"
PINNED_LICENSE_BLOB = "63b1aedf88a65b5e99de5b9d61fe87eb8422dcb0"
PINNED_PACKAGE_BLOB = "f59aad354a9cbd08a01c6abab592e292c7e6e8e4"
PINNED_LOCK_BLOB = "d36237c3a6984aaf728aa946e38b656608dbe704"
EXPECTED_AUTHOR = "satnaing"
EXPECTED_COMMITTER = "satnaing"
EXPECTED_SUBJECT = "bump: version 2.2.0 \u2192 2.2.1"
EXPECTED_PACKAGE_NAME = "shadcn-admin"
EXPECTED_VERSION = "2.2.1"
EXPECTED_LOCKFILE = "pnpm-lock.yaml"
EXPECTED_FILE_COUNT = 247
BANNED_VERSIONS = ("vite@7.1.11", "vite@7.3.7", "axios@1.12.2")
REQUIRED_ROOT = (
    ".env.example",
    ".gitignore",
    "LICENSE",
    "README.md",
    "index.html",
    "package.json",
    "pnpm-lock.yaml",
    "public",
    "src",
    "vite.config.ts",
)
EXIT_OK = 0
EXIT_ERROR = 2


class InspectError(Exception):
    pass


def git(repo: Path, args, input_data=None) -> bytes:
    try:
        proc = subprocess.run(
            ["git", "--no-replace-objects", "-C", str(repo)] + list(args),
            input=input_data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise InspectError("git command could not run") from exc
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", "replace").strip().splitlines()
        message = detail[0] if detail else "unknown git error"
        raise InspectError("git object read failed: %s" % message)
    return proc.stdout


def git_text(repo: Path, args) -> str:
    return git(repo, args).decode("utf-8", "replace").strip()


def read_blob(repo: Path, commit: str, path: str) -> bytes:
    return git(repo, ["show", "%s:%s" % (commit, path)])


def commit_object(repo: Path, commit: str):
    raw = git_text(repo, ["cat-file", "-p", commit])
    header, _, body = raw.partition("\n\n")
    fields = {}
    for line in header.splitlines():
        key, _, value = line.partition(" ")
        fields.setdefault(key, value)
    tree = fields.get("tree", "")
    parent = fields.get("parent", "")
    author = fields.get("author", "")
    committer = fields.get("committer", "")
    author_name = author.rsplit(" <", 1)[0] if " <" in author else author.split(" ", 1)[0]
    committer_name = (
        committer.rsplit(" <", 1)[0] if " <" in committer else committer.split(" ", 1)[0]
    )
    return {
        "tree": tree,
        "parent": parent,
        "author_name": author_name,
        "committer_name": committer_name,
        "subject": body.strip().splitlines()[0] if body.strip() else "",
    }


def tree_entries(repo: Path, commit: str):
    raw = git(repo, ["ls-tree", "-rz", commit]).decode("utf-8")
    entries = []
    for line in raw.rstrip("\0").split("\0"):
        meta, _, path = line.partition("\t")
        parts = meta.split()
        if len(parts) == 3:
            entries.append((parts[0], parts[1], parts[2], path))
    return entries


def root_entries(repo: Path, commit: str):
    raw = git_text(repo, ["ls-tree", commit])
    result = {}
    for line in raw.splitlines():
        meta, _, path = line.partition("\t")
        parts = meta.split()
        if len(parts) == 3:
            result[path] = (parts[0], parts[1], parts[2])
    return result


def blob_id(repo: Path, commit: str, path: str):
    try:
        raw = git_text(repo, ["rev-parse", "%s:%s" % (commit, path)])
    except InspectError:
        return None
    return raw if re.fullmatch(r"[0-9a-f]{40}", raw) else None


def inspect(repo: Path, commit: str):
    repo = repo.resolve()
    if not (repo / ".git").exists() and not (repo / "HEAD").is_file():
        raise InspectError("not a local Git repository")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise InspectError("commit must be a full 40-hex object id")
    git(repo, ["cat-file", "-e", commit + "^{commit}"])
    obj = commit_object(repo, commit)
    problems = []
    if commit != PINNED_COMMIT:
        problems.append("commit id does not match approved pin")
    if obj["tree"] != PINNED_TREE:
        problems.append("tree id does not match approved upstream tree")
    if obj["parent"] != PINNED_PARENT:
        problems.append("parent commit does not match approved upstream history")
    if obj["author_name"] != EXPECTED_AUTHOR or obj["committer_name"] != EXPECTED_COMMITTER:
        problems.append("author/committer identity does not match approved upstream")
    if obj["subject"] != EXPECTED_SUBJECT:
        problems.append("commit subject does not match approved upstream commit")

    entries = tree_entries(repo, commit)
    roots = root_entries(repo, commit)
    for name in REQUIRED_ROOT:
        if name not in roots:
            problems.append("required upstream path missing: %s" % name)
    for name in ("LICENSE", "index.html", "package.json", "pnpm-lock.yaml", "vite.config.ts"):
        if roots.get(name, ("", "", ""))[0] != "100644":
            problems.append("required upstream file is not a regular blob: %s" % name)
    for name in ("public", "src"):
        if roots.get(name, ("", "", ""))[0] != "040000":
            problems.append("required upstream directory missing: %s" % name)
    if len(entries) != EXPECTED_FILE_COUNT:
        problems.append("file count %d does not match approved count %d" % (len(entries), EXPECTED_FILE_COUNT))

    license_id = blob_id(repo, commit, "LICENSE")
    package_id = blob_id(repo, commit, "package.json")
    lock_id = blob_id(repo, commit, EXPECTED_LOCKFILE)
    if license_id != PINNED_LICENSE_BLOB:
        problems.append("LICENSE blob id does not match approved upstream blob")
    if package_id != PINNED_PACKAGE_BLOB:
        problems.append("package.json blob id does not match approved upstream blob")
    if lock_id != PINNED_LOCK_BLOB:
        problems.append("pnpm-lock.yaml blob id does not match approved upstream blob")

    license_text = read_blob(repo, commit, "LICENSE").decode("utf-8", "strict")
    if not license_text.startswith("MIT License\n") or "Permission is hereby granted" not in license_text:
        problems.append("LICENSE content is not the expected MIT license")
    package = json.loads(read_blob(repo, commit, "package.json").decode("utf-8", "strict"))
    if package.get("name") != EXPECTED_PACKAGE_NAME or package.get("version") != EXPECTED_VERSION:
        problems.append("package.json name/version do not match approved upstream release")
    if package.get("private") is not False or package.get("type") != "module":
        problems.append("package.json metadata does not match approved upstream")
    scripts = sorted(package.get("scripts", {}).keys())
    for script in scripts:
        if "install" in script.lower() or "postinstall" in script.lower():
            problems.append("package.json contains an install lifecycle script to review")
    dependencies = package.get("dependencies", {})
    dev_dependencies = package.get("devDependencies", {})
    if not isinstance(dependencies, dict) or not isinstance(dev_dependencies, dict):
        problems.append("package.json dependency sections are invalid")
        dependencies, dev_dependencies = {}, {}

    lock_text = read_blob(repo, commit, EXPECTED_LOCKFILE).decode("utf-8", "strict")
    if not lock_text.startswith("lockfileVersion: '9.0'"):
        problems.append("pnpm lockfile version is not approved 9.0")
    banned = {name: (name in lock_text) for name in BANNED_VERSIONS}
    if ".env" in roots:
        problems.append("unexpected .env file in upstream tree")

    if problems:
        raise InspectError("; ".join(problems))
    return {
        "schema": "zeenet-template-inspect-v1",
        "result": "PASS",
        "commit": commit,
        "tree": obj["tree"],
        "parent": obj["parent"],
        "author": obj["author_name"],
        "committer": obj["committer_name"],
        "subject": obj["subject"],
        "files": len(entries),
        "license": "MIT",
        "license_blob": license_id,
        "package_blob": package_id,
        "package_name": package.get("name"),
        "package_version": package.get("version"),
        "package_private": package.get("private"),
        "package_type": package.get("type"),
        "package_manager": package.get("packageManager"),
        "lockfile": EXPECTED_LOCKFILE,
        "lock_blob": lock_id,
        "lock_version": "9.0",
        "dependencies": len(dependencies),
        "dev_dependencies": len(dev_dependencies),
        "scripts": scripts,
        "install_lifecycle_scripts": [],
        "banned_lock_versions": banned,
        "banned_versions_found": [name for name, found in banned.items() if found],
        "install_status": "blocked_before_P1_install_until_banned_versions_are_reviewed_and_replaced",
        "env_file": "absent",
        "env_example": "present",
        "source_writes": "none",
        "seed_performed": False,
        "web_dir_touched": False,
    }


def print_text(report):
    order = (
        "schema",
        "result",
        "commit",
        "tree",
        "parent",
        "author",
        "committer",
        "subject",
        "files",
        "license",
        "license_blob",
        "package_blob",
        "package_name",
        "package_version",
        "lockfile",
        "lock_blob",
        "lock_version",
        "dependencies",
        "dev_dependencies",
        "banned_versions_found",
        "install_status",
        "env_file",
        "env_example",
        "source_writes",
        "seed_performed",
        "web_dir_touched",
    )
    print("template_inspect=%s" % report["result"])
    for key in order:
        value = report[key]
        if isinstance(value, list):
            value = ",".join(str(item) for item in value) or "none"
        elif isinstance(value, bool):
            value = "yes" if value else "no"
        print("%s=%s" % (key, value))
    if report["banned_versions_found"]:
        print("warning=upstream_lock_contains_banned_versions_for_P1_dependency_review")


def digest(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def blob_hash(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def verified_files(receipt):
    # Verify before using paths, even when diff runs without the mirror.
    if digest(receipt) != PINNED_BASE_SHA256:
        raise InspectError("template baseline does not match approved source")
    return receipt["files"]


def reject_link(path):
    if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
        raise InspectError("links are forbidden in template paths")


def proof_path(root):
    proof = root / ".zeenet/template/base.json"
    for path in (proof.parent.parent, proof.parent, proof):
        reject_link(path)
    return proof


def changes(web, files):
    reject_link(web)
    if not web.is_dir():
        raise InspectError("web/ is missing")
    actual = {}
    def visit(directory):
        for path in directory.iterdir():
            reject_link(path)
            if path.is_dir():
                if directory == web and path.name in {"node_modules", "dist", ".vite", "coverage",
                                                       "playwright-report", "test-results"}:
                    continue
                visit(path)
            elif path.is_file():
                actual[path.relative_to(web).as_posix()] = blob_hash(path.read_bytes())
            else:
                raise InspectError("non-regular template file")
    visit(web)
    if actual.get("LICENSE") != PINNED_LICENSE_BLOB:
        raise InspectError("upstream license missing or changed")
    return {
        "commit": PINNED_COMMIT,
        "web_digest": digest(actual),
        "delta": {
            "added": sorted(actual.keys() - files.keys()),
            "deleted": sorted(files.keys() - actual.keys()),
            "modified": sorted(p for p in actual.keys() & files.keys() if actual[p] != files[p]),
        },
    }


def diff(root):
    receipt = json.loads(proof_path(root).read_text(encoding="utf-8"))
    return changes(root / "web", verified_files(receipt))


def seed(root, repo):
    web = root / "web"
    proof = proof_path(root)
    if os.path.lexists(web) or os.path.lexists(proof):
        raise InspectError("existing web/ or baseline; preserve it and inspect with diff")
    inspect(repo, PINNED_COMMIT)
    entries = tree_entries(repo, PINNED_COMMIT)
    if any((mode, kind) != ("100644", "blob") for mode, kind, _, _ in entries):
        raise InspectError("unexpected upstream file mode or type")
    receipt = {
        "schema": "zeenet-template-base-v1",
        "commit": PINNED_COMMIT,
        "commit_object": commit_object(repo, PINNED_COMMIT),
        "files": {path: oid for _, _, oid, path in entries},
    }
    files = verified_files(receipt)
    request = "".join(oid + "\n" for oid in files.values()).encode()
    stream = io.BytesIO(git(repo, ["cat-file", "--batch"], request))
    proof.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=proof.parent, prefix="seed-") as tmp:
        staged = Path(tmp) / "web"
        for path, oid in files.items():
            header = stream.readline().split()
            if len(header) != 3 or header[:2] != [oid.encode(), b"blob"]:
                raise InspectError("unexpected upstream object")
            data = stream.read(int(header[2]))
            if stream.read(1) != b"\n" or blob_hash(data) != oid:
                raise InspectError("upstream blob mismatch")
            target = staged / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        result = changes(staged, files)
        if any(result["delta"].values()):
            raise InspectError("initial source diff is not empty")
        # Exclusive creation serializes seed attempts. Never delete existing work.
        with proof.open("x", encoding="utf-8", newline="\n") as out:
            json.dump(receipt, out, sort_keys=True, indent=2)
            out.write("\n")
        if os.path.lexists(web):
            raise InspectError("web/ appeared while preparing the seed")
        staged.rename(web)
    return result


COMPONENTS = ("layout", "header", "sidebar", "dashboard", "table", "theme", "ui")
SHOTS = {
    f"{stage}-{form}.png": (width, height)
    for stage in ("original", "rtl", "result")
    for form, width, height in (("desktop", 1440, 900), ("mobile", 390, 844))
}


def require(condition, reason):
    if not condition:
        raise InspectError(reason)


def regular(root, relative):
    """Constrain report and reference paths even when verifying an untrusted review."""
    require(isinstance(relative, str) and relative and not any(
        part in ("", ".", "..") or part.endswith((" ", "."))
        for part in relative.split("/")
    ) and not any(c in relative for c in (":", "\\", "\0")), "unsafe review path")
    target = root
    for part in relative.split("/"):
        target = target / part
        reject_link(target)
    require(target.is_file(), f"missing review input: {relative}")
    return target


def screenshot(root, name):
    source = regular(root, ".zeenet/local/ui/" + name)
    require(source.stat().st_size <= 16 * 1024 * 1024, f"oversized PNG: {name}")
    data = source.read_bytes()
    error = f"invalid PNG: {name}"
    require(data.startswith(b"\x89PNG\r\n\x1a\n"), error)
    offset = 8
    pixels = bytearray()
    while True:
        require(offset + 12 <= len(data), error)
        size = int.from_bytes(data[offset:offset+4], "big")
        kind = data[offset+4:offset+8]
        end = offset + 8 + size
        require(end + 4 <= len(data), error)
        require(zlib.crc32(data[offset+4:end]) == int.from_bytes(data[end:end+4], "big"), error)
        if offset == 8:
            require(kind == b"IHDR" and size == 13, error)
            dimensions = (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big"))
            require(dimensions == SHOTS[name], f"wrong viewport: {name}")
            require(data[24] == 8 and data[25] in (2, 6) and data[26:29] == bytes(3), error)
        elif kind == b"IDAT":
            pixels.extend(data[offset+8:end])
        elif kind == b"IEND":
            require(size == 0 and end + 4 == len(data), error)
            break
        else:
            require(kind != b"IHDR", error)
        offset = end + 4
    width, height = SHOTS[name]
    stride = 1 + width * (3 if data[25] == 2 else 4)
    inflater = zlib.decompressobj()
    rows = inflater.decompress(pixels, stride * height + 1)
    require(inflater.eof and not inflater.unused_data and len(rows) == stride * height
            and max(rows[::stride]) <= 4, error)
    return hashlib.sha256(data).hexdigest(), hashlib.sha256(rows).digest()


def captures(root):
    checksums = {}
    seen = set()
    for name in SHOTS:
        checksum, content = screenshot(root, name)
        require(content not in seen, f"duplicate screenshot: {name}")
        seen.add(content)
        checksums[name] = checksum
    return checksums


def draft(root):
    current = diff(root)
    review = {
        **current,
        "screenshots": captures(root),
        "changes": {name: "" for names in current["delta"].values() for name in names},
        "components": {key: {"file": "", "used_by": "", "reason": ""} for key in COMPONENTS},
        "evidence": "docs/07-plan/p1-ui-review.md",
        "qa": "PENDING",
        "police": "PENDING",
    }
    dest = proof_path(root).with_name("review.draft.json")
    with dest.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(review, out, sort_keys=True, indent=2, ensure_ascii=False)
        out.write("\n")
    return {"draft": dest.name, "web_digest": current["web_digest"]}


def validate_review(root, review, current, files, local):
    require(isinstance(review, dict), "invalid review")
    for key in ("commit", "web_digest", "delta"):
        require(review.get(key) == current[key], f"stale or missing {key}")
    shots = review.get("screenshots")
    require(isinstance(shots, dict) and set(shots) == set(SHOTS) and
            all(isinstance(v, str) and re.fullmatch("[0-9a-f]{64}", v) for v in shots.values())
            and len(set(shots.values())) == len(SHOTS), "missing or duplicate screenshot hashes")
    if local:
        require(shots == captures(root), "local screenshot mismatch")
    reasons = review.get("changes")
    expected = {p for paths in current["delta"].values() for p in paths}
    require(isinstance(reasons, dict) and set(reasons) == expected
            and all(isinstance(r, str) and r.strip() for r in reasons.values()), "missing change reasons")
    components = review.get("components")
    require(isinstance(components, dict) and set(components) == set(COMPONENTS), "missing components")
    seen = set()
    for key, entry in components.items():
        require(isinstance(entry, dict) and all(isinstance(entry.get(field), str) and entry[field].strip()
                for field in ("file", "used_by", "reason")), f"incomplete {key}")
        reference = entry["file"]
        require(reference in files and reference.startswith("src/") and reference not in seen,
                f"expected distinct upstream component for {key}")
        seen.add(reference)
        ref = regular(root / "web", reference)
        consumer = regular(root / "web", entry["used_by"])
        require(not ref.samefile(consumer), f"component cannot consume itself: {key}")
    report = review.get("evidence")
    require(isinstance(report, str) and report.startswith("docs/") and report.endswith(".md"),
            "expected Markdown evidence in docs/")
    body = regular(root, report).read_text(encoding="utf-8")
    require(current["web_digest"] in body, "missing current digest in evidence")
    for role in ("qa", "police"):
        require(review.get(role) == "PASS", f"{role} review pending")


def verify(root, local):
    current = diff(root)
    files = verified_files(json.loads(proof_path(root).read_text(encoding="utf-8")))
    review = json.loads(regular(root, ".zeenet/template/review.json").read_text(encoding="utf-8"))
    validate_review(root, review, current, files, local)
    return {"web_digest": current["web_digest"], "metadata_verified": True, "local_pngs_verified": local}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__
    )
    sub = parser.add_subparsers(dest="command")
    inspect_parser = sub.add_parser("inspect", help="Verify pinned commit/tree/license using local Git objects")
    inspect_parser.add_argument("--repo", required=True, help="Path to approved local Git mirror/clone")
    inspect_parser.add_argument("--commit", default=PINNED_COMMIT, help="Approved 40-hex commit id")
    inspect_parser.add_argument("--json", action="store_true", help="Print JSON summary")
    seed_parser = sub.add_parser("seed", help="Extract verified Git blobs without installing dependencies")
    seed_parser.add_argument("--repo", required=True)
    sub.add_parser("diff", help="Compare web/ against the pinned receipt")
    sub.add_parser("draft", help="Write an exclusive, unapproved draft using six local captures")
    check = sub.add_parser("verify", help="Check review metadata, not visual or reviewer authenticity")
    check.add_argument("--local", action="store_true", help="Also validate the six local PNGs")
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_usage(sys.stderr)
        return EXIT_ERROR
    try:
        root = Path(__file__).resolve().parents[1]
        actions = {"seed": lambda: seed(root, Path(args.repo)), "diff": lambda: diff(root),
                   "draft": lambda: draft(root), "verify": lambda: verify(root, args.local)}
        if args.command in actions:
            result = actions[args.command]()
            print(json.dumps(result, sort_keys=True))
            return EXIT_OK
        report = inspect(Path(args.repo), args.commit)
    except (InspectError, OSError, ValueError, zlib.error) as exc:
        print("template_%s=FAIL reason=%s" % (args.command, exc), file=sys.stderr)
        return EXIT_ERROR
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print_text(report)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
