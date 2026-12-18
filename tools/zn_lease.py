#!/usr/bin/env python3
"""ZeeNet V5 P0-05 writer-lease CLI.

Agent-agnostic, standard-library-only writer lease stored on the shared remote
branch `zeenet/lease` as `lease.json`. It uses Git ref updates as an atomic
compare-and-swap, binds renew/release/guard to the acquiring working copy's
ignored local session, records expiry and recovery metadata, and blocks stale
publication when `origin/main` has moved since the lease base.

Exit codes: 0 success; 2 error/invalid input/corrupt lease; 3 no lease;
4 conflict (active lease or lost race); 5 expired; 6 stale base; 7 session or
holder mismatch. This is a cooperative client-side control; it does not replace
GitHub server-side push restrictions.

The lease branch is public repository data: use GitHub-login-style owner handles
and public-safe recovery reasons only. `lease.json` never contains secrets,
personal paths, or personal email addresses; lease commits use the fixed
non-personal identity `ZeeNet Lease <lease@zeenet.invalid>`. Python 3.8+ is
required.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import uuid
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "zeenet-lease-v1"
LEASE_BRANCH = "zeenet/lease"
LEASE_REF = "refs/heads/" + LEASE_BRANCH
MAIN_REF = "refs/heads/main"
LEASE_FILE = "lease.json"
DEFAULT_TTL = 900
MIN_TTL = 1
MAX_TTL = 86400
MAX_REASON = 160

EXIT_OK = 0
EXIT_ERROR = 2
EXIT_NO_LEASE = 3
EXIT_CONFLICT = 4
EXIT_EXPIRED = 5
EXIT_STALE = 6
EXIT_MISMATCH = 7

OWNER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,38}$")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


class LeaseFailure(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def now_ts() -> float:
    return time.time()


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


def iso_from_ts(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def ts_from_iso(value: str) -> float:
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError) as exc:
        raise LeaseFailure(EXIT_ERROR, "lease contains an invalid timestamp") from exc
    return parsed.timestamp()


def git_env() -> dict:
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
    env.update(
        {
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_AUTHOR_NAME": "ZeeNet Lease",
            "GIT_AUTHOR_EMAIL": "lease@zeenet.invalid",
            "GIT_COMMITTER_NAME": "ZeeNet Lease",
            "GIT_COMMITTER_EMAIL": "lease@zeenet.invalid",
        }
    )
    return env


def run_git(repo: Path, args: list, input_data=None):
    if isinstance(input_data, str):
        input_data = input_data.encode("utf-8")
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo)] + args,
            input=input_data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=git_env(),
            check=False,
        )
    except OSError as exc:
        raise LeaseFailure(EXIT_ERROR, "git executable is not available") from exc
    return proc


def git_text(repo: Path, args: list, input_data=None, check: bool = True) -> str:
    proc = run_git(repo, args, input_data=input_data)
    stdout = proc.stdout.decode("utf-8", "replace")
    stderr = proc.stderr.decode("utf-8", "replace")
    if check and proc.returncode != 0:
        detail = " ".join(stderr.strip().split())
        if not detail:
            detail = "exit code %s" % proc.returncode
        raise LeaseFailure(EXIT_ERROR, "git %s failed: %s" % (args[0], detail))
    return stdout.strip()


def resolve_repo(repo_arg) -> Path:
    candidate = Path(repo_arg or os.getcwd())
    try:
        candidate = candidate.resolve()
    except OSError as exc:
        raise LeaseFailure(EXIT_ERROR, "repository path is unavailable") from exc
    proc = run_git(candidate, ["rev-parse", "--show-toplevel"])
    if proc.returncode != 0:
        raise LeaseFailure(EXIT_ERROR, "not inside a Git work tree")
    root = proc.stdout.decode("utf-8", "replace").strip()
    if not root:
        raise LeaseFailure(EXIT_ERROR, "not inside a Git work tree")
    return Path(root)


def remote_head(repo: Path, remote: str, ref: str):
    proc = run_git(repo, ["ls-remote", "--heads", remote, ref])
    if proc.returncode != 0:
        detail = " ".join(proc.stderr.decode("utf-8", "replace").strip().split())
        raise LeaseFailure(EXIT_ERROR, "cannot read remote %s: %s" % (remote, detail or "git error"))
    for line in proc.stdout.decode("utf-8", "replace").splitlines():
        parts = line.split("\t")
        if len(parts) == 2 and parts[1] == ref and SHA_RE.fullmatch(parts[0]):
            return parts[0]
    return None


def validate_lease(lease) -> dict:
    if not isinstance(lease, dict):
        raise LeaseFailure(EXIT_ERROR, "lease branch content is invalid")
    required = {
        "schema",
        "lease_id",
        "owner",
        "device_id",
        "session_id",
        "branch",
        "base_sha",
        "state",
        "acquired_at",
        "heartbeat_at",
        "expires_at",
        "ttl_seconds",
        "released_at",
        "recovery",
    }
    if set(lease.keys()) != required:
        raise LeaseFailure(EXIT_ERROR, "lease branch content is incomplete or has unexpected fields")
    if lease["schema"] != SCHEMA:
        raise LeaseFailure(EXIT_ERROR, "unsupported lease schema on lease branch")
    if lease["state"] not in ("active", "released"):
        raise LeaseFailure(EXIT_ERROR, "lease state on lease branch is invalid")
    owner = lease["owner"]
    lease_id = lease["lease_id"]
    session_id = lease["session_id"]
    device_id = lease["device_id"]
    if not isinstance(owner, str) or not OWNER_RE.fullmatch(owner):
        raise LeaseFailure(EXIT_ERROR, "lease owner on lease branch is invalid")
    if not isinstance(lease_id, str) or not UUID_RE.fullmatch(lease_id):
        raise LeaseFailure(EXIT_ERROR, "lease id on lease branch is invalid")
    if not isinstance(session_id, str) or not UUID_RE.fullmatch(session_id):
        raise LeaseFailure(EXIT_ERROR, "lease session id on lease branch is invalid")
    if not isinstance(device_id, str) or not device_id.startswith("dev-") or not UUID_RE.fullmatch(device_id[4:]):
        raise LeaseFailure(EXIT_ERROR, "lease device id on lease branch is invalid")
    if lease["branch"] != "main" or not isinstance(lease["base_sha"], str) or not SHA_RE.fullmatch(lease["base_sha"]):
        raise LeaseFailure(EXIT_ERROR, "lease base metadata is invalid")
    ttl = lease["ttl_seconds"]
    if isinstance(ttl, bool) or not isinstance(ttl, int) or ttl < MIN_TTL or ttl > MAX_TTL:
        raise LeaseFailure(EXIT_ERROR, "lease ttl on lease branch is invalid")
    for field in ("acquired_at", "heartbeat_at", "expires_at"):
        if not isinstance(lease[field], str):
            raise LeaseFailure(EXIT_ERROR, "lease contains an invalid timestamp")
    acquired_ts = ts_from_iso(lease["acquired_at"])
    heartbeat_ts = ts_from_iso(lease["heartbeat_at"])
    expires_ts = ts_from_iso(lease["expires_at"])
    if heartbeat_ts < acquired_ts:
        raise LeaseFailure(EXIT_ERROR, "lease heartbeat precedes acquisition")
    if expires_ts <= heartbeat_ts or abs((expires_ts - heartbeat_ts) - ttl) > 0.01:
        raise LeaseFailure(EXIT_ERROR, "lease expiry disagrees with heartbeat and ttl")
    released_at = lease["released_at"]
    if released_at is not None:
        if not isinstance(released_at, str):
            raise LeaseFailure(EXIT_ERROR, "lease contains an invalid release timestamp")
        released_ts = ts_from_iso(released_at)
    else:
        released_ts = None
    if lease["state"] == "released":
        if released_ts is None:
            raise LeaseFailure(EXIT_ERROR, "released lease is missing released_at")
        if released_ts < heartbeat_ts:
            raise LeaseFailure(EXIT_ERROR, "released timestamp precedes the last heartbeat")
    if lease["state"] == "active" and released_ts is not None:
        raise LeaseFailure(EXIT_ERROR, "active lease unexpectedly has released_at")
    recovery = lease["recovery"]
    if recovery is not None:
        if not isinstance(recovery, dict):
            raise LeaseFailure(EXIT_ERROR, "lease recovery metadata is invalid")
        recovery_fields = {"mode", "reason", "previous_lease_id", "previous_owner", "previous_expires_at"}
        if set(recovery.keys()) != recovery_fields:
            raise LeaseFailure(EXIT_ERROR, "lease recovery metadata is incomplete or has unexpected fields")
        if recovery["mode"] not in ("expired", "forced-active"):
            raise LeaseFailure(EXIT_ERROR, "lease recovery mode is invalid")
        reason = recovery["reason"]
        if not isinstance(reason, str):
            raise LeaseFailure(EXIT_ERROR, "lease recovery reason is invalid")
        try:
            canonical_reason = normalize_reason(reason)
        except LeaseFailure as exc:
            raise LeaseFailure(EXIT_ERROR, "lease recovery reason is invalid") from exc
        if canonical_reason != reason:
            raise LeaseFailure(EXIT_ERROR, "lease recovery reason is not normalized")
        if not isinstance(recovery["previous_lease_id"], str) or not UUID_RE.fullmatch(recovery["previous_lease_id"]):
            raise LeaseFailure(EXIT_ERROR, "lease recovery previous lease id is invalid")
        if recovery["previous_lease_id"] == lease_id:
            raise LeaseFailure(EXIT_ERROR, "lease recovery previous lease id matches the new lease")
        if not isinstance(recovery["previous_owner"], str) or not OWNER_RE.fullmatch(recovery["previous_owner"]):
            raise LeaseFailure(EXIT_ERROR, "lease recovery previous owner is invalid")
        if not isinstance(recovery["previous_expires_at"], str):
            raise LeaseFailure(EXIT_ERROR, "lease recovery previous expiry is invalid")
        previous_expires_ts = ts_from_iso(recovery["previous_expires_at"])
        if recovery["mode"] == "expired" and previous_expires_ts > acquired_ts + 0.01:
            raise LeaseFailure(EXIT_ERROR, "expired recovery precedes the previous lease expiry")
        if recovery["mode"] == "forced-active" and previous_expires_ts <= acquired_ts - 0.01:
            raise LeaseFailure(EXIT_ERROR, "forced-active recovery does not match an unexpired previous lease")
    return lease


def fetch_lease(repo: Path, remote: str, ref: str):
    """Return (commit_sha, lease_dict) or (None, None). Fails closed on corruption."""
    ref_sha = remote_head(repo, remote, ref)
    if ref_sha is None:
        return None, None
    proc = run_git(repo, ["fetch", "--no-tags", "--quiet", remote, ref])
    if proc.returncode != 0:
        detail = " ".join(proc.stderr.decode("utf-8", "replace").strip().split())
        raise LeaseFailure(EXIT_ERROR, "cannot fetch lease branch: %s" % (detail or "git error"))
    commit_sha = git_text(repo, ["rev-parse", "FETCH_HEAD^{commit}"])
    if not SHA_RE.fullmatch(commit_sha):
        raise LeaseFailure(EXIT_ERROR, "fetched lease commit is invalid")
    names = git_text(repo, ["ls-tree", "-r", "--name-only", commit_sha]).splitlines()
    if names != [LEASE_FILE]:
        raise LeaseFailure(EXIT_ERROR, "lease branch contains unexpected files")
    entry = git_text(repo, ["ls-tree", commit_sha, "--", LEASE_FILE])
    if not re.fullmatch(r"100644 blob [0-9a-f]{40}\t%s" % re.escape(LEASE_FILE), entry):
        raise LeaseFailure(EXIT_ERROR, "lease branch entry is not a regular 100644 blob")
    proc_show = run_git(repo, ["show", "%s:%s" % (commit_sha, LEASE_FILE)])
    if proc_show.returncode != 0:
        raise LeaseFailure(EXIT_ERROR, "lease branch is missing %s" % LEASE_FILE)
    try:
        raw = proc_show.stdout.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise LeaseFailure(EXIT_ERROR, "lease branch JSON is not valid UTF-8") from exc
    if raw.startswith("\ufeff") or "\r" in raw or not raw.endswith("\n"):
        raise LeaseFailure(EXIT_ERROR, "lease.json must be LF-only UTF-8 without BOM and end with a newline")
    try:
        payload = parse_json_strict(raw)
    except ValueError as exc:
        raise LeaseFailure(EXIT_ERROR, "lease branch JSON is unreadable or ambiguous") from exc
    return commit_sha, validate_lease(payload)


def make_commit(repo: Path, parent, lease: dict, message: str) -> str:
    validate_lease(lease)
    payload = (json.dumps(lease, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("utf-8")
    blob = git_text(repo, ["hash-object", "-w", "--stdin"], input_data=payload)
    if not SHA_RE.fullmatch(blob):
        raise LeaseFailure(EXIT_ERROR, "git hash-object returned an invalid object id")
    tree = git_text(repo, ["mktree"], input_data="100644 blob %s\t%s\n" % (blob, LEASE_FILE))
    if not SHA_RE.fullmatch(tree):
        raise LeaseFailure(EXIT_ERROR, "git mktree returned an invalid tree id")
    args = ["commit-tree", tree, "-m", message]
    if parent:
        args += ["-p", parent]
    commit = git_text(repo, args)
    if not SHA_RE.fullmatch(commit):
        raise LeaseFailure(EXIT_ERROR, "git commit-tree returned an invalid commit id")
    return commit


def push_lease(repo: Path, remote: str, ref: str, commit: str) -> bool:
    proc = run_git(repo, ["push", "--quiet", remote, "%s:%s" % (commit, ref)])
    if proc.returncode == 0:
        return True
    detail = " ".join(
        (proc.stdout.decode("utf-8", "replace") + " " + proc.stderr.decode("utf-8", "replace")).strip().split()
    )
    lowered = detail.lower()
    race_markers = (
        "non-fast-forward",
        "fetch first",
        "already exists",
        "failed to lock",
        "cannot lock ref",
        "incorrect old value provided",
        "stale info",
    )
    if any(marker in lowered for marker in race_markers):
        return False
    raise LeaseFailure(EXIT_ERROR, "git push to lease branch failed: %s" % (detail or "git error"))


def normalize_owner(value) -> str:
    if not isinstance(value, str):
        raise LeaseFailure(
            EXIT_ERROR,
            "owner must be a 1-39 character GitHub-login-style handle (letters, digits, . _ -)",
        )
    owner = value.strip()
    if not OWNER_RE.fullmatch(owner):
        raise LeaseFailure(
            EXIT_ERROR,
            "owner must be a 1-39 character GitHub-login-style handle (letters, digits, . _ -)",
        )
    return owner


def normalize_reason(value) -> str:
    if not isinstance(value, str):
        raise LeaseFailure(EXIT_ERROR, "recovery reason must be a string")
    # Reject control/format characters (C0/C1, DEL, bidi overrides, line separators) before whitespace normalization.
    if any(unicodedata.category(ch).startswith("C") for ch in value):
        raise LeaseFailure(
            EXIT_ERROR,
            "recovery reason must be 1-%d public-safe characters without control or format characters" % MAX_REASON,
        )
    reason = " ".join(value.split())
    if not reason or len(reason) > MAX_REASON:
        raise LeaseFailure(
            EXIT_ERROR,
            "recovery reason must be 1-%d public-safe characters without control or format characters" % MAX_REASON,
        )
    return reason


def validate_ttl(value) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < MIN_TTL or value > MAX_TTL:
        raise LeaseFailure(EXIT_ERROR, "ttl must be an integer between %d and %d seconds" % (MIN_TTL, MAX_TTL))
    return value


def normalize_sha(value) -> str:
    sha = (value or "").strip().lower()
    if not SHA_RE.fullmatch(sha):
        raise LeaseFailure(EXIT_ERROR, "base-sha must be a 40-character lowercase Git SHA")
    return sha


def state_dir_for(repo: Path, value) -> Path:
    if value:
        return Path(value).resolve()
    return repo / ".zeenet" / "local" / "lease"


def write_local_json(path: Path, data: dict) -> None:
    payload = (json.dumps(data, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("utf-8")
    tmp = path.with_name(".%s.tmp-%s" % (path.name, uuid.uuid4().hex))
    try:
        tmp.write_bytes(payload)
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(str(tmp), str(path))
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def create_device_file(path: Path, device_id: str) -> bool:
    """Create device.json only if absent; return False when another process won the race."""
    payload = (
        json.dumps({"device_id": device_id}, ensure_ascii=True, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")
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
            # Filesystem without hard-link support: fall back to an exclusive create.
            try:
                fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                return False
            with os.fdopen(fd, "wb") as handle:
                handle.write(payload)
            return True
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def get_device_id(state_dir: Path, create: bool):
    path = state_dir / "device.json"
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise LeaseFailure(EXIT_ERROR, "local lease device file is unreadable") from exc
        device_id = data.get("device_id") if isinstance(data, dict) else None
        if not isinstance(device_id, str) or not device_id.startswith("dev-") or not UUID_RE.fullmatch(device_id[4:]):
            raise LeaseFailure(EXIT_ERROR, "local lease device id is invalid")
        return device_id
    if not create:
        return None
    device_id = "dev-" + str(uuid.uuid4())
    try:
        state_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(state_dir, 0o700)
        except OSError:
            pass
        created = create_device_file(path, device_id)
    except OSError as exc:
        raise LeaseFailure(EXIT_ERROR, "cannot write local lease device state") from exc
    if created:
        return device_id
    existing = get_device_id(state_dir, create=False)
    if existing is None:
        raise LeaseFailure(EXIT_ERROR, "cannot write local lease device state")
    return existing


def read_session(state_dir: Path):
    path = state_dir / "session.json"
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise LeaseFailure(EXIT_ERROR, "local lease session file is unreadable") from exc
    if not isinstance(data, dict) or not data.get("lease_id") or not data.get("owner"):
        raise LeaseFailure(EXIT_ERROR, "local lease session file is invalid")
    return data


def write_session(state_dir: Path, lease: dict) -> None:
    session = {
        "lease_id": lease["lease_id"],
        "session_id": lease["session_id"],
        "owner": lease["owner"],
        "device_id": lease["device_id"],
        "base_sha": lease["base_sha"],
        "expires_at": lease["expires_at"],
    }
    try:
        state_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(state_dir, 0o700)
        except OSError:
            pass
        write_local_json(state_dir / "session.json", session)
    except OSError as exc:
        raise LeaseFailure(EXIT_ERROR, "cannot write local lease session file") from exc


def require_session(state_dir: Path) -> dict:
    """Bind held-lease operations to this working copy's local session/device."""
    session = read_session(state_dir)
    if session is None:
        raise LeaseFailure(
            EXIT_MISMATCH,
            "no local lease session; acquire or recover the lease from this working copy first",
        )
    device_id = get_device_id(state_dir, create=False)
    if not device_id:
        raise LeaseFailure(EXIT_MISMATCH, "local lease session has no device identity")
    lease_id = session.get("lease_id")
    session_id = session.get("session_id")
    owner = session.get("owner")
    if not isinstance(lease_id, str) or not UUID_RE.fullmatch(lease_id):
        raise LeaseFailure(EXIT_ERROR, "local lease session lease id is invalid")
    if not isinstance(session_id, str) or not UUID_RE.fullmatch(session_id):
        raise LeaseFailure(EXIT_ERROR, "local lease session id is invalid")
    if not isinstance(owner, str) or not OWNER_RE.fullmatch(owner):
        raise LeaseFailure(EXIT_ERROR, "local lease session owner is invalid")
    if not isinstance(session.get("device_id"), str) or session.get("device_id") != device_id:
        raise LeaseFailure(EXIT_ERROR, "local lease session device id does not match device state")
    return session


def verify_holder(lease: dict, session: dict) -> None:
    if (
        lease["lease_id"] != session["lease_id"]
        or lease["session_id"] != session["session_id"]
        or lease["owner"] != session["owner"]
        or lease["device_id"] != session["device_id"]
    ):
        raise LeaseFailure(EXIT_MISMATCH, "local session does not match the current remote lease holder")


def clear_session(state_dir: Path, lease_id) -> None:
    path = state_dir / "session.json"
    if not path.exists():
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        data = None
    if isinstance(data, dict) and data.get("lease_id") == lease_id:
        try:
            path.unlink()
        except OSError as exc:
            raise LeaseFailure(EXIT_ERROR, "cannot remove local lease session file") from exc


def new_lease(owner: str, device_id: str, main_sha: str, ttl: int, now: float, recovery) -> dict:
    return {
        "schema": SCHEMA,
        "lease_id": str(uuid.uuid4()),
        "owner": owner,
        "device_id": device_id,
        "session_id": str(uuid.uuid4()),
        "branch": "main",
        "base_sha": main_sha,
        "state": "active",
        "acquired_at": iso_from_ts(now),
        "heartbeat_at": iso_from_ts(now),
        "expires_at": iso_from_ts(now + ttl),
        "ttl_seconds": ttl,
        "released_at": None,
        "recovery": recovery,
    }


def lease_expired(lease: dict, now: float) -> bool:
    return now >= ts_from_iso(lease["expires_at"])


def effective_state(lease, now: float) -> str:
    if lease is None:
        return "none"
    if lease["state"] == "released":
        return "released"
    return "expired" if lease_expired(lease, now) else "active"


def owner_for_new_lease(args) -> str:
    return normalize_owner(getattr(args, "owner", None) or os.environ.get("ZN_LEASE_OWNER"))


def emit(args, data: dict, lines: list) -> None:
    if args.json:
        print(json.dumps(data, ensure_ascii=True, sort_keys=True))
    else:
        for line in lines:
            print(line)


def recovery_record(lease: dict, mode: str, reason: str) -> dict:
    return {
        "mode": mode,
        "reason": reason,
        "previous_lease_id": lease["lease_id"],
        "previous_owner": lease["owner"],
        "previous_expires_at": lease["expires_at"],
    }


def base_info(repo: Path, remote: str, lease_sha, lease, now: float) -> dict:
    state = effective_state(lease, now)
    return {
        "schema": SCHEMA,
        "lease_branch": LEASE_BRANCH,
        "remote": remote,
        "status": state,
        "active": state == "active",
        "expired": state == "expired",
        "lease_commit": lease_sha,
        "lease": lease,
    }


def cmd_status(args) -> int:
    repo = resolve_repo(args.repo)
    main_sha = remote_head(repo, args.remote, MAIN_REF)
    if main_sha is None:
        raise LeaseFailure(EXIT_ERROR, "remote main branch not found")
    lease_sha, lease = fetch_lease(repo, args.remote, LEASE_REF)
    now = now_ts()
    info = base_info(repo, args.remote, lease_sha, lease, now)
    info["origin_main"] = main_sha
    if lease:
        lines = [
            "lease_status=%s owner=%s lease_id=%s expires_at=%s base_sha=%s origin_main=%s"
            % (info["status"], lease["owner"], lease["lease_id"], lease["expires_at"], lease["base_sha"], main_sha)
        ]
    else:
        lines = ["lease_status=none origin_main=%s" % main_sha]
    emit(args, info, lines)
    return EXIT_OK


def cmd_acquire(args) -> int:
    repo = resolve_repo(args.repo)
    owner = owner_for_new_lease(args)
    ttl = validate_ttl(args.ttl if args.ttl is not None else DEFAULT_TTL)
    state_dir = state_dir_for(repo, args.state_dir)
    device_id = get_device_id(state_dir, create=True)
    for _ in range(8):
        now = now_ts()
        main_sha = remote_head(repo, args.remote, MAIN_REF)
        if main_sha is None:
            raise LeaseFailure(EXIT_ERROR, "remote main branch not found")
        lease_sha, lease = fetch_lease(repo, args.remote, LEASE_REF)
        recovery = None
        if lease is not None:
            current = effective_state(lease, now)
            if current == "active":
                raise LeaseFailure(
                    EXIT_CONFLICT,
                    "writer lease is held by %s until %s" % (lease["owner"], lease["expires_at"]),
                )
            if current == "expired":
                recovery = recovery_record(lease, "expired", "lease-expired")
        new = new_lease(owner, device_id, main_sha, ttl, now, recovery)
        message = "lease: acquire %s %s" % (owner, new["lease_id"][:8])
        commit = make_commit(repo, lease_sha, new, message)
        if push_lease(repo, args.remote, LEASE_REF, commit):
            write_session(state_dir, new)
            info = {
                "action": "acquire",
                "result": "PASS",
                "lease": new,
                "lease_commit": commit,
                "recovered_previous": recovery,
            }
            emit(
                args,
                info,
                [
                    "lease_acquired=PASS owner=%s lease_id=%s base_sha=%s expires_at=%s recovery=%s"
                    % (
                        new["owner"],
                        new["lease_id"],
                        new["base_sha"],
                        new["expires_at"],
                        recovery["mode"] if recovery else "none",
                    )
                ],
            )
            return EXIT_OK
    raise LeaseFailure(EXIT_CONFLICT, "lease acquisition conflicted repeatedly; another writer is updating the lease")


def cmd_renew(args) -> int:
    repo = resolve_repo(args.repo)
    state_dir = state_dir_for(repo, args.state_dir)
    session = require_session(state_dir)
    requested_base = normalize_sha(args.base_sha) if args.base_sha else None
    for _ in range(8):
        lease_sha, lease = fetch_lease(repo, args.remote, LEASE_REF)
        if lease is None:
            raise LeaseFailure(EXIT_NO_LEASE, "no writer lease exists on the remote")
        verify_holder(lease, session)
        owner = lease["owner"]
        lease_id = lease["lease_id"]
        if lease["state"] != "active":
            raise LeaseFailure(EXIT_MISMATCH, "lease has already been released")
        now = now_ts()
        if lease_expired(lease, now):
            raise LeaseFailure(EXIT_EXPIRED, "lease has expired; recover it explicitly with a new acquisition")
        ttl = validate_ttl(args.ttl if args.ttl is not None else lease["ttl_seconds"])
        new = dict(lease)
        if requested_base:
            current_main = remote_head(repo, args.remote, MAIN_REF)
            if current_main is None:
                raise LeaseFailure(EXIT_ERROR, "remote main branch not found")
            if current_main != requested_base:
                raise LeaseFailure(EXIT_STALE, "requested base-sha is not the current origin/main")
            new["base_sha"] = requested_base
        new["heartbeat_at"] = iso_from_ts(now)
        new["expires_at"] = iso_from_ts(now + ttl)
        new["ttl_seconds"] = ttl
        message = "lease: renew %s %s" % (owner, lease_id[:8])
        commit = make_commit(repo, lease_sha, new, message)
        if push_lease(repo, args.remote, LEASE_REF, commit):
            write_session(state_dir, new)
            info = {"action": "renew", "result": "PASS", "lease": new, "lease_commit": commit}
            emit(
                args,
                info,
                [
                    "lease_renewed=PASS owner=%s lease_id=%s base_sha=%s expires_at=%s"
                    % (owner, lease_id, new["base_sha"], new["expires_at"])
                ],
            )
            return EXIT_OK
    raise LeaseFailure(EXIT_CONFLICT, "lease renewal conflicted repeatedly; re-check the lease holder")


def cmd_release(args) -> int:
    repo = resolve_repo(args.repo)
    state_dir = state_dir_for(repo, args.state_dir)
    session = require_session(state_dir)
    for _ in range(8):
        lease_sha, lease = fetch_lease(repo, args.remote, LEASE_REF)
        if lease is None:
            raise LeaseFailure(EXIT_NO_LEASE, "no writer lease exists on the remote")
        verify_holder(lease, session)
        owner = lease["owner"]
        lease_id = lease["lease_id"]
        if lease["state"] == "released":
            clear_session(state_dir, lease_id)
            info = {"action": "release", "result": "PASS", "already_released": True, "lease": lease}
            emit(args, info, ["lease_released=PASS owner=%s lease_id=%s already_released=yes" % (owner, lease_id)])
            return EXIT_OK
        now = now_ts()
        new = dict(lease)
        new["state"] = "released"
        new["released_at"] = iso_from_ts(now)
        message = "lease: release %s %s" % (owner, lease_id[:8])
        commit = make_commit(repo, lease_sha, new, message)
        if push_lease(repo, args.remote, LEASE_REF, commit):
            clear_session(state_dir, lease_id)
            info = {"action": "release", "result": "PASS", "already_released": False, "lease": new, "lease_commit": commit}
            emit(args, info, ["lease_released=PASS owner=%s lease_id=%s" % (owner, lease_id)])
            return EXIT_OK
    raise LeaseFailure(EXIT_CONFLICT, "lease release conflicted repeatedly; re-check the lease holder")


def cmd_guard(args) -> int:
    repo = resolve_repo(args.repo)
    state_dir = state_dir_for(repo, args.state_dir)
    session = require_session(state_dir)
    lease_sha, lease = fetch_lease(repo, args.remote, LEASE_REF)
    if lease is None:
        raise LeaseFailure(EXIT_NO_LEASE, "no writer lease exists on the remote")
    verify_holder(lease, session)
    owner = lease["owner"]
    lease_id = lease["lease_id"]
    if lease["state"] != "active":
        raise LeaseFailure(EXIT_MISMATCH, "lease has been released")
    now = now_ts()
    if lease_expired(lease, now):
        raise LeaseFailure(EXIT_EXPIRED, "lease has expired; publication is blocked")
    main_sha = remote_head(repo, args.remote, MAIN_REF)
    if main_sha is None:
        raise LeaseFailure(EXIT_ERROR, "remote main branch not found")
    if main_sha != lease["base_sha"]:
        raise LeaseFailure(
            EXIT_STALE,
            "stale base: origin/main is %s but lease base is %s; re-sync before publishing" % (main_sha, lease["base_sha"]),
        )
    info = {
        "action": "guard",
        "result": "PASS",
        "owner": owner,
        "lease_id": lease_id,
        "lease_commit": lease_sha,
        "base_sha": lease["base_sha"],
        "origin_main": main_sha,
        "expires_at": lease["expires_at"],
    }
    emit(
        args,
        info,
        [
            "publish_guard=PASS owner=%s lease_id=%s base_sha=%s origin_main=%s expires_at=%s"
            % (owner, lease_id, lease["base_sha"], main_sha, lease["expires_at"])
        ],
    )
    return EXIT_OK


def cmd_recover(args) -> int:
    repo = resolve_repo(args.repo)
    owner = owner_for_new_lease(args)
    reason = normalize_reason(args.reason)
    ttl = validate_ttl(args.ttl if args.ttl is not None else DEFAULT_TTL)
    state_dir = state_dir_for(repo, args.state_dir)
    device_id = get_device_id(state_dir, create=True)
    for _ in range(8):
        now = now_ts()
        main_sha = remote_head(repo, args.remote, MAIN_REF)
        if main_sha is None:
            raise LeaseFailure(EXIT_ERROR, "remote main branch not found")
        lease_sha, lease = fetch_lease(repo, args.remote, LEASE_REF)
        if lease is None or lease["state"] == "released":
            raise LeaseFailure(EXIT_NO_LEASE, "no active or expired lease exists to recover; acquire instead")
        if lease_expired(lease, now):
            mode = "expired"
        elif args.force:
            mode = "forced-active"
        else:
            raise LeaseFailure(
                EXIT_CONFLICT,
                "lease is active under %s until %s; recovery requires --force break-glass" % (lease["owner"], lease["expires_at"]),
            )
        recovery = recovery_record(lease, mode, reason)
        new = new_lease(owner, device_id, main_sha, ttl, now, recovery)
        message = "lease: recover %s %s mode=%s" % (owner, new["lease_id"][:8], mode)
        commit = make_commit(repo, lease_sha, new, message)
        if push_lease(repo, args.remote, LEASE_REF, commit):
            write_session(state_dir, new)
            info = {"action": "recover", "result": "PASS", "lease": new, "lease_commit": commit, "recovered_previous": recovery}
            emit(
                args,
                info,
                [
                    "lease_recovered=PASS owner=%s lease_id=%s mode=%s previous_owner=%s base_sha=%s"
                    % (owner, new["lease_id"], mode, recovery["previous_owner"], new["base_sha"])
                ],
            )
            return EXIT_OK
    raise LeaseFailure(EXIT_CONFLICT, "lease recovery conflicted repeatedly; re-check the lease holder")


def build_parser():
    parser = argparse.ArgumentParser(
        prog="zn_lease.py",
        description="ZeeNet V5 P0-05 central writer lease (Git ref compare-and-swap).",
    )
    parser.add_argument("--repo", help="Git repository path (default: current repository)")
    parser.add_argument("--remote", default="origin", help="Git remote name or URL (default: origin)")
    parser.add_argument("--state-dir", help="Ignored local state directory (default: <repo>/.zeenet/local/lease)")
    sub = parser.add_subparsers(dest="command", required=True)

    status = sub.add_parser("status", help="Read-only lease and origin/main state")
    status.add_argument("--json", action="store_true")
    status.set_defaults(func=cmd_status)

    acquire = sub.add_parser("acquire", help="Acquire the writer lease at current origin/main")
    acquire.add_argument("--owner", required=False, help="GitHub-login-style writer handle (or ZN_LEASE_OWNER)")
    acquire.add_argument("--ttl", type=int, default=DEFAULT_TTL, help="Lease lifetime in seconds (default 900)")
    acquire.add_argument("--json", action="store_true")
    acquire.set_defaults(func=cmd_acquire)

    renew = sub.add_parser("renew", help="Renew the held lease from this working copy (optionally checkpoint a new base)")
    renew.add_argument("--ttl", type=int)
    renew.add_argument("--base-sha", help="Explicitly move base to this current origin/main SHA after syncing")
    renew.add_argument("--json", action="store_true")
    renew.set_defaults(func=cmd_renew)

    release = sub.add_parser("release", help="Release the lease held by this working copy")
    release.add_argument("--json", action="store_true")
    release.set_defaults(func=cmd_release)

    guard = sub.add_parser("guard", help="Block publication unless this working copy holds the active lease at current origin/main")
    guard.add_argument("--json", action="store_true")
    guard.set_defaults(func=cmd_guard)

    recover = sub.add_parser("recover", help="Recover an expired lease (or active lease with --force break-glass)")
    recover.add_argument("--owner", required=False)
    recover.add_argument("--reason", required=True, help="Public-safe recovery reason")
    recover.add_argument("--force", action="store_true", help="Break-glass recovery of an active lease (owner/governance only)")
    recover.add_argument("--ttl", type=int, default=DEFAULT_TTL)
    recover.add_argument("--json", action="store_true")
    recover.set_defaults(func=cmd_recover)
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.remote.startswith("-"):
            raise LeaseFailure(EXIT_ERROR, "remote must not start with '-'")
        return args.func(args)
    except LeaseFailure as exc:
        print("ERROR[%d]: %s" % (exc.code, exc.message), file=sys.stderr)
        return exc.code
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
