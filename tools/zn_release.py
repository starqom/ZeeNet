#!/usr/bin/env python3
"""ZeeNet V5 immutable runtime-image release pipeline (P0-11).

Builds a local immutable image from a fixed Git commit and locked inputs.
Code synchronization/publishing stays outside this tool: it reads only Git
objects at the supplied full revision, never fetches, commits, pushes, merges,
resets, or edits tracked files, and never contacts a registry or VPS.

Release is fail-closed. The image is built under a temporary tag, then lock,
lint, build, scan, and health gates run; only a fully checked image receives
the immutable revision tag and a manifest under ignored `.zeenet/local/release/`.
If any gate fails, temporary tags/images and partial manifests are removed and
the immutable tag is not created.

Exit codes: 0 success; 2 invalid input/lock/manifest; 3 Docker/base image
unavailable; 4 unsafe source state or immutable tag conflict; 5 release gate
failed (incomplete release blocked). Optional base-image pull uses the exact
locked digest only; no floating tag is pulled.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

DEFAULT_LOCK = "release/runtime.lock.json"
STATE_DIR = ".zeenet/local/release"
LOCK_SCHEMA = "zeenet-release-lock-v1"
MANIFEST_SCHEMA = "zeenet-release-manifest-v1"

EXIT_OK = 0
EXIT_ERROR = 2
EXIT_UNAVAILABLE = 3
EXIT_CONFLICT = 4
EXIT_GATE = 5

SHA_RE = re.compile(r"^[0-9a-f]{40}$")
DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
VERSION_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
IMAGE_RE = re.compile(r"^[a-z0-9][a-z0-9._/-]*$")
TAG_PART_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
COMMAND_RE = re.compile(r"^[A-Za-z0-9._+-]+$")
EXTENSION_RE = re.compile(r"^[A-Za-z0-9_]+$")
PECL_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*-[0-9]+(?:\.[0-9]+)+$")
ABS_PATH_RE = re.compile(r"^/[A-Za-z0-9._/-]+$")
SECRET_CHECK_RE = re.compile(r"(?i)(?:password|passwd|secret|token|private[_-]?key|api[_-]?key)\s*[:=]\s*\S+")

TOP_KEYS = ("schema", "image", "context", "runtime")
IMAGE_KEYS = (
    "repository",
    "version",
    "php_version",
    "base_image",
    "base_digest",
    "pecl_redis",
    "required_extensions",
    "forbidden_extensions",
)
CONTEXT_KEYS = ("path", "dockerfile", "inputs")
RUNTIME_KEYS = ("healthcheck_path", "forbidden_commands", "forbidden_paths", "max_image_bytes")
GATE_NAMES = ("lock", "lint", "build", "scan", "health", "manifest")


class ReleaseFailure(Exception):
    def __init__(self, code: int, message: str, gate: str = "input"):
        super().__init__(message)
        self.code = code
        self.message = message
        self.gate = gate


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def reject_constant(value):
    raise ValueError("invalid JSON constant %s" % value)


def strict_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def parse_json_strict(raw: str):
    return json.loads(raw, object_pairs_hook=strict_pairs, parse_constant=reject_constant)


def clean_env() -> dict:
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
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["PYTHONUNBUFFERED"] = "1"
    return env


def run_command(args, timeout=120, cwd=None, input_data=None):
    try:
        return subprocess.run(
            [str(arg) for arg in args],
            cwd=str(cwd) if cwd else None,
            env=clean_env(),
            input=input_data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise ReleaseFailure(EXIT_ERROR, "required command is not available: %s" % args[0]) from exc
    except subprocess.TimeoutExpired as exc:
        raise ReleaseFailure(EXIT_GATE, "command timed out: %s" % args[0]) from exc
    except OSError as exc:
        raise ReleaseFailure(EXIT_ERROR, "cannot execute command: %s" % args[0]) from exc


def resolve_repo(repo_arg) -> Path:
    candidate = Path(repo_arg or ".")
    try:
        candidate = candidate.resolve()
    except OSError as exc:
        raise ReleaseFailure(EXIT_ERROR, "repository path is unavailable") from exc
    if not candidate.is_dir():
        raise ReleaseFailure(EXIT_ERROR, "repository path is unavailable")
    proc = run_command(["git", "-C", str(candidate), "rev-parse", "--show-toplevel"], timeout=30)
    if proc.returncode != 0:
        raise ReleaseFailure(EXIT_ERROR, "not inside a Git work tree", gate="git")
    root = proc.stdout.decode("utf-8", "replace").strip()
    if not root:
        raise ReleaseFailure(EXIT_ERROR, "not inside a Git work tree", gate="git")
    return Path(root).resolve()


def git_bytes(repo: Path, args, timeout=60, gate="git"):
    proc = run_command(["git", "-C", str(repo)] + list(args), timeout=timeout)
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", "replace").strip().splitlines()
        message = detail[0] if detail else "git command failed"
        raise ReleaseFailure(EXIT_ERROR, "git read failed: %s" % message, gate=gate)
    return proc.stdout


def git_text(repo: Path, args, timeout=60, gate="git") -> str:
    return git_bytes(repo, args, timeout=timeout, gate=gate).decode("utf-8", "replace").strip()


def safe_relative(value, label):
    if not isinstance(value, str) or not value or "\\" in value or value.startswith("/"):
        raise ReleaseFailure(EXIT_ERROR, "%s must be a safe relative path" % label, gate="lock")
    parts = PurePosixPath(value).parts
    if not parts or any(part in ("", ".", "..") for part in parts):
        raise ReleaseFailure(EXIT_ERROR, "%s must be a safe relative path" % label, gate="lock")
    if PurePosixPath(value).as_posix() != value:
        raise ReleaseFailure(EXIT_ERROR, "%s must use normalized POSIX paths" % label, gate="lock")
    return value


def require_exact_keys(obj, keys, label, gate="lock"):
    if not isinstance(obj, dict):
        raise ReleaseFailure(EXIT_ERROR, "%s must be an object" % label, gate=gate)
    if set(obj.keys()) != set(keys):
        raise ReleaseFailure(EXIT_ERROR, "%s keys do not match the schema" % label, gate=gate)


def require_string_list(value, label, pattern=None, gate="lock", allow_empty=False):
    if not isinstance(value, list) or (not value and not allow_empty):
        raise ReleaseFailure(EXIT_ERROR, "%s must be a non-empty list" % label, gate=gate)
    if len(set(map(str, value))) != len(value):
        raise ReleaseFailure(EXIT_ERROR, "%s contains duplicates" % label, gate=gate)
    result = []
    for item in value:
        if not isinstance(item, str) or not item:
            raise ReleaseFailure(EXIT_ERROR, "%s contains an invalid entry" % label, gate=gate)
        if pattern is not None and not pattern.fullmatch(item):
            raise ReleaseFailure(EXIT_ERROR, "%s contains an invalid entry" % label, gate=gate)
        result.append(item)
    return result


def validate_lock_bytes(raw: bytes) -> dict:
    if not raw or b"\r" in raw or raw.startswith(b"\xef\xbb\xbf"):
        raise ReleaseFailure(EXIT_ERROR, "release lock must be LF-only UTF-8 without BOM", gate="lock")
    try:
        text = raw.decode("utf-8", "strict")
        lock = parse_json_strict(text)
    except (UnicodeDecodeError, ValueError, json.JSONDecodeError) as exc:
        raise ReleaseFailure(EXIT_ERROR, "release lock JSON is invalid", gate="lock") from exc
    require_exact_keys(lock, TOP_KEYS, "lock")
    if lock["schema"] != LOCK_SCHEMA:
        raise ReleaseFailure(EXIT_ERROR, "release lock schema is invalid", gate="lock")

    image = lock["image"]
    require_exact_keys(image, IMAGE_KEYS, "lock.image")
    if not isinstance(image["repository"], str) or not IMAGE_RE.fullmatch(image["repository"]):
        raise ReleaseFailure(EXIT_ERROR, "release lock image repository is invalid", gate="lock")
    version = image["version"]
    if not isinstance(version, str) or not TAG_PART_RE.fullmatch(version) or version.lower() == "latest":
        raise ReleaseFailure(EXIT_ERROR, "release lock image version is invalid", gate="lock")
    php_version = image["php_version"]
    if not isinstance(php_version, str) or not VERSION_RE.fullmatch(php_version):
        raise ReleaseFailure(EXIT_ERROR, "release lock PHP version is invalid", gate="lock")
    base_digest = image["base_digest"]
    if not isinstance(base_digest, str) or not DIGEST_RE.fullmatch(base_digest):
        raise ReleaseFailure(EXIT_ERROR, "release lock base digest is invalid", gate="lock")
    base_image = image["base_image"]
    if not isinstance(base_image, str) or base_image.count("@") != 1:
        raise ReleaseFailure(EXIT_ERROR, "release lock base image must be digest-pinned", gate="lock")
    base_ref, base_digest_value = base_image.rsplit("@", 1)
    if base_digest_value != base_digest:
        raise ReleaseFailure(EXIT_ERROR, "release lock base image/digest mismatch", gate="lock")
    if base_ref != "php:%s-fpm-alpine" % php_version:
        raise ReleaseFailure(EXIT_ERROR, "release lock base image tag must match locked PHP version (php:<version>-fpm-alpine)", gate="lock")
    pecl_redis = image["pecl_redis"]
    if not isinstance(pecl_redis, str) or not PECL_RE.fullmatch(pecl_redis):
        raise ReleaseFailure(EXIT_ERROR, "release lock PECL extension is invalid", gate="lock")
    required_ext = require_string_list(image["required_extensions"], "lock.image.required_extensions", EXTENSION_RE)
    for baseline in ("PDO", "pdo_pgsql", "redis"):
        if baseline not in required_ext:
            raise ReleaseFailure(EXIT_ERROR, "release lock required extensions omit %s" % baseline, gate="lock")
    require_string_list(image["forbidden_extensions"], "lock.image.forbidden_extensions", EXTENSION_RE, allow_empty=True)

    context = lock["context"]
    require_exact_keys(context, CONTEXT_KEYS, "lock.context")
    context_path = safe_relative(context["path"], "lock.context.path")
    dockerfile = safe_relative(context["dockerfile"], "lock.context.dockerfile")
    inputs = context["inputs"]
    if not isinstance(inputs, dict) or not inputs:
        raise ReleaseFailure(EXIT_ERROR, "release lock inputs must be a non-empty object", gate="lock")
    normalized_inputs = {}
    for path, digest in inputs.items():
        rel = safe_relative(path, "lock.context.inputs key")
        if not isinstance(digest, str) or not DIGEST_RE.fullmatch(digest):
            raise ReleaseFailure(EXIT_ERROR, "release lock input digest is invalid: %s" % rel, gate="lock")
        normalized_inputs[rel] = digest
    if dockerfile not in normalized_inputs:
        raise ReleaseFailure(EXIT_ERROR, "release lock inputs omit the Dockerfile", gate="lock")
    if not context_path:
        raise ReleaseFailure(EXIT_ERROR, "release lock context path is invalid", gate="lock")

    runtime = lock["runtime"]
    require_exact_keys(runtime, RUNTIME_KEYS, "lock.runtime")
    healthcheck = runtime["healthcheck_path"]
    if not isinstance(healthcheck, str) or not ABS_PATH_RE.fullmatch(healthcheck) or ".." in healthcheck.split("/"):
        raise ReleaseFailure(EXIT_ERROR, "release lock healthcheck path is invalid", gate="lock")
    require_string_list(runtime["forbidden_commands"], "lock.runtime.forbidden_commands", COMMAND_RE)
    forbidden_paths = require_string_list(runtime["forbidden_paths"], "lock.runtime.forbidden_paths")
    for path in forbidden_paths:
        if not ABS_PATH_RE.fullmatch(path) or ".." in path.split("/"):
            raise ReleaseFailure(EXIT_ERROR, "release lock forbidden path is invalid", gate="lock")
    max_size = runtime["max_image_bytes"]
    if not isinstance(max_size, int) or isinstance(max_size, bool) or not (1024 * 1024 <= max_size <= 4 * 1024 * 1024 * 1024):
        raise ReleaseFailure(EXIT_ERROR, "release lock max image size is invalid", gate="lock")
    return lock


def load_lock_at_revision(repo: Path, revision: str, lock_rel: str):
    lock_rel = safe_relative(lock_rel, "lock path")
    try:
        raw = git_bytes(repo, ["show", "%s:%s" % (revision, lock_rel)], gate="lock")
    except ReleaseFailure as exc:
        raise ReleaseFailure(EXIT_ERROR, "release lock is absent at the fixed revision", gate="lock") from exc
    lock = validate_lock_bytes(raw)
    return lock, raw, sha256_hex(raw)


def check_fixed_revision(repo: Path, revision: str, require_clean=True):
    if not isinstance(revision, str) or not SHA_RE.fullmatch(revision):
        raise ReleaseFailure(EXIT_ERROR, "revision must be a full 40-hex commit id", gate="source")
    proc = run_command(["git", "-C", str(repo), "cat-file", "-e", revision + "^{commit}"], timeout=30)
    if proc.returncode != 0:
        raise ReleaseFailure(EXIT_ERROR, "fixed revision is not a commit in this repository", gate="source")
    head = git_text(repo, ["rev-parse", "HEAD"], gate="source")
    if head != revision:
        raise ReleaseFailure(
            EXIT_CONFLICT,
            "HEAD does not match the fixed revision; sync/checkout occurs outside the release stage",
            gate="source",
        )
    if require_clean:
        status = git_text(repo, ["status", "--porcelain=v1", "--untracked-files=all"], gate="source")
        if status:
            raise ReleaseFailure(
                EXIT_CONFLICT,
                "worktree is not clean; code sync and commits occur outside the release stage",
                gate="source",
            )
    return head


def materialize_locked_inputs(repo: Path, revision: str, lock: dict):
    context = lock["context"]
    context_path = context["path"]
    expected = context["inputs"]
    raw_entries = git_bytes(
        repo,
        ["ls-tree", "-r", "-z", revision, "--", context_path],
        gate="lock",
    )
    entries = {}
    for record in raw_entries.split(b"\0"):
        if not record:
            continue
        try:
            meta, path_bytes = record.split(b"\t", 1)
            mode, kind, oid = meta.decode("ascii").split()
            path = path_bytes.decode("utf-8", "strict")
        except (ValueError, UnicodeDecodeError) as exc:
            raise ReleaseFailure(EXIT_ERROR, "cannot parse locked tree entries", gate="lock") from exc
        prefix = context_path + "/"
        if not path.startswith(prefix):
            raise ReleaseFailure(EXIT_ERROR, "locked context path escapes its directory", gate="lock")
        rel = path[len(prefix):]
        if not rel or rel in entries:
            raise ReleaseFailure(EXIT_ERROR, "locked context contains duplicate or empty paths", gate="lock")
        if mode not in ("100644", "100755") or kind != "blob":
            raise ReleaseFailure(EXIT_ERROR, "locked context contains a non-regular file: %s" % rel, gate="lock")
        entries[rel] = oid
    if set(entries.keys()) != set(expected.keys()):
        missing = sorted(set(expected.keys()) - set(entries.keys()))
        extra = sorted(set(entries.keys()) - set(expected.keys()))
        detail = []
        if missing:
            detail.append("missing=%s" % ",".join(missing[:5]))
        if extra:
            detail.append("extra=%s" % ",".join(extra[:5]))
        raise ReleaseFailure(EXIT_ERROR, "locked context does not match committed files (%s)" % "; ".join(detail), gate="lock")
    files = {}
    for rel in sorted(entries.keys()):
        data = git_bytes(repo, ["cat-file", "blob", entries[rel]], gate="lock")
        actual = "sha256:" + sha256_hex(data)
        if actual != expected[rel]:
            raise ReleaseFailure(EXIT_ERROR, "locked input hash mismatch: %s" % rel, gate="lock")
        files[rel] = data
    return files


def lint_sources(repo: Path, revision: str, lock: dict, files: dict):
    dockerfile_rel = lock["context"]["dockerfile"]
    raw = files[dockerfile_rel]
    if raw.startswith(b"\xef\xbb\xbf") or b"\r" in raw or b"\x00" in raw:
        raise ReleaseFailure(EXIT_GATE, "Dockerfile must be LF-only UTF-8 without BOM", gate="lint")
    try:
        text = raw.decode("utf-8", "strict")
    except UnicodeDecodeError as exc:
        raise ReleaseFailure(EXIT_GATE, "Dockerfile is not valid UTF-8", gate="lint") from exc
    if SECRET_CHECK_RE.search(text):
        raise ReleaseFailure(EXIT_GATE, "Dockerfile contains a secret-like assignment", gate="lint")

    logical = []
    pending = ""
    start_line = 1
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not pending:
            start_line = number
        if not stripped or stripped.startswith("#"):
            if pending:
                pending += " "
            continue
        if stripped.endswith("\\"):
            pending += stripped[:-1].strip() + " "
            continue
        pending += stripped
        logical.append((start_line, pending.strip()))
        pending = ""
    if pending:
        raise ReleaseFailure(EXIT_GATE, "Dockerfile has an unterminated line continuation", gate="lint")

    allowed = {
        "FROM",
        "RUN",
        "COPY",
        "ENV",
        "WORKDIR",
        "LABEL",
        "EXPOSE",
        "USER",
        "CMD",
        "ENTRYPOINT",
        "ARG",
        "STOPSIGNAL",
        "HEALTHCHECK",
    }
    from_count = 0
    copy_count = 0
    pecl_installs = []
    healthcheck_installed = False
    locked_pecl = lock["image"]["pecl_redis"]
    locked_healthcheck = lock["runtime"]["healthcheck_path"]
    for line_no, instruction in logical:
        if " " in instruction:
            keyword, args = instruction.split(" ", 1)
        else:
            keyword, args = instruction, ""
        keyword = keyword.upper()
        if keyword not in allowed:
            raise ReleaseFailure(EXIT_GATE, "Dockerfile uses forbidden instruction %s" % keyword, gate="lint")
        if keyword == "FROM":
            from_count += 1
            if from_count > 1:
                raise ReleaseFailure(EXIT_GATE, "Dockerfile multi-stage builds are not locked by this baseline", gate="lint")
            if args.strip() != lock["image"]["base_image"]:
                raise ReleaseFailure(EXIT_GATE, "Dockerfile FROM must equal the locked digest-pinned base image", gate="lint")
        elif keyword == "RUN":
            if re.search(r"(?i)\|\s*(?:sh|bash)\b", args) or "http://" in args or "https://" in args:
                raise ReleaseFailure(EXIT_GATE, "Dockerfile RUN contains a remote/pipe pattern", gate="lint")
            pecl_installs.extend(re.findall(r"\bpecl\s+install\s+([A-Za-z0-9._-]+)", args))
        elif keyword == "COPY":
            try:
                tokens = shlex.split(args, posix=True)
            except ValueError as exc:
                raise ReleaseFailure(EXIT_GATE, "Dockerfile COPY arguments are invalid", gate="lint") from exc
            if any(token.startswith("--from") for token in tokens):
                raise ReleaseFailure(EXIT_GATE, "Dockerfile COPY --from is not allowed", gate="lint")
            tokens = [token for token in tokens if not token.startswith("--")]
            if len(tokens) < 2:
                raise ReleaseFailure(EXIT_GATE, "Dockerfile COPY is incomplete", gate="lint")
            sources, destination = tokens[:-1], tokens[-1]
            if not destination.startswith("/") or ".." in destination.split("/"):
                raise ReleaseFailure(EXIT_GATE, "Dockerfile COPY destination must be a safe absolute path", gate="lint")
            for source in sources:
                if source not in lock["context"]["inputs"] or source == dockerfile_rel:
                    raise ReleaseFailure(EXIT_GATE, "Dockerfile COPY source is not locked: %s" % source, gate="lint")
                if any(char in source for char in "*?["):
                    raise ReleaseFailure(EXIT_GATE, "Dockerfile COPY wildcards are not allowed", gate="lint")
            if destination == locked_healthcheck:
                healthcheck_installed = True
            copy_count += 1

    if from_count != 1:
        raise ReleaseFailure(EXIT_GATE, "Dockerfile must contain exactly one FROM", gate="lint")
    if pecl_installs != [locked_pecl]:
        raise ReleaseFailure(
            EXIT_GATE,
            "Dockerfile PECL installs must equal the locked PECL extension %s" % locked_pecl,
            gate="lint",
        )
    if not healthcheck_installed:
        raise ReleaseFailure(EXIT_GATE, "Dockerfile does not install the locked healthcheck path", gate="lint")

    # The pipeline tool itself must compile at the fixed revision.
    tool_rel = "tools/zn_release.py"
    if tool_rel in lock["context"]["inputs"]:
        tool_bytes = files[tool_rel]
    else:
        tool_bytes = git_bytes(repo, ["show", "%s:%s" % (revision, tool_rel)], gate="lint")
    try:
        compile(tool_bytes.decode("utf-8", "strict"), tool_rel, "exec")
    except (UnicodeDecodeError, SyntaxError, ValueError) as exc:
        raise ReleaseFailure(EXIT_GATE, "release tool syntax lint failed", gate="lint") from exc

    return {
        "dockerfile": dockerfile_rel,
        "from": 1,
        "copies": copy_count,
        "locked_inputs": len(files),
        "pecl_installs": pecl_installs,
        "healthcheck_installed": True,
        "forbidden_instructions": 0,
        "secret_assignments": 0,
        "python_tools": "compiled",
    }


def docker_command(args, timeout=120, gate="build", missing_code=EXIT_UNAVAILABLE):
    try:
        return subprocess.run(
            ["docker"] + [str(arg) for arg in args],
            env=clean_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise ReleaseFailure(missing_code, "Docker CLI is not available", gate=gate) from exc
    except subprocess.TimeoutExpired as exc:
        raise ReleaseFailure(EXIT_GATE, "Docker command timed out", gate=gate) from exc
    except OSError as exc:
        raise ReleaseFailure(EXIT_UNAVAILABLE, "cannot execute Docker CLI", gate=gate) from exc


def docker_daemon_version():
    proc = docker_command(["version", "--format", "{{.Server.Version}}"], timeout=30)
    if proc.returncode != 0:
        raise ReleaseFailure(EXIT_UNAVAILABLE, "Docker daemon is unavailable", gate="build")
    version = proc.stdout.decode("utf-8", "replace").strip()
    if not version:
        raise ReleaseFailure(EXIT_UNAVAILABLE, "Docker daemon version is empty", gate="build")
    return version


def ensure_base_image(lock: dict):
    image = lock["image"]
    base_image = image["base_image"]
    base_digest = image["base_digest"]
    proc = docker_command(["image", "inspect", base_image, "--format", "{{json .RepoDigests}}"], timeout=60)
    pulled = False
    if proc.returncode != 0:
        pull = docker_command(["pull", base_image], timeout=900)
        if pull.returncode != 0:
            detail = pull.stderr.decode("utf-8", "replace").strip().splitlines()
            message = detail[-1] if detail else "docker pull failed"
            raise ReleaseFailure(EXIT_UNAVAILABLE, "locked base image is unavailable: %s" % message, gate="build")
        pulled = True
        proc = docker_command(["image", "inspect", base_image, "--format", "{{json .RepoDigests}}"], timeout=60)
    if proc.returncode != 0:
        raise ReleaseFailure(EXIT_UNAVAILABLE, "locked base image cannot be inspected", gate="build")
    try:
        digests = json.loads(proc.stdout.decode("utf-8", "replace"))
    except (ValueError, json.JSONDecodeError) as exc:
        raise ReleaseFailure(EXIT_ERROR, "base image digest list is invalid", gate="lock") from exc
    expected_suffix = "@" + base_digest
    if not isinstance(digests, list) or not any(isinstance(item, str) and item.endswith(expected_suffix) for item in digests):
        raise ReleaseFailure(EXIT_ERROR, "local base image does not match the locked digest", gate="lock")
    id_proc = docker_command(["image", "inspect", base_image, "--format", "{{.Id}}"], timeout=60)
    if id_proc.returncode != 0:
        raise ReleaseFailure(EXIT_UNAVAILABLE, "locked base image id is unavailable", gate="build")
    base_id = id_proc.stdout.decode("utf-8", "replace").strip()
    if not DIGEST_RE.fullmatch(base_id):
        raise ReleaseFailure(EXIT_ERROR, "locked base image id is invalid", gate="lock")
    return base_id, pulled


def inspect_image(image_ref: str, gate="build"):
    proc = docker_command(["image", "inspect", image_ref, "--format", "{{json .}}"], timeout=60, gate=gate)
    if proc.returncode != 0:
        raise ReleaseFailure(EXIT_GATE, "built image is not inspectable", gate=gate)
    try:
        data = json.loads(proc.stdout.decode("utf-8", "replace"))
    except (ValueError, json.JSONDecodeError) as exc:
        raise ReleaseFailure(EXIT_GATE, "image inspection JSON is invalid", gate=gate) from exc
    if not isinstance(data, dict) or not isinstance(data.get("Id"), str) or not DIGEST_RE.fullmatch(data["Id"]):
        raise ReleaseFailure(EXIT_GATE, "image id is invalid", gate=gate)
    return data


def build_image(repo: Path, revision: str, lock: dict, lock_sha: str, files: dict, state: dict):
    image = lock["image"]
    repository = image["repository"]
    version = image["version"]
    short_rev = revision[:12]
    final_ref = "%s:%s-%s" % (repository, version, short_rev)
    temp_tag = "%s:pending-%s-%s" % (repository, short_rev, uuid.uuid4().hex[:8])
    context_dir = Path(tempfile.mkdtemp(prefix="zn-release-context-"))
    try:
        for rel, data in files.items():
            target = context_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        iid_path = context_dir / ".image.iid"
        cmd = [
            "build",
            "--pull=false",
            "--label",
            "org.opencontainers.image.revision=" + revision,
            "--label",
            "org.opencontainers.image.version=" + version,
            "--label",
            "zeenet.release.build_version=" + version,
            "--label",
            "zeenet.release.lock.sha256=" + lock_sha,
            "--label",
            "zeenet.release.base.digest=" + image["base_digest"],
            "--iidfile",
            str(iid_path),
            "-t",
            temp_tag,
            "-f",
            str(context_dir / lock["context"]["dockerfile"]),
            str(context_dir),
        ]
        state["temp_tag"] = temp_tag
        proc = docker_command(cmd, timeout=1800, gate="build")
        if proc.returncode != 0:
            detail = proc.stderr.decode("utf-8", "replace").strip().splitlines()
            message = detail[-1] if detail else "docker build failed"
            raise ReleaseFailure(EXIT_GATE, "immutable image build failed: %s" % message, gate="build")
        try:
            image_id = iid_path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise ReleaseFailure(EXIT_GATE, "docker build did not write an image id", gate="build") from exc
        if not DIGEST_RE.fullmatch(image_id):
            raise ReleaseFailure(EXIT_GATE, "docker build image id is invalid", gate="build")
        state["built_id"] = image_id
        info = inspect_image(temp_tag, gate="build")
        if info["Id"] != image_id:
            raise ReleaseFailure(EXIT_GATE, "built image id does not match the iid file", gate="build")
        labels = info.get("Config", {}).get("Labels") or {}
        expected_labels = {
            "org.opencontainers.image.revision": revision,
            "org.opencontainers.image.version": version,
            "zeenet.release.build_version": version,
            "zeenet.release.lock.sha256": lock_sha,
            "zeenet.release.base.digest": image["base_digest"],
        }
        for key, value in expected_labels.items():
            if labels.get(key) != value:
                raise ReleaseFailure(EXIT_GATE, "image label mismatch: %s" % key, gate="build")
        if info.get("Os") != "linux" or not isinstance(info.get("Architecture"), str) or not info["Architecture"]:
            raise ReleaseFailure(EXIT_GATE, "image platform metadata is invalid", gate="build")
        size = info.get("Size")
        if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
            raise ReleaseFailure(EXIT_GATE, "image size metadata is invalid", gate="build")
        return {
            "final_ref": final_ref,
            "temp_tag": temp_tag,
            "image_id": image_id,
            "size_bytes": size,
            "architecture": info["Architecture"],
            "os": info["Os"],
            "labels": labels,
            "config_env": info.get("Config", {}).get("Env") or [],
            "created": info.get("Created", ""),
        }
    finally:
        try:
            context_dir.rmdir()
        except OSError:
            # Remove the temporary build context including the iid file.
            for child in sorted(context_dir.rglob("*"), reverse=True):
                try:
                    if child.is_file() or child.is_symlink():
                        child.unlink()
                    else:
                        child.rmdir()
                except OSError:
                    pass
            try:
                context_dir.rmdir()
            except OSError:
                pass


def scan_image(build: dict, lock: dict):
    info = inspect_image(build["temp_tag"], gate="scan")
    labels = info.get("Config", {}).get("Labels") or {}
    if labels.get("zeenet.release.lock.sha256") != build["labels"].get("zeenet.release.lock.sha256"):
        raise ReleaseFailure(EXIT_GATE, "image labels changed before scan", gate="scan")
    env_values = info.get("Config", {}).get("Env") or []
    for entry in env_values:
        if not isinstance(entry, str):
            continue
        if SECRET_CHECK_RE.search(entry):
            raise ReleaseFailure(EXIT_GATE, "image environment contains a secret-like value", gate="scan")
    size = info.get("Size")
    if not isinstance(size, int) or size > lock["runtime"]["max_image_bytes"]:
        raise ReleaseFailure(EXIT_GATE, "image exceeds the locked size budget", gate="scan")

    runtime = lock["runtime"]
    forbidden_commands = runtime["forbidden_commands"]
    forbidden_paths = runtime["forbidden_paths"]
    healthcheck = runtime["healthcheck_path"]
    script = """
set -eu
for tool in %s; do
    if command -v "$tool" >/dev/null 2>&1; then
        echo "forbidden-command:$tool"
        exit 20
    fi
done
for path in %s; do
    if [ -e "$path" ]; then
        echo "forbidden-path:$path"
        exit 21
    fi
done
if [ ! -f "%s" ]; then
    echo "missing-healthcheck"
    exit 22
fi
found=$(find /app /var/www /usr/src /opt /srv /etc/zeenet -xdev \\( -name '.env' -o -name '*.pem' -o -name '*.key' -o -name 'id_rsa' \\) 2>/dev/null | head -n 5 || true)
if [ -n "$found" ]; then
    echo "secret-file:$found"
    exit 23
fi
echo "scan=PASS forbidden_commands=0 forbidden_paths=0 secret_files=0"
""" % (
        " ".join(shlex.quote(item) for item in forbidden_commands),
        " ".join(shlex.quote(item) for item in forbidden_paths),
        healthcheck.replace('"', '\\"'),
    )
    proc = docker_command(
        [
            "run",
            "--rm",
            "--network",
            "none",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=8m",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--user",
            "65534:65534",
            "--entrypoint",
            "sh",
            build["image_id"],
            "-ec",
            script,
        ],
        timeout=120,
        gate="scan",
    )
    output = (proc.stdout + b"\n" + proc.stderr).decode("utf-8", "replace").strip()
    if proc.returncode != 0 or "scan=PASS" not in output:
        detail = output.splitlines()[0] if output.splitlines() else "image scan failed"
        raise ReleaseFailure(EXIT_GATE, "runtime image scan failed: %s" % detail, gate="scan")
    return {
        "forbidden_commands": len(forbidden_commands),
        "forbidden_commands_found": 0,
        "forbidden_paths": len(forbidden_paths),
        "forbidden_paths_found": 0,
        "environment_secrets": 0,
        "secret_files": 0,
        "non_root_scan": True,
        "size_budget_bytes": runtime["max_image_bytes"],
    }


def health_check_image(build: dict, lock: dict):
    image = lock["image"]
    runtime = lock["runtime"]
    php_version = image["php_version"]
    required = image["required_extensions"]
    forbidden = image["forbidden_extensions"]
    healthcheck = runtime["healthcheck_path"]
    extension_checks = "\n".join(
        "php -r %s || { echo \"missing-extension:%s\"; exit 31; }"
        % (shlex.quote('exit(extension_loaded("%s") ? 0 : 1);' % ext), ext)
        for ext in required
    )
    forbidden_checks = "\n".join(
        'if php -m | grep -ixq %s; then echo "forbidden-extension:%s"; exit 32; fi'
        % (shlex.quote(ext), shlex.quote(ext))
        for ext in forbidden
    )
    script = """
set -eu
php_version=$(php -r 'echo PHP_VERSION;')
if [ "$php_version" != %s ]; then
    echo "php-version:$php_version"
    exit 30
fi
%s
%s
php -l %s >/dev/null
php-fpm -t >/dev/null
php-fpm -D
php -r '$ok=false; for ($i=0; $i<50; $i++) { $s=@fsockopen("127.0.0.1", 9000, $e, $m, 0.2); if ($s) { fclose($s); $ok=true; break; } usleep(100000); } exit($ok ? 0 : 1);' || { echo "fpm-not-listening"; exit 35; }
if php %s >/tmp/health.out 2>&1; then
    echo "unexpected-healthy-without-services"
    exit 33
fi
grep -q '^unhealthy:' /tmp/health.out || { echo "healthcheck-not-fail-closed"; exit 34; }
echo "health=PASS php=$php_version fpm=listening fail_closed=yes"
""" % (
        shlex.quote(php_version),
        extension_checks,
        forbidden_checks,
        shlex.quote(healthcheck),
        shlex.quote(healthcheck),
    )
    proc = docker_command(
        [
            "run",
            "--rm",
            "--network",
            "none",
            "--tmpfs",
            "/tmp:rw,size=8m",
            "--tmpfs",
            "/run:rw,size=8m",
            "--entrypoint",
            "sh",
            build["image_id"],
            "-ec",
            script,
        ],
        timeout=120,
        gate="health",
    )
    output = (proc.stdout + b"\n" + proc.stderr).decode("utf-8", "replace").strip()
    if proc.returncode != 0 or "health=PASS" not in output:
        detail = output.splitlines()[0] if output.splitlines() else "runtime health check failed"
        raise ReleaseFailure(EXIT_GATE, "runtime health gate failed: %s" % detail, gate="health")
    return {
        "php_version": php_version,
        "required_extensions": list(required),
        "forbidden_extensions": list(forbidden),
        "fpm_config": "ok",
        "fpm_listening": True,
        "healthcheck_fail_closed": True,
    }


def manifest_path(repo: Path, revision: str):
    return repo / STATE_DIR / revision / "manifest.json"


def display_path(repo: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(repo.resolve()).as_posix()
    except (OSError, ValueError):
        return str(path)


def ensure_state_ignored(repo: Path, revision: str):
    rel = "%s/%s/manifest.json" % (STATE_DIR, revision)
    proc = run_command(["git", "-C", str(repo), "check-ignore", "-q", "--", rel], timeout=30)
    if proc.returncode != 0:
        raise ReleaseFailure(EXIT_ERROR, "release output directory is not Git-ignored", gate="manifest")


def validate_manifest_obj(manifest: dict, manifest_file: Path = None):
    require_exact_keys(
        manifest,
        ("schema", "status", "result", "generated_at", "revision", "revision_short", "lock", "source", "image", "gates", "checks", "mutations"),
        "manifest",
        gate="manifest",
    )
    if manifest["schema"] != MANIFEST_SCHEMA or manifest["status"] != "complete" or manifest["result"] != "PASS":
        raise ReleaseFailure(EXIT_ERROR, "manifest status/schema is invalid", gate="manifest")
    revision = manifest["revision"]
    if not isinstance(revision, str) or not SHA_RE.fullmatch(revision):
        raise ReleaseFailure(EXIT_ERROR, "manifest revision is invalid", gate="manifest")
    if manifest["revision_short"] != revision[:12]:
        raise ReleaseFailure(EXIT_ERROR, "manifest short revision is invalid", gate="manifest")
    if not isinstance(manifest["generated_at"], str) or not manifest["generated_at"].endswith("Z"):
        raise ReleaseFailure(EXIT_ERROR, "manifest timestamp is invalid", gate="manifest")

    lock = manifest["lock"]
    require_exact_keys(lock, ("path", "schema", "sha256"), "manifest.lock", gate="manifest")
    if lock["schema"] != LOCK_SCHEMA or not isinstance(lock["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", lock["sha256"]):
        raise ReleaseFailure(EXIT_ERROR, "manifest lock reference is invalid", gate="manifest")
    safe_relative(lock["path"], "manifest.lock.path")

    source = manifest["source"]
    require_exact_keys(
        source,
        ("clean_worktree", "snapshot", "code_sync", "git_fetch", "git_push", "git_commit", "git_worktree_mutations"),
        "manifest.source",
        gate="manifest",
    )
    if source != {
        "clean_worktree": True,
        "snapshot": "git_objects_at_fixed_revision",
        "code_sync": "separate",
        "git_fetch": False,
        "git_push": False,
        "git_commit": False,
        "git_worktree_mutations": False,
    }:
        raise ReleaseFailure(EXIT_ERROR, "manifest source separation is invalid", gate="manifest")

    image = manifest["image"]
    require_exact_keys(
        image,
        (
            "repository",
            "version",
            "reference",
            "local_image_id",
            "local_image_digest",
            "registry_digest",
            "base_image",
            "base_digest",
            "base_image_id",
            "base_pulled",
            "php_version",
            "required_extensions",
            "size_bytes",
            "size_mb",
            "os",
            "architecture",
            "labels",
            "registry_published",
            "vps_deployed",
        ),
        "manifest.image",
        gate="manifest",
    )
    if not isinstance(image["repository"], str) or not IMAGE_RE.fullmatch(image["repository"]):
        raise ReleaseFailure(EXIT_ERROR, "manifest image repository is invalid", gate="manifest")
    if not isinstance(image["version"], str) or not TAG_PART_RE.fullmatch(image["version"]):
        raise ReleaseFailure(EXIT_ERROR, "manifest image version is invalid", gate="manifest")
    expected_ref = "%s:%s-%s" % (image["repository"], image["version"], revision[:12])
    if image["reference"] != expected_ref:
        raise ReleaseFailure(EXIT_ERROR, "manifest image reference is invalid", gate="manifest")
    if not isinstance(image["local_image_id"], str) or not DIGEST_RE.fullmatch(image["local_image_id"]):
        raise ReleaseFailure(EXIT_ERROR, "manifest image id is invalid", gate="manifest")
    if image["local_image_digest"] != image["local_image_id"]:
        raise ReleaseFailure(EXIT_ERROR, "manifest image digest does not match its id", gate="manifest")
    if image["registry_digest"] is not None:
        raise ReleaseFailure(EXIT_ERROR, "manifest cannot claim a registry digest in local-only release", gate="manifest")
    if not isinstance(image["base_digest"], str) or not DIGEST_RE.fullmatch(image["base_digest"]):
        raise ReleaseFailure(EXIT_ERROR, "manifest base digest is invalid", gate="manifest")
    if not isinstance(image["base_image"], str) or not image["base_image"].endswith("@" + image["base_digest"]):
        raise ReleaseFailure(EXIT_ERROR, "manifest base image is invalid", gate="manifest")
    if not isinstance(image["base_image_id"], str) or not DIGEST_RE.fullmatch(image["base_image_id"]):
        raise ReleaseFailure(EXIT_ERROR, "manifest base image id is invalid", gate="manifest")
    if not isinstance(image["base_pulled"], bool):
        raise ReleaseFailure(EXIT_ERROR, "manifest base_pulled is invalid", gate="manifest")
    if image["registry_published"] is not False or image["vps_deployed"] is not False:
        raise ReleaseFailure(EXIT_ERROR, "manifest must not claim registry or VPS deployment", gate="manifest")
    if not isinstance(image["size_bytes"], int) or isinstance(image["size_bytes"], bool) or image["size_bytes"] <= 0:
        raise ReleaseFailure(EXIT_ERROR, "manifest image size is invalid", gate="manifest")
    if not isinstance(image["labels"], dict):
        raise ReleaseFailure(EXIT_ERROR, "manifest labels are invalid", gate="manifest")
    expected_labels = {
        "org.opencontainers.image.revision": revision,
        "org.opencontainers.image.version": image["version"],
        "zeenet.release.build_version": image["version"],
        "zeenet.release.lock.sha256": lock["sha256"],
        "zeenet.release.base.digest": image["base_digest"],
    }
    for key, value in expected_labels.items():
        if image["labels"].get(key) != value:
            raise ReleaseFailure(EXIT_ERROR, "manifest label mismatch: %s" % key, gate="manifest")
    if not isinstance(image["required_extensions"], list) or not image["required_extensions"]:
        raise ReleaseFailure(EXIT_ERROR, "manifest extensions are invalid", gate="manifest")
    if image["os"] != "linux" or not isinstance(image["architecture"], str) or not image["architecture"]:
        raise ReleaseFailure(EXIT_ERROR, "manifest platform is invalid", gate="manifest")

    gates = manifest["gates"]
    require_exact_keys(gates, GATE_NAMES, "manifest.gates", gate="manifest")
    if any(gates[key] != "PASS" for key in GATE_NAMES):
        raise ReleaseFailure(EXIT_ERROR, "manifest has a non-PASS gate", gate="manifest")
    checks = manifest["checks"]
    require_exact_keys(checks, GATE_NAMES, "manifest.checks", gate="manifest")
    for key in GATE_NAMES:
        if not isinstance(checks[key], dict):
            raise ReleaseFailure(EXIT_ERROR, "manifest check is not an object: %s" % key, gate="manifest")
    mutations = manifest["mutations"]
    require_exact_keys(mutations, ("git", "registry", "vps", "docker_local"), "manifest.mutations", gate="manifest")
    if mutations["git"] != "none" or mutations["registry"] != "none" or mutations["vps"] != "none":
        raise ReleaseFailure(EXIT_ERROR, "manifest mutations are invalid", gate="manifest")
    if manifest_file is not None and not manifest_file.exists():
        raise ReleaseFailure(EXIT_ERROR, "manifest file is missing", gate="manifest")
    return manifest


def manifest_bytes(manifest: dict) -> bytes:
    return (json.dumps(manifest, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("utf-8")


def cleanup_built_release(state: dict):
    temp_tag = state.get("temp_tag")
    built_id = state.get("built_id")
    promoted = state.get("promoted", False)
    preexisting_final_same = state.get("preexisting_final_same", False)
    temp_manifest = state.get("temp_manifest")
    if temp_manifest:
        try:
            Path(temp_manifest).unlink()
        except OSError:
            pass
    commands = []
    if state.get("tagged_final") and not promoted and state.get("final_ref"):
        commands.append(["image", "rm", state["final_ref"]])
    if temp_tag:
        commands.append(["image", "rm", temp_tag])
    if built_id and not promoted and not preexisting_final_same:
        commands.append(["image", "rm", built_id])
    for command in commands:
        try:
            docker_command(command, timeout=60, gate="manifest")
        except ReleaseFailure:
            pass


def run_release(args):
    repo = resolve_repo(args.repo)
    revision = args.revision
    check_fixed_revision(repo, revision, require_clean=True)
    lock, lock_raw, lock_sha = load_lock_at_revision(repo, revision, args.lock)
    files = materialize_locked_inputs(repo, revision, lock)
    lint_details = lint_sources(repo, revision, lock, files)
    ensure_state_ignored(repo, revision)

    docker_version = docker_daemon_version()
    base_id, pulled = ensure_base_image(lock)

    state = {"temp_tag": None, "built_id": None, "tagged_final": False, "promoted": False}
    try:
        build = build_image(repo, revision, lock, lock_sha, files, state)
        state["final_ref"] = build["final_ref"]
        scan_details = scan_image(build, lock)
        health_details = health_check_image(build, lock)
        # The release stage only reads Git objects; verify it left source/HEAD untouched.
        check_fixed_revision(repo, revision, require_clean=True)

        final_ref = build["final_ref"]
        existing_proc = docker_command(["image", "inspect", final_ref, "--format", "{{.Id}}"], timeout=60, gate="manifest")
        existing_id = None
        if existing_proc.returncode == 0:
            existing_id = existing_proc.stdout.decode("utf-8", "replace").strip()
            if existing_id != build["image_id"]:
                raise ReleaseFailure(
                    EXIT_CONFLICT,
                    "immutable image tag already exists with a different image id",
                    gate="manifest",
                )
            state["preexisting_final_same"] = True

        manifest = {
            "schema": MANIFEST_SCHEMA,
            "status": "complete",
            "result": "PASS",
            "generated_at": utc_now(),
            "revision": revision,
            "revision_short": revision[:12],
            "lock": {"path": args.lock, "schema": LOCK_SCHEMA, "sha256": lock_sha},
            "source": {
                "clean_worktree": True,
                "snapshot": "git_objects_at_fixed_revision",
                "code_sync": "separate",
                "git_fetch": False,
                "git_push": False,
                "git_commit": False,
                "git_worktree_mutations": False,
            },
            "image": {
                "repository": lock["image"]["repository"],
                "version": lock["image"]["version"],
                "reference": final_ref,
                "local_image_id": build["image_id"],
                "local_image_digest": build["image_id"],
                "registry_digest": None,
                "base_image": lock["image"]["base_image"],
                "base_digest": lock["image"]["base_digest"],
                "base_image_id": base_id,
                "base_pulled": pulled,
                "php_version": lock["image"]["php_version"],
                "required_extensions": list(lock["image"]["required_extensions"]),
                "size_bytes": build["size_bytes"],
                "size_mb": round(build["size_bytes"] / (1024.0 * 1024.0), 2),
                "os": build["os"],
                "architecture": build["architecture"],
                "labels": build["labels"],
                "registry_published": False,
                "vps_deployed": False,
            },
            "gates": {name: "PASS" for name in GATE_NAMES},
            "checks": {
                "lock": {
                    "schema": LOCK_SCHEMA,
                    "lock_sha256": lock_sha,
                    "locked_inputs": len(files),
                    "base_digest": lock["image"]["base_digest"],
                },
                "lint": lint_details,
                "build": {
                    "docker_server": docker_version,
                    "docker_build": "PASS",
                    "from": lock["image"]["base_image"],
                    "labels_verified": True,
                },
                "scan": scan_details,
                "health": health_details,
                "manifest": {"validated": True, "complete": True},
            },
            "mutations": {"git": "none", "registry": "none", "vps": "none", "docker_local": "local image and tag only"},
        }

        manifest_file = manifest_path(repo, revision)
        manifest_file.parent.mkdir(parents=True, exist_ok=True)
        temp_manifest = manifest_file.with_name(".manifest.%s.tmp" % uuid.uuid4().hex)
        if manifest_file.exists():
            try:
                existing_bytes = manifest_file.read_bytes()
                existing_manifest = parse_json_strict(existing_bytes.decode("utf-8", "strict"))
            except (OSError, UnicodeDecodeError, ValueError, json.JSONDecodeError) as exc:
                raise ReleaseFailure(EXIT_ERROR, "existing release manifest is invalid", gate="manifest") from exc
            validate_manifest_obj(existing_manifest, manifest_file)
            if existing_manifest.get("image", {}).get("local_image_id") != build["image_id"]:
                raise ReleaseFailure(EXIT_CONFLICT, "existing release manifest refers to a different image id", gate="manifest")
            final_manifest_bytes = existing_bytes
            manifest_action = "existing"
        else:
            validate_manifest_obj(manifest)
            final_manifest_bytes = manifest_bytes(manifest)
            try:
                temp_manifest.write_bytes(final_manifest_bytes)
                parsed = parse_json_strict(final_manifest_bytes.decode("utf-8", "strict"))
                validate_manifest_obj(parsed)
            except (OSError, UnicodeDecodeError, ValueError, json.JSONDecodeError, ReleaseFailure) as exc:
                try:
                    temp_manifest.unlink()
                except OSError:
                    pass
                if isinstance(exc, ReleaseFailure):
                    raise
                raise ReleaseFailure(EXIT_GATE, "release manifest validation failed", gate="manifest") from exc
            manifest_action = "written"
            state["temp_manifest"] = str(temp_manifest)

        if existing_id is None:
            tag_proc = docker_command(["tag", build["image_id"], final_ref], timeout=60, gate="manifest")
            if tag_proc.returncode != 0:
                raise ReleaseFailure(EXIT_GATE, "cannot tag immutable release image", gate="manifest")
            state["tagged_final"] = True

        if manifest_action == "written":
            try:
                os.replace(str(temp_manifest), str(manifest_file))
                state["temp_manifest"] = None
            except OSError as exc:
                if state["tagged_final"]:
                    docker_command(["image", "rm", final_ref], timeout=60, gate="manifest")
                    state["tagged_final"] = False
                try:
                    temp_manifest.unlink()
                except OSError:
                    pass
                state["temp_manifest"] = None
                raise ReleaseFailure(EXIT_GATE, "cannot write release manifest", gate="manifest") from exc
        state["promoted"] = True

        manifest_sha = sha256_hex(final_manifest_bytes)
        data = manifest["image"]
        return {
            "manifest_path": display_path(repo, manifest_file),
            "manifest_sha256": manifest_sha,
            "manifest_action": manifest_action,
            "revision": revision,
            "final_ref": final_ref,
            "image_id": build["image_id"],
            "base_image_id": base_id,
            "base_pulled": "yes" if pulled else "no",
            "size_bytes": build["size_bytes"],
            "size_mb": round(build["size_bytes"] / (1024.0 * 1024.0), 2),
            "architecture": build["architecture"],
            "os": build["os"],
            "lock_sha256": lock_sha,
        }
    finally:
        try:
            cleanup_built_release(state)
        except ReleaseFailure:
            pass


def run_inspect(args):
    repo = resolve_repo(args.repo)
    check_fixed_revision(repo, args.revision, require_clean=True)
    lock, lock_raw, lock_sha = load_lock_at_revision(repo, args.revision, args.lock)
    files = materialize_locked_inputs(repo, args.revision, lock)
    lint_details = lint_sources(repo, args.revision, lock, files)
    final_ref = "%s:%s-%s" % (
        lock["image"]["repository"],
        lock["image"]["version"],
        args.revision[:12],
    )
    return {
        "lock_sha256": lock_sha,
        "revision": args.revision,
        "context": lock["context"]["path"],
        "inputs": len(files),
        "base_image": lock["image"]["base_image"],
        "base_digest": lock["image"]["base_digest"],
        "reference": final_ref,
        "lint": lint_details,
    }


def run_verify_manifest(args):
    repo = resolve_repo(args.repo)
    if args.revision and not SHA_RE.fullmatch(args.revision):
        raise ReleaseFailure(EXIT_ERROR, "verify-manifest revision must be a full 40-hex commit id", gate="manifest")
    if args.manifest:
        manifest_file = Path(args.manifest)
        if not manifest_file.is_absolute():
            manifest_file = Path.cwd() / manifest_file
    else:
        if not args.revision:
            raise ReleaseFailure(EXIT_ERROR, "verify-manifest needs --manifest or a full --revision", gate="manifest")
        manifest_file = manifest_path(repo, args.revision)
    try:
        raw = manifest_file.read_bytes()
    except OSError as exc:
        raise ReleaseFailure(EXIT_ERROR, "release manifest file is unreadable", gate="manifest") from exc
    if raw.startswith(b"\xef\xbb\xbf") or b"\r" in raw:
        raise ReleaseFailure(EXIT_ERROR, "release manifest must be LF-only UTF-8 without BOM", gate="manifest")
    try:
        manifest = parse_json_strict(raw.decode("utf-8", "strict"))
    except (UnicodeDecodeError, ValueError, json.JSONDecodeError) as exc:
        raise ReleaseFailure(EXIT_ERROR, "release manifest JSON is invalid", gate="manifest") from exc
    validate_manifest_obj(manifest, manifest_file)
    if args.revision and manifest["revision"] != args.revision:
        raise ReleaseFailure(EXIT_ERROR, "manifest revision does not match requested revision", gate="manifest")
    # Bind the manifest lock hash to the lock blob committed at its fixed revision.
    lock_rel = manifest["lock"]["path"]
    try:
        lock_raw = git_bytes(repo, ["show", "%s:%s" % (manifest["revision"], lock_rel)], gate="lock")
    except ReleaseFailure as exc:
        raise ReleaseFailure(EXIT_ERROR, "release lock is absent at the manifest revision", gate="lock") from exc
    if sha256_hex(lock_raw) != manifest["lock"]["sha256"]:
        raise ReleaseFailure(EXIT_ERROR, "manifest lock hash does not match the fixed revision", gate="lock")
    reference = manifest["image"]["reference"]
    image_id = manifest["image"]["local_image_id"]
    proc = docker_command(["image", "inspect", reference, "--format", "{{.Id}}"], timeout=60, gate="manifest")
    if proc.returncode != 0:
        raise ReleaseFailure(EXIT_ERROR, "manifest image reference is not available locally", gate="manifest")
    actual_id = proc.stdout.decode("utf-8", "replace").strip()
    if actual_id != image_id:
        raise ReleaseFailure(EXIT_ERROR, "manifest image id does not match the local image tag", gate="manifest")
    info = inspect_image(reference, gate="manifest")
    labels = info.get("Config", {}).get("Labels") or {}
    for key, value in (
        (
            "org.opencontainers.image.revision",
            manifest["revision"],
        ),
        (
            "org.opencontainers.image.version",
            manifest["image"]["version"],
        ),
        (
            "zeenet.release.build_version",
            manifest["image"]["version"],
        ),
        (
            "zeenet.release.lock.sha256",
            manifest["lock"]["sha256"],
        ),
        (
            "zeenet.release.base.digest",
            manifest["image"]["base_digest"],
        ),
    ):
        if labels.get(key) != value:
            raise ReleaseFailure(EXIT_ERROR, "local image label mismatch: %s" % key, gate="manifest")
    return {
        "manifest_file": display_path(repo, manifest_file),
        "manifest_sha256": sha256_hex(raw),
        "manifest": manifest,
    }


def print_kv(key, value):
    if isinstance(value, bool):
        value = "yes" if value else "no"
    print("%s=%s" % (key, value))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="ZeeNet V5 immutable runtime-image pipeline (P0-11): fixed revision + lock -> checked local image + manifest."
    )
    sub = parser.add_subparsers(dest="command")
    for name in ("inspect", "release"):
        cmd = sub.add_parser(name, help="Verify lock/lint preflight" if name == "inspect" else "Build and gate an immutable local release")
        cmd.add_argument("--repo", default=".", help="Git repository path")
        cmd.add_argument("--lock", default=DEFAULT_LOCK, help="Lock file path relative to repository")
        cmd.add_argument("--revision", required=True, help="Full 40-hex fixed commit id; must equal HEAD")
    verify = sub.add_parser("verify-manifest", help="Validate a release manifest against its local immutable image")
    verify.add_argument("--repo", default=".", help="Git repository path")
    verify.add_argument("--manifest", help="Manifest path (defaults to ignored state for --revision)")
    verify.add_argument("--revision", help="Fixed revision used to locate the default manifest")
    args = parser.parse_args(argv)
    if args.command not in ("inspect", "release", "verify-manifest"):
        parser.print_usage(sys.stderr)
        return EXIT_ERROR
    try:
        if args.command == "inspect":
            data = run_inspect(args)
            print("inspect=PASS")
            print_kv("lock_sha256", data["lock_sha256"])
            print_kv("revision", data["revision"])
            print_kv("context", data["context"])
            print_kv("inputs", data["inputs"])
            print_kv("base_image", data["base_image"])
            print_kv("base_digest", data["base_digest"])
            print_kv("reference", data["reference"])
            print_kv("lint", "PASS")
            print_kv("lock", "PASS")
            print_kv("fixed_revision", "PASS")
            print_kv("mutations", "none")
            return EXIT_OK
        if args.command == "release":
            data = run_release(args)
            print("release=PASS")
            print_kv("status", "complete")
            print_kv("revision", data["revision"])
            print_kv("reference", data["final_ref"])
            print_kv("image_id", data["image_id"])
            print_kv("base_image_id", data["base_image_id"])
            print_kv("base_pulled", data["base_pulled"])
            print_kv("lock_sha256", data["lock_sha256"])
            print_kv("os", data["os"])
            print_kv("architecture", data["architecture"])
            print_kv("size_bytes", data["size_bytes"])
            print_kv("size_mb", data["size_mb"])
            print_kv("gates", "lock:PASS,lint:PASS,build:PASS,scan:PASS,health:PASS,manifest:PASS")
            print_kv("manifest", data["manifest_path"])
            print_kv("manifest_action", data["manifest_action"])
            print_kv("manifest_sha256", data["manifest_sha256"])
            print_kv("registry_push", "no")
            print_kv("vps_deploy", "no")
            print_kv("git_mutation", "no")
            return EXIT_OK
        data = run_verify_manifest(args)
        print("manifest_verify=PASS")
        print_kv("manifest", data["manifest_file"])
        print_kv("manifest_sha256", data["manifest_sha256"])
        manifest = data["manifest"]
        print_kv("revision", manifest["revision"])
        print_kv("reference", manifest["image"]["reference"])
        print_kv("image_id", manifest["image"]["local_image_id"])
        print_kv("gates", ",".join("%s:%s" % (key, manifest["gates"][key]) for key in GATE_NAMES))
        return EXIT_OK
    except ReleaseFailure as exc:
        prefix = "manifest_verify" if args.command == "verify-manifest" else args.command
        if args.command == "release":
            prefix = "release"
        print("%s=FAIL gate=%s reason=%s" % (prefix, exc.gate, exc.message), file=sys.stderr)
        if args.command == "release":
            try:
                print("release=FAIL gate=%s reason=%s" % (exc.gate, exc.message))
            except OSError:
                pass
        return exc.code
    except Exception as exc:  # noqa: BLE001 - report concise failure without traceback
        print(
            "%s=FAIL gate=internal reason=%s" % (args.command, type(exc).__name__),
            file=sys.stderr,
        )
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
