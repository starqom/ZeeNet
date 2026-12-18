#!/usr/bin/env python3
"""ZeeNet V5 team bootstrap and shift tooling (independent P0-06/P0-07 parts).

Standard-library-only, agent-agnostic helper for a new member clone/setup,
start-of-shift fast-forward synchronization, local version/Docker environment
validation, the shared OpenCode / Claude Code / Codex launcher, and the explicit
local session stop / end-shift / unexpected-stop recovery lifecycle.

It is deliberately conservative: it never force-pushes, resets, auto-stashes,
deletes local changes, installs agents/tools, edits GitHub settings, or creates
Docker secrets/containers. The central writer lease (`tools/zn_lease.py`) and
GitHub server-side controls remain separate requirements; end-shift delegates
lease release to that tool instead of duplicating lease state.

Exit codes: 0 success; 2 error/invalid input/validation/corrupt local state;
3 remote/network unavailable or clone/fetch failed; 4 local changes, diverged
history, or conflict; 5 stale checkout (behind origin/main, --check only or
end-shift refusal); 6 local shift operation lock busy.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

STATE_SCHEMA = "zeenet-shift-state-v1"
LOCK_SCHEMA = "zeenet-shift-lock-v1"
SESSION_SCHEMA = "zeenet-shift-session-v1"
LOCK_OPERATIONS = ("sync", "bootstrap", "stop", "end-shift", "recover")
SESSION_STOP_REASONS = ("normal", "unexpected_recovered")
STATE_REL_DIR = Path(".zeenet") / "local" / "shift"
DEFAULT_LOCK_TTL = 120
MIN_LOCK_TTL = 1
MAX_LOCK_TTL = 900

MIN_GIT = (2, 30, 0)
MIN_DOCKER = (24, 0, 0)
MIN_COMPOSE = (2, 20, 0)

AGENT_COMMANDS = {
    "claude": "claude",
    "codex": "codex",
    "opencode": "opencode",
}

EXIT_OK = 0
EXIT_ERROR = 2
EXIT_OFFLINE = 3
EXIT_CONFLICT = 4
EXIT_STALE = 5
EXIT_LOCK = 6

SHA_RE = re.compile(r"^[0-9a-f]{40}$")
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z$")
REMOTE_RE = re.compile(r"^[A-Za-z0-9._-]+$")
BRANCH_RE = re.compile(r"^[A-Za-z0-9._/-]+$")

REQUIRED_FILES = (
    "infra/compose.yaml",
    "infra/stack.sh",
    "infra/env/dev.env",
    "tools/zn_lease.py",
    "tools/zn_shift.py",
)


class ShiftFailure(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def parse_iso(value) -> float:
    if not isinstance(value, str) or not ISO_RE.fullmatch(value):
        raise ValueError("invalid ISO timestamp")
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc).timestamp()


def _reject_json_constant(value):
    raise ValueError("invalid JSON constant %s" % value)


def _strict_json_object(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError("duplicate JSON key")
        data[key] = value
    return data


def parse_json_strict(raw: str):
    return json.loads(
        raw,
        object_pairs_hook=_strict_json_object,
        parse_constant=_reject_json_constant,
    )


def base_env(extra=None) -> dict:
    env = {
        key: value
        for key, value in os.environ.items()
        if key
        not in {
            "GIT_DIR",
            "GIT_WORK_TREE",
            "GIT_INDEX_FILE",
            "GIT_OBJECT_DIRECTORY",
            "GIT_ALTERNATE_OBJECT_DIRECTORIES",
            "GIT_COMMON_DIR",
        }
    }
    env["GIT_TERMINAL_PROMPT"] = "0"
    if extra:
        env.update(extra)
    return env


def run_command(args, cwd=None, env=None, timeout=90, timeout_code=EXIT_ERROR, input_data=None):
    try:
        return subprocess.run(
            [str(arg) for arg in args],
            cwd=str(cwd) if cwd is not None else None,
            env=env,
            input=input_data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise ShiftFailure(EXIT_ERROR, "required command is not available: %s" % args[0]) from exc
    except subprocess.TimeoutExpired as exc:
        raise ShiftFailure(timeout_code, "command timed out: %s" % args[0]) from exc
    except OSError as exc:
        raise ShiftFailure(EXIT_ERROR, "cannot execute command: %s" % args[0]) from exc


def git_capture(repo, args, timeout=60, timeout_code=EXIT_ERROR):
    return run_command(
        ["git", "-C", str(repo)] + list(args),
        env=base_env(),
        timeout=timeout,
        timeout_code=timeout_code,
    )


def git_stdout(repo, args, timeout=60, timeout_code=EXIT_ERROR) -> str:
    proc = git_capture(repo, args, timeout=timeout, timeout_code=timeout_code)
    if proc.returncode != 0:
        raise ShiftFailure(EXIT_ERROR, "git %s failed" % args[0])
    return proc.stdout.decode("utf-8", "replace").strip()


def resolve_repo(repo_arg) -> Path:
    candidate = Path(repo_arg or os.getcwd())
    try:
        candidate = candidate.resolve()
    except OSError as exc:
        raise ShiftFailure(EXIT_ERROR, "repository path is unavailable") from exc
    if not candidate.exists() or not candidate.is_dir():
        raise ShiftFailure(EXIT_ERROR, "repository path is unavailable")
    proc = git_capture(candidate, ["rev-parse", "--show-toplevel"], timeout=15)
    if proc.returncode != 0:
        raise ShiftFailure(EXIT_ERROR, "not inside a Git work tree")
    root = proc.stdout.decode("utf-8", "replace").strip()
    if not root:
        raise ShiftFailure(EXIT_ERROR, "not inside a Git work tree")
    try:
        return Path(root).resolve()
    except OSError as exc:
        raise ShiftFailure(EXIT_ERROR, "repository root is unavailable") from exc


def git_rev(repo, rev):
    proc = git_capture(repo, ["rev-parse", "--verify", "--quiet", rev + "^{commit}"], timeout=15)
    if proc.returncode != 0:
        return None
    value = proc.stdout.decode("ascii", "replace").strip()
    if not SHA_RE.fullmatch(value):
        return None
    return value


def require_head(repo) -> str:
    head = git_rev(repo, "HEAD")
    if head is None:
        raise ShiftFailure(EXIT_ERROR, "repository has no valid HEAD commit")
    return head


def is_ancestor(repo, older: str, newer: str) -> bool:
    proc = git_capture(repo, ["merge-base", "--is-ancestor", older, newer], timeout=15)
    if proc.returncode == 0:
        return True
    if proc.returncode == 1:
        return False
    raise ShiftFailure(EXIT_ERROR, "cannot compare Git revisions")


def ahead_behind(repo, head: str, remote_sha: str):
    proc = git_capture(repo, ["rev-list", "--left-right", "--count", "%s...%s" % (head, remote_sha)], timeout=15)
    if proc.returncode != 0:
        raise ShiftFailure(EXIT_ERROR, "cannot count Git revision divergence")
    parts = proc.stdout.decode("ascii", "replace").strip().split()
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        raise ShiftFailure(EXIT_ERROR, "cannot count Git revision divergence")
    return int(parts[0]), int(parts[1])


def current_branch(repo):
    proc = git_capture(repo, ["symbolic-ref", "--quiet", "--short", "HEAD"], timeout=15)
    if proc.returncode != 0:
        return None
    value = proc.stdout.decode("utf-8", "replace").strip()
    return value or None


def in_progress_operation(repo) -> bool:
    for marker in ("MERGE_HEAD", "REBASE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply"):
        proc = git_capture(repo, ["rev-parse", "--git-path", marker], timeout=15)
        if proc.returncode == 0:
            candidate = proc.stdout.decode("utf-8", "replace").strip()
            if candidate:
                path = Path(candidate)
                if not path.is_absolute():
                    path = repo / path
                if path.exists():
                    return True
    return False


def check_repo_ready(repo, branch: str) -> None:
    if current_branch(repo) != branch:
        raise ShiftFailure(EXIT_CONFLICT, "current branch is not %s; checkout %s manually" % (branch, branch))
    if in_progress_operation(repo):
        raise ShiftFailure(EXIT_CONFLICT, "a Git merge/rebase/cherry-pick/revert is in progress; resolve it manually")
    proc = git_capture(repo, ["status", "--porcelain=v1", "--untracked-files=all"], timeout=30)
    if proc.returncode != 0:
        raise ShiftFailure(EXIT_ERROR, "cannot inspect local work tree")
    dirty = proc.stdout.decode("utf-8", "replace").strip()
    if dirty:
        raise ShiftFailure(
            EXIT_CONFLICT,
            "local changes are present; commit/move them manually (no automatic stash, reset, or deletion)",
        )


def validate_lock_ttl(ttl) -> int:
    if not isinstance(ttl, int) or isinstance(ttl, bool) or not (MIN_LOCK_TTL <= ttl <= MAX_LOCK_TTL):
        raise ShiftFailure(EXIT_ERROR, "lock TTL must be an integer between %d and %d seconds" % (MIN_LOCK_TTL, MAX_LOCK_TTL))
    return ttl


def validate_branch(branch: str) -> str:
    if not isinstance(branch, str) or not BRANCH_RE.fullmatch(branch) or branch.startswith("-"):
        raise ShiftFailure(EXIT_ERROR, "invalid branch name")
    return branch


def validate_remote(remote: str) -> str:
    if not isinstance(remote, str) or not REMOTE_RE.fullmatch(remote) or remote.startswith("-"):
        raise ShiftFailure(EXIT_ERROR, "invalid remote name")
    return remote


def state_dir_for(repo) -> Path:
    return Path(repo) / STATE_REL_DIR


def ensure_state_ignored(repo) -> Path:
    state_dir = state_dir_for(repo)
    for rel in (STATE_REL_DIR / "state.json", STATE_REL_DIR / "lock.json", STATE_REL_DIR / "session.json"):
        proc = git_capture(repo, ["check-ignore", "-q", "--", rel.as_posix()], timeout=15)
        if proc.returncode != 0:
            raise ShiftFailure(EXIT_ERROR, "local shift state path is not ignored by Git: %s" % rel.as_posix())
    return state_dir


def ensure_state_dir(state_dir: Path) -> None:
    try:
        state_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(state_dir, 0o700)
        except OSError:
            pass
    except OSError as exc:
        raise ShiftFailure(EXIT_ERROR, "cannot create local shift state directory") from exc


def validate_state(data) -> dict:
    expected = {"schema", "branch", "remote", "sha", "synced_at"}
    if not isinstance(data, dict) or set(data) != expected:
        raise ShiftFailure(EXIT_ERROR, "local shift state is corrupt or incomplete")
    if data.get("schema") != STATE_SCHEMA:
        raise ShiftFailure(EXIT_ERROR, "local shift state schema is invalid")
    branch = data.get("branch")
    remote = data.get("remote")
    sha = data.get("sha")
    if not isinstance(branch, str) or not BRANCH_RE.fullmatch(branch):
        raise ShiftFailure(EXIT_ERROR, "local shift state branch is invalid")
    if not isinstance(remote, str) or not REMOTE_RE.fullmatch(remote):
        raise ShiftFailure(EXIT_ERROR, "local shift state remote is invalid")
    if not isinstance(sha, str) or not SHA_RE.fullmatch(sha):
        raise ShiftFailure(EXIT_ERROR, "local shift state SHA is invalid")
    try:
        parse_iso(data.get("synced_at"))
    except ValueError as exc:
        raise ShiftFailure(EXIT_ERROR, "local shift state timestamp is invalid") from exc
    return data


def read_state(state_dir: Path):
    path = state_dir / "state.json"
    if not path.exists():
        return None
    try:
        raw_bytes = path.read_bytes()
        raw = raw_bytes.decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ShiftFailure(EXIT_ERROR, "local shift state is unreadable") from exc
    if raw.startswith("\ufeff") or "\r" in raw:
        raise ShiftFailure(EXIT_ERROR, "local shift state is malformed")
    try:
        data = parse_json_strict(raw)
    except (ValueError, json.JSONDecodeError) as exc:
        raise ShiftFailure(EXIT_ERROR, "local shift state is malformed") from exc
    return validate_state(data)


def write_state(repo, remote: str, branch: str, sha: str) -> None:
    state_dir = ensure_state_ignored(repo)
    ensure_state_dir(state_dir)
    data = {
        "schema": STATE_SCHEMA,
        "branch": branch,
        "remote": remote,
        "sha": sha,
        "synced_at": utc_now_iso(),
    }
    payload = (json.dumps(data, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("utf-8")
    path = state_dir / "state.json"
    tmp = state_dir / (".state.json.tmp-%s" % uuid.uuid4().hex)
    try:
        tmp.write_bytes(payload)
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(str(tmp), str(path))
    except OSError as exc:
        raise ShiftFailure(EXIT_ERROR, "cannot write local shift state") from exc
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def validate_session(data) -> dict:
    expected = {
        "schema",
        "session_id",
        "branch",
        "state",
        "started_at",
        "updated_at",
        "stopped_at",
        "stop_reason",
    }
    if not isinstance(data, dict) or set(data) != expected:
        raise ShiftFailure(EXIT_ERROR, "local shift session is corrupt or incomplete")
    if data.get("schema") != SESSION_SCHEMA:
        raise ShiftFailure(EXIT_ERROR, "local shift session schema is invalid")
    session_id = data.get("session_id")
    if not isinstance(session_id, str) or not UUID_RE.fullmatch(session_id):
        raise ShiftFailure(EXIT_ERROR, "local shift session id is invalid")
    branch = data.get("branch")
    if not isinstance(branch, str) or not BRANCH_RE.fullmatch(branch):
        raise ShiftFailure(EXIT_ERROR, "local shift session branch is invalid")
    state = data.get("state")
    if state not in ("active", "stopped"):
        raise ShiftFailure(EXIT_ERROR, "local shift session state is invalid")
    try:
        started = parse_iso(data.get("started_at"))
        updated = parse_iso(data.get("updated_at"))
    except ValueError as exc:
        raise ShiftFailure(EXIT_ERROR, "local shift session timestamp is invalid") from exc
    if updated < started - 1e-6:
        raise ShiftFailure(EXIT_ERROR, "local shift session timestamps are inconsistent")
    stopped_at = data.get("stopped_at")
    reason = data.get("stop_reason")
    if state == "active":
        if stopped_at is not None or reason is not None:
            raise ShiftFailure(EXIT_ERROR, "active local shift session has stop metadata")
    else:
        try:
            stopped = parse_iso(stopped_at)
        except ValueError as exc:
            raise ShiftFailure(EXIT_ERROR, "local shift session stop timestamp is invalid") from exc
        if stopped < started - 1e-6:
            raise ShiftFailure(EXIT_ERROR, "local shift session stop timestamp precedes start")
        if reason not in SESSION_STOP_REASONS:
            raise ShiftFailure(EXIT_ERROR, "local shift session stop reason is invalid")
    return data


def read_session(state_dir: Path):
    path = state_dir / "session.json"
    if not path.exists():
        return None
    try:
        raw_bytes = path.read_bytes()
        raw = raw_bytes.decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ShiftFailure(EXIT_ERROR, "local shift session is unreadable") from exc
    if raw.startswith("\ufeff") or "\r" in raw:
        raise ShiftFailure(EXIT_ERROR, "local shift session is malformed")
    try:
        data = parse_json_strict(raw)
    except (ValueError, json.JSONDecodeError) as exc:
        raise ShiftFailure(EXIT_ERROR, "local shift session is malformed") from exc
    return validate_session(data)


def write_session(state_dir: Path, data: dict) -> None:
    validate_session(data)
    payload = (json.dumps(data, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("utf-8")
    path = state_dir / "session.json"
    tmp = state_dir / (".session.json.tmp-%s" % uuid.uuid4().hex)
    try:
        tmp.write_bytes(payload)
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(str(tmp), str(path))
    except OSError as exc:
        raise ShiftFailure(EXIT_ERROR, "cannot write local shift session") from exc
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def write_active_session(repo, branch: str) -> dict:
    state_dir = ensure_state_ignored(repo)
    ensure_state_dir(state_dir)
    existing = read_session(state_dir)
    now = utc_now_iso()
    if existing is not None and existing["state"] == "active":
        if existing["branch"] != branch:
            raise ShiftFailure(EXIT_ERROR, "local shift session branch does not match the active branch")
        data = dict(existing)
        data["updated_at"] = now
    else:
        data = {
            "schema": SESSION_SCHEMA,
            "session_id": str(uuid.uuid4()),
            "branch": branch,
            "state": "active",
            "started_at": now,
            "updated_at": now,
            "stopped_at": None,
            "stop_reason": None,
        }
    write_session(state_dir, data)
    return data


def mark_session_stopped(state_dir: Path, branch: str, reason: str) -> tuple:
    existing = read_session(state_dir)
    if existing is None:
        return None, "none"
    if existing["branch"] != branch:
        raise ShiftFailure(EXIT_ERROR, "local shift session branch does not match the requested branch")
    if existing["state"] == "stopped":
        return existing, "already_stopped"
    now = utc_now_iso()
    data = dict(existing)
    data["state"] = "stopped"
    data["updated_at"] = now
    data["stopped_at"] = now
    data["stop_reason"] = reason
    write_session(state_dir, data)
    return data, "stopped"


def worktree_lines(repo) -> list:
    proc = git_capture(repo, ["status", "--porcelain=v1", "--untracked-files=all"], timeout=30)
    if proc.returncode != 0:
        raise ShiftFailure(EXIT_ERROR, "cannot inspect local work tree")
    text = proc.stdout.decode("utf-8", "replace")
    return [line for line in text.splitlines() if line.strip()]


def validate_lock(data) -> dict:
    expected = {"schema", "lock_id", "operation", "pid", "acquired_at", "expires_at", "ttl_seconds"}
    if not isinstance(data, dict) or set(data) != expected:
        raise ShiftFailure(EXIT_ERROR, "local shift lock is corrupt or incomplete")
    if data.get("schema") != LOCK_SCHEMA:
        raise ShiftFailure(EXIT_ERROR, "local shift lock schema is invalid")
    if not isinstance(data.get("lock_id"), str) or not UUID_RE.fullmatch(data["lock_id"]):
        raise ShiftFailure(EXIT_ERROR, "local shift lock id is invalid")
    if data.get("operation") not in LOCK_OPERATIONS:
        raise ShiftFailure(EXIT_ERROR, "local shift lock operation is invalid")
    if not isinstance(data.get("pid"), int) or isinstance(data.get("pid"), bool) or data["pid"] <= 0:
        raise ShiftFailure(EXIT_ERROR, "local shift lock pid is invalid")
    ttl = data.get("ttl_seconds")
    if not isinstance(ttl, int) or isinstance(ttl, bool) or not (MIN_LOCK_TTL <= ttl <= MAX_LOCK_TTL):
        raise ShiftFailure(EXIT_ERROR, "local shift lock TTL is invalid")
    acquired = data.get("acquired_at")
    expires = data.get("expires_at")
    if (
        not isinstance(acquired, (int, float))
        or isinstance(acquired, bool)
        or not isinstance(expires, (int, float))
        or isinstance(expires, bool)
        or not math.isfinite(float(acquired))
        or not math.isfinite(float(expires))
        or acquired <= 0
        or abs((float(expires) - float(acquired)) - float(ttl)) > 1e-6
    ):
        raise ShiftFailure(EXIT_ERROR, "local shift lock timestamps are invalid")
    return data


def read_lock(path: Path):
    if not path.exists():
        return None
    try:
        raw = path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ShiftFailure(EXIT_ERROR, "local shift lock is unreadable") from exc
    if raw.startswith("\ufeff") or "\r" in raw:
        raise ShiftFailure(EXIT_ERROR, "local shift lock is malformed")
    try:
        data = parse_json_strict(raw)
    except (ValueError, json.JSONDecodeError) as exc:
        raise ShiftFailure(EXIT_ERROR, "local shift lock is malformed") from exc
    return validate_lock(data)


def create_exclusive_file(path: Path, payload: bytes) -> bool:
    tmp = path.with_name(".%s.tmp-%s" % (path.name, uuid.uuid4().hex))
    try:
        tmp.write_bytes(payload)
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        try:
            os.link(str(tmp), str(path))
            return True
        except FileExistsError:
            return False
        except OSError:
            try:
                fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                return False
            with os.fdopen(fd, "wb") as handle:
                handle.write(payload)
            return True
    except OSError as exc:
        raise ShiftFailure(EXIT_ERROR, "cannot write local shift lock") from exc
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def open_recovery_guard(path: Path):
    """OS-level non-blocking exclusive lock; released automatically on crash."""
    try:
        fd = os.open(str(path), os.O_CREAT | os.O_RDWR, 0o600)
    except OSError as exc:
        raise ShiftFailure(EXIT_ERROR, "cannot open local shift recovery guard") from exc
    locked = False
    try:
        if os.name == "nt":
            import msvcrt

            if os.fstat(fd).st_size == 0:
                os.write(fd, b"\0")
            os.lseek(fd, 0, os.SEEK_SET)
            try:
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                locked = True
            except OSError:
                pass
        else:
            import fcntl

            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked = True
            except OSError:
                pass
    except OSError as exc:
        try:
            os.close(fd)
        except OSError:
            pass
        raise ShiftFailure(EXIT_ERROR, "cannot guard local shift lock recovery") from exc
    if not locked:
        try:
            os.close(fd)
        except OSError:
            pass
        return None
    return fd


def close_recovery_guard(fd) -> None:
    try:
        if os.name == "nt":
            import msvcrt

            try:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
        else:
            import fcntl

            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass
    finally:
        try:
            os.close(fd)
        except OSError:
            pass


class ShiftLock:
    """Short-lived local operation lock; it does not grant writer authority."""

    def __init__(self, repo, operation: str, ttl: int):
        if operation not in LOCK_OPERATIONS:
            raise ShiftFailure(EXIT_ERROR, "invalid local shift lock operation")
        self.repo = Path(repo)
        self.operation = operation
        self.ttl = validate_lock_ttl(ttl)
        self.state_dir = None
        self.path = None
        self.lock_id = None
        self.recovered = False
        self.held = False

    def __enter__(self):
        self.state_dir = ensure_state_ignored(self.repo)
        ensure_state_dir(self.state_dir)
        self.path = self.state_dir / "lock.json"
        guard_path = self.state_dir / ".lock.guard"
        self.lock_id = str(uuid.uuid4())
        for attempt in range(8):
            now = time.time()
            payload = (
                json.dumps(
                    {
                        "schema": LOCK_SCHEMA,
                        "lock_id": self.lock_id,
                        "operation": self.operation,
                        "pid": os.getpid(),
                        "acquired_at": now,
                        "expires_at": now + self.ttl,
                        "ttl_seconds": self.ttl,
                    },
                    ensure_ascii=True,
                    indent=2,
                    sort_keys=True,
                )
                + "\n"
            ).encode("utf-8")
            if create_exclusive_file(self.path, payload):
                self.held = True
                return self
            existing = read_lock(self.path)
            if existing is None:
                continue
            if now < float(existing["expires_at"]):
                raise ShiftFailure(
                    EXIT_LOCK,
                    "local shift operation lock is held by another %s process" % existing["operation"],
                )
            # Only one process may remove an expired lock; normal creation does
            # not take this guard, so a fresh replacement can never be deleted
            # by a slower reaper. The OS releases the guard if a process crashes.
            guard_fd = open_recovery_guard(guard_path)
            if guard_fd is None:
                if attempt < 7:
                    time.sleep(0.02)
                continue
            try:
                current = read_lock(self.path)
                if current is not None and float(current["expires_at"]) <= time.time():
                    try:
                        self.path.unlink()
                    except FileNotFoundError:
                        pass
                    except OSError as exc:
                        raise ShiftFailure(EXIT_ERROR, "cannot remove expired local shift lock") from exc
                    self.recovered = True
            finally:
                close_recovery_guard(guard_fd)
        raise ShiftFailure(EXIT_LOCK, "local shift operation lock is busy")

    def __exit__(self, exc_type, exc, tb):
        if not self.held or self.path is None:
            return False
        try:
            current = read_lock(self.path)
        except ShiftFailure:
            current = None
        if current is not None and current.get("lock_id") == self.lock_id:
            try:
                self.path.unlink()
            except FileNotFoundError:
                pass
            except OSError as err:
                if exc_type is None:
                    raise ShiftFailure(EXIT_ERROR, "cannot remove local shift lock") from err
        self.held = False
        return False


def fetch_remote_main(repo, remote: str, branch: str) -> str:
    proc = git_capture(
        repo,
        ["fetch", "--no-tags", "--quiet", remote, branch],
        timeout=60,
        timeout_code=EXIT_OFFLINE,
    )
    if proc.returncode != 0:
        raise ShiftFailure(EXIT_OFFLINE, "cannot fetch %s/%s: remote unavailable or fetch failed" % (remote, branch))
    tracking = "refs/remotes/%s/%s" % (remote, branch)
    remote_sha = git_rev(repo, tracking)
    if remote_sha is None:
        remote_sha = git_rev(repo, "FETCH_HEAD")
    if remote_sha is None:
        raise ShiftFailure(EXIT_OFFLINE, "remote %s/%s was not fetched" % (remote, branch))
    return remote_sha


def classify_sync(repo, head: str, remote_sha: str) -> dict:
    if head == remote_sha:
        return {"state": "fresh", "ahead": 0, "behind": 0}
    if is_ancestor(repo, head, remote_sha):
        behind = ahead_behind(repo, head, remote_sha)[1]
        return {"state": "stale", "ahead": 0, "behind": behind}
    if is_ancestor(repo, remote_sha, head):
        ahead = ahead_behind(repo, head, remote_sha)[0]
        return {"state": "ahead", "ahead": ahead, "behind": 0}
    ahead, behind = ahead_behind(repo, head, remote_sha)
    return {"state": "diverged", "ahead": ahead, "behind": behind}


def sync_check(repo, remote: str, branch: str) -> tuple:
    check_repo_ready(repo, branch)
    remote_sha = fetch_remote_main(repo, remote, branch)
    head = require_head(repo)
    relation = classify_sync(repo, head, remote_sha)
    data = {
        "sync_check": relation["state"],
        "head": head,
        "origin_main": remote_sha,
        "ahead": relation["ahead"],
        "behind": relation["behind"],
    }
    if relation["state"] == "fresh":
        return EXIT_OK, data
    if relation["state"] == "stale":
        return EXIT_STALE, data
    return EXIT_CONFLICT, data


def sync_local(repo, remote: str, branch: str, lock_ttl: int, operation: str = "sync") -> dict:
    check_repo_ready(repo, branch)
    with ShiftLock(repo, operation, lock_ttl) as lock:
        check_repo_ready(repo, branch)
        remote_sha = fetch_remote_main(repo, remote, branch)
        head = require_head(repo)
        relation = classify_sync(repo, head, remote_sha)
        if relation["state"] in ("ahead", "diverged"):
            raise ShiftFailure(
                EXIT_CONFLICT,
                "local and %s/%s have diverged or local commits are unpushed; no automatic merge, rebase, stash, reset, or force-push was performed"
                % (remote, branch),
            )
        if relation["state"] == "fresh":
            write_state(repo, remote, branch, remote_sha)
            write_active_session(repo, branch)
            return {
                "sync": "up-to-date",
                "head": remote_sha,
                "origin_main": remote_sha,
                "lock_recovered": "yes" if lock.recovered else "no",
            }
        proc = git_capture(repo, ["merge", "--ff-only", remote_sha], timeout=60)
        if proc.returncode != 0:
            raise ShiftFailure(
                EXIT_CONFLICT,
                "fast-forward update failed; no automatic merge, reset, stash, or deletion was performed",
            )
        new_head = require_head(repo)
        if new_head != remote_sha:
            raise ShiftFailure(EXIT_ERROR, "fast-forward update did not reach fetched origin/main")
        write_state(repo, remote, branch, remote_sha)
        write_active_session(repo, branch)
        return {
            "sync": "fast-forwarded",
            "head": new_head,
            "origin_main": remote_sha,
            "lock_recovered": "yes" if lock.recovered else "no",
        }


def parse_version(value: str, label: str):
    match = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", value or "")
    if not match:
        raise ShiftFailure(EXIT_ERROR, "%s version is unreadable" % label)
    return tuple(int(part or 0) for part in match.groups())


def version_text(parts) -> str:
    return ".".join(str(part) for part in parts)


def find_bash(repo) -> str:
    candidates = []
    explicit = os.environ.get("ZN_BASH")
    if explicit:
        candidates.append(explicit)
    discovered = shutil.which("bash")
    if discovered:
        candidates.append(discovered)
    if os.name == "nt":
        program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
        for rel in ("Git/bin/bash.exe", "Git/usr/bin/bash.exe"):
            candidate = Path(program_files) / rel
            if candidate.exists():
                candidates.append(str(candidate))
    target = repo / "infra" / "stack.sh"
    seen = set()
    for candidate in candidates:
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        try:
            probe = subprocess.run(
                [candidate, "-c", 'test -f "$1"', "_", str(target)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if probe.returncode == 0:
            return candidate
    raise ShiftFailure(EXIT_ERROR, "bash cannot access the repository scripts; run from Git Bash")


def validate_repo(repo) -> dict:
    repo = Path(repo)
    for rel in REQUIRED_FILES:
        if not (repo / rel).is_file():
            raise ShiftFailure(EXIT_ERROR, "repository is missing required file: %s" % rel)

    git_proc = run_command(["git", "--version"], env=base_env(), timeout=15)
    if git_proc.returncode != 0:
        raise ShiftFailure(EXIT_ERROR, "git version check failed")
    git_version = parse_version(git_proc.stdout.decode("utf-8", "replace"), "git")
    if git_version < MIN_GIT:
        raise ShiftFailure(EXIT_ERROR, "git %s or newer is required" % version_text(MIN_GIT))

    python_version = tuple(sys.version_info[:3])
    if python_version < (3, 8, 0):
        raise ShiftFailure(EXIT_ERROR, "Python 3.8 or newer is required")

    docker_proc = run_command(
        ["docker", "version", "--format", "{{.Client.Version}}|{{.Server.Version}}"],
        env=base_env(),
        timeout=30,
    )
    if docker_proc.returncode != 0:
        raise ShiftFailure(EXIT_ERROR, "Docker engine is unavailable or returned an error")
    docker_text = docker_proc.stdout.decode("utf-8", "replace").strip()
    docker_parts = docker_text.split("|")
    if len(docker_parts) != 2:
        raise ShiftFailure(EXIT_ERROR, "Docker version output is unreadable")
    docker_client = parse_version(docker_parts[0], "Docker client")
    docker_server = parse_version(docker_parts[1], "Docker server")
    if docker_client < MIN_DOCKER or docker_server < MIN_DOCKER:
        raise ShiftFailure(EXIT_ERROR, "Docker Engine %s or newer is required" % version_text(MIN_DOCKER))

    compose_proc = run_command(
        ["docker", "compose", "version", "--short"],
        env=base_env(),
        timeout=30,
    )
    if compose_proc.returncode != 0:
        raise ShiftFailure(EXIT_ERROR, "Docker Compose is unavailable")
    compose_version = parse_version(compose_proc.stdout.decode("utf-8", "replace"), "Docker Compose")
    if compose_version < MIN_COMPOSE:
        raise ShiftFailure(EXIT_ERROR, "Docker Compose %s or newer is required" % version_text(MIN_COMPOSE))

    platform_proc = run_command(
        ["docker", "info", "--format", "{{.OSType}}/{{.Architecture}}"],
        env=base_env(),
        timeout=30,
    )
    if platform_proc.returncode != 0:
        raise ShiftFailure(EXIT_ERROR, "Docker daemon information is unavailable")
    platform = platform_proc.stdout.decode("utf-8", "replace").strip()
    if not platform.startswith("linux/") or len(platform) <= len("linux/"):
        raise ShiftFailure(EXIT_ERROR, "Docker must be running Linux containers")

    bash = find_bash(repo)
    compose_proc = run_command(
        [bash, str(repo / "infra" / "stack.sh"), "--env", "dev", "config", "--quiet"],
        cwd=repo,
        env=base_env(),
        timeout=60,
    )
    if compose_proc.returncode != 0:
        raise ShiftFailure(EXIT_ERROR, "Docker Compose config validation failed")

    agents = ",".join(
        "%s:%s" % (name, "yes" if shutil.which(binary) else "no")
        for name, binary in AGENT_COMMANDS.items()
    )
    return {
        "validate": "PASS",
        "git": version_text(git_version),
        "python": version_text(python_version),
        "docker": "%s/%s" % (version_text(docker_client), version_text(docker_server)),
        "compose": version_text(compose_version),
        "platform": platform,
        "compose_config": "ok",
        "agents": agents,
    }


def emit(parts: dict) -> None:
    print(" ".join("%s=%s" % (key, value) for key, value in parts.items()))


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="ZeeNet V5 P0-06/P0-07 team bootstrap, shift sync, validation, and shared agent launcher."
    )
    parser.add_argument("--repo-dir", help="Repository directory (default: current directory)")
    parser.add_argument("--remote", default="origin", help="Git remote name (default: origin)")
    parser.add_argument("--branch", default="main", help="Shared branch name (default: main)")
    parser.add_argument(
        "--lock-ttl",
        type=int,
        default=DEFAULT_LOCK_TTL,
        help="Local shift operation lock TTL in seconds (%d-%d)" % (MIN_LOCK_TTL, MAX_LOCK_TTL),
    )
    sub = parser.add_subparsers(dest="command", required=True)
    boot = sub.add_parser("bootstrap", help="Clone/sync a new member checkout and validate the environment")
    boot.add_argument("--clone-url", help="Git URL/path to clone when setting up a new member checkout")
    boot.add_argument("--dest", help="Destination directory for --clone-url (must be absent or empty)")
    sync = sub.add_parser("sync", help="Start-of-shift fast-forward sync with origin/main")
    sync.add_argument("--check", action="store_true", help="Read-only freshness check; exit 5 when behind")
    sub.add_parser("stop", help="Stop the local shift session; preserve files and leave the writer lease untouched")
    sub.add_parser(
        "end-shift",
        help="Require a clean checkout equal to origin/main, release the writer lease, and stop the local session",
    )
    sub.add_parser("recover", help="Recover an expired local shift lock/session after an unexpected stop without touching files")
    sub.add_parser("validate", help="Validate tool versions, Docker, Compose config, and agent availability")
    status = sub.add_parser("status", help="Read-only local shift state and cached origin/main status")
    status.set_defaults()
    launch = sub.add_parser("launch", help="Shared launcher for opencode, claude, or codex")
    launch.add_argument("agent", choices=sorted(AGENT_COMMANDS))
    launch.add_argument("agent_args", nargs=argparse.REMAINDER)
    return parser


def cmd_bootstrap(args, remote: str, branch: str, lock_ttl: int) -> int:
    if bool(args.clone_url) != bool(args.dest):
        raise ShiftFailure(EXIT_ERROR, "--clone-url and --dest must be provided together")
    if args.clone_url:
        if args.clone_url.startswith("-"):
            raise ShiftFailure(EXIT_ERROR, "--clone-url is invalid")
        dest = Path(args.dest)
        try:
            dest = dest.resolve()
        except OSError as exc:
            raise ShiftFailure(EXIT_ERROR, "bootstrap destination is unavailable") from exc
        if dest.exists():
            if not dest.is_dir():
                raise ShiftFailure(EXIT_ERROR, "bootstrap destination exists and is not a directory")
            try:
                non_empty = any(dest.iterdir())
            except OSError as exc:
                raise ShiftFailure(EXIT_ERROR, "bootstrap destination is unreadable") from exc
            if non_empty:
                raise ShiftFailure(
                    EXIT_ERROR,
                    "bootstrap destination is not empty; refusing to overwrite or delete it",
                )
        clone = run_command(
            [
                "git",
                "clone",
                "--quiet",
                "--origin",
                "origin",
                "--branch",
                branch,
                "--single-branch",
                "--no-tags",
                "--",
                args.clone_url,
                str(dest),
            ],
            env=base_env(),
            timeout=120,
            timeout_code=EXIT_OFFLINE,
        )
        if clone.returncode != 0:
            raise ShiftFailure(
                EXIT_OFFLINE,
                "clone failed or remote is unavailable; destination was not automatically deleted",
            )
        repo = resolve_repo(dest)
    else:
        repo = resolve_repo(args.repo_dir)
    sync_data = sync_local(repo, remote, branch, lock_ttl, operation="bootstrap")
    validate_data = validate_repo(repo)
    parts = {
        "bootstrap": "PASS",
        "sync": sync_data["sync"],
        "head": sync_data["head"],
        "lock_recovered": sync_data["lock_recovered"],
        "validate": "PASS",
        "git": validate_data["git"],
        "python": validate_data["python"],
        "docker": validate_data["docker"],
        "compose": validate_data["compose"],
        "platform": validate_data["platform"],
        "compose_config": validate_data["compose_config"],
        "agents": validate_data["agents"],
    }
    emit(parts)
    return EXIT_OK


def cmd_status(args, remote: str, branch: str) -> int:
    repo = resolve_repo(args.repo_dir)
    head = require_head(repo)
    tracked = git_rev(repo, "refs/remotes/%s/%s" % (remote, branch))
    state = read_state(state_dir_for(repo))
    session = read_session(state_dir_for(repo))
    changes = worktree_lines(repo)
    last_synced = state["sha"] if state else "none"
    session_state = "not_started" if state is None else ("aligned" if state["sha"] == head else "local_change")
    emit(
        {
            "status": "ok",
            "head": head,
            "tracked_main": tracked or "none",
            "last_synced": last_synced,
            "session_state": session_state,
            "session": session["state"] if session else "none",
            "worktree": "dirty" if changes else "clean",
            "changed_files": len(changes),
        }
    )
    return EXIT_OK


def cmd_stop(args, remote: str, branch: str, lock_ttl: int) -> int:
    del remote
    repo = resolve_repo(args.repo_dir)
    with ShiftLock(repo, "stop", lock_ttl) as lock:
        if current_branch(repo) != branch:
            raise ShiftFailure(EXIT_CONFLICT, "current branch is not %s; checkout %s manually" % (branch, branch))
        if in_progress_operation(repo):
            raise ShiftFailure(EXIT_CONFLICT, "a Git merge/rebase/cherry-pick/revert is in progress; resolve it manually")
        changes = worktree_lines(repo)
        _, outcome = mark_session_stopped(state_dir_for(repo), branch, "normal")
        emit(
            {
                "stop": "PASS",
                "session": outcome,
                "unpublished": "yes" if changes else "no",
                "changed_files": len(changes),
                "preserved": "yes",
                "lock_recovered": "yes" if lock.recovered else "no",
            }
        )
    return EXIT_OK


def cmd_end_shift(args, remote: str, branch: str, lock_ttl: int) -> int:
    repo = resolve_repo(args.repo_dir)
    with ShiftLock(repo, "end-shift", lock_ttl) as lock:
        if current_branch(repo) != branch:
            raise ShiftFailure(EXIT_CONFLICT, "current branch is not %s; checkout %s manually" % (branch, branch))
        if in_progress_operation(repo):
            raise ShiftFailure(EXIT_CONFLICT, "a Git merge/rebase/cherry-pick/revert is in progress; resolve it manually")
        changes = worktree_lines(repo)
        if changes:
            raise ShiftFailure(
                EXIT_CONFLICT,
                "unpublished local changes are present; commit or move them manually (no automatic stash, reset, or deletion); writer lease and session were not released",
            )
        remote_sha = fetch_remote_main(repo, remote, branch)
        head = require_head(repo)
        relation = classify_sync(repo, head, remote_sha)
        if relation["state"] == "stale":
            raise ShiftFailure(
                EXIT_STALE,
                "local checkout is behind origin/main; sync before ending shift; writer lease and session were not released",
            )
        if relation["state"] != "fresh":
            raise ShiftFailure(
                EXIT_CONFLICT,
                "local commits are unpushed or history has diverged; publish or move them manually (no force-push, stash, reset, or deletion); writer lease and session were not released",
            )
        lease_released = "none"
        lease_session = repo / ".zeenet" / "local" / "lease" / "session.json"
        if lease_session.exists():
            lease_tool = Path(__file__).resolve().parent / "zn_lease.py"
            proc = run_command(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    "-B",
                    str(lease_tool),
                    "--repo",
                    str(repo),
                    "--remote",
                    remote,
                    "release",
                ],
                env=base_env(),
                timeout=120,
            )
            if proc.returncode != 0:
                detail = " ".join(
                    (
                        proc.stdout.decode("utf-8", "replace")
                        + " "
                        + proc.stderr.decode("utf-8", "replace")
                    ).strip().split()
                )
                code = EXIT_CONFLICT if proc.returncode in (4, 7) else EXIT_ERROR
                raise ShiftFailure(
                    code,
                    "writer lease release failed (exit %d): %s; local session was not stopped"
                    % (proc.returncode, detail or "no detail"),
                )
            lease_stdout = proc.stdout.decode("utf-8", "replace")
            lease_released = "already_released" if "already_released=yes" in lease_stdout else "released"
        state_dir = state_dir_for(repo)
        session = read_session(state_dir)
        if session is None:
            session_out = "none"
        elif session["state"] == "stopped":
            session_out = "already_stopped"
        else:
            mark_session_stopped(state_dir, branch, "normal")
            session_out = "stopped"
        emit(
            {
                "end_shift": "PASS",
                "head": head,
                "origin_main": remote_sha,
                "worktree": "clean",
                "session": session_out,
                "lease_released": lease_released,
                "lock_recovered": "yes" if lock.recovered else "no",
            }
        )
    return EXIT_OK


def cmd_recover(args, remote: str, branch: str, lock_ttl: int) -> int:
    del remote
    repo = resolve_repo(args.repo_dir)
    with ShiftLock(repo, "recover", lock_ttl) as lock:
        if current_branch(repo) != branch:
            raise ShiftFailure(EXIT_CONFLICT, "current branch is not %s; checkout %s manually" % (branch, branch))
        if in_progress_operation(repo):
            raise ShiftFailure(EXIT_CONFLICT, "a Git merge/rebase/cherry-pick/revert is in progress; resolve it manually")
        changes = worktree_lines(repo)
        session, outcome = mark_session_stopped(state_dir_for(repo), branch, "unexpected_recovered")
        session_recovered = "yes" if outcome == "stopped" else "no"
        emit(
            {
                "recover": "PASS",
                "lock_recovered": "yes" if lock.recovered else "no",
                "session_recovered": session_recovered,
                "session": outcome if session is not None else "none",
                "unpublished": "yes" if changes else "no",
                "changed_files": len(changes),
                "preserved": "yes",
            }
        )
    return EXIT_OK


def cmd_launch(args, repo) -> int:
    binary = AGENT_COMMANDS[args.agent]
    executable = shutil.which(binary)
    if not executable:
        raise ShiftFailure(EXIT_ERROR, "agent command is not available: %s" % binary)
    forwarded = list(args.agent_args)
    if forwarded and forwarded[0] == "--":
        forwarded = forwarded[1:]
    try:
        proc = subprocess.run(
            [executable] + forwarded,
            cwd=str(repo),
            env=base_env(),
            check=False,
        )
    except OSError as exc:
        raise ShiftFailure(EXIT_ERROR, "cannot start agent command: %s" % binary) from exc
    if proc.returncode < 0:
        return EXIT_ERROR
    return proc.returncode


def main(argv=None) -> int:
    parser = make_parser()
    args = parser.parse_args(argv)
    try:
        remote = validate_remote(args.remote)
        branch = validate_branch(args.branch)
        if args.command == "bootstrap":
            ttl = validate_lock_ttl(args.lock_ttl)
            return cmd_bootstrap(args, remote, branch, ttl)
        if args.command == "sync":
            if args.check:
                code, data = sync_check(resolve_repo(args.repo_dir), remote, branch)
                emit(data)
                return code
            ttl = validate_lock_ttl(args.lock_ttl)
            data = sync_local(resolve_repo(args.repo_dir), remote, branch, ttl, operation="sync")
            emit(data)
            return EXIT_OK
        if args.command == "stop":
            ttl = validate_lock_ttl(args.lock_ttl)
            return cmd_stop(args, remote, branch, ttl)
        if args.command == "end-shift":
            ttl = validate_lock_ttl(args.lock_ttl)
            return cmd_end_shift(args, remote, branch, ttl)
        if args.command == "recover":
            ttl = validate_lock_ttl(args.lock_ttl)
            return cmd_recover(args, remote, branch, ttl)
        if args.command == "validate":
            repo = resolve_repo(args.repo_dir)
            emit(validate_repo(repo))
            return EXIT_OK
        if args.command == "status":
            return cmd_status(args, remote, branch)
        if args.command == "launch":
            repo = resolve_repo(args.repo_dir)
            return cmd_launch(args, repo)
        raise ShiftFailure(EXIT_ERROR, "unknown command")
    except ShiftFailure as exc:
        print("ERROR[%d]: %s" % (exc.code, exc.message), file=sys.stderr)
        return exc.code


if __name__ == "__main__":
    sys.exit(main())
