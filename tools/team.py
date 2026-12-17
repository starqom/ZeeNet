"""One cooperative ZeeNet writer. Isolated, append-only zn-session ref, never deployed.

Heartbeat every 45–60 seconds. Losing the lease disables publication. Each main push
updates the lease atomically, so a superseded writer cannot win a late push. This
coordinates clients using this tool; repository access controls remain separate.
"""
import hashlib
import json
import os
from email.utils import parsedate_to_datetime
from pathlib import Path
import re
import secrets
import socket
import subprocess
import tempfile
import time

URL = "https://github.com/starqom/ZeeNet.git"
MAIN = "refs/heads/main"
SESSION = "refs/heads/zn-session"
PHASES = ".zeenet/state/phases.json"
TTL = 180
SHA = re.compile("[0-9a-f]{40}")
KEY = re.compile("[0-9a-f]{64}")
OVERRIDES = {
    "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_CONFIG",
    "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS", "GIT_NAMESPACE", "GIT_SSL_NO_VERIFY",
    "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_REPLACE_REF_BASE",
}


def _require(test, reason):
    if not test:
        raise ValueError(reason)


class _Failed(ValueError):
    """No raw Git, credential manager, or GitHub output goes into a report."""


def _run(root, args, data=None, optional=False, author=False):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never",
               GH_PROMPT_DISABLED="1", GIT_NO_REPLACE_OBJECTS="1")
    _require(not OVERRIDES.intersection(env), "Unexpected Git environment.")
    if author:
        for role in ("AUTHOR", "COMMITTER"):
            env["GIT_" + role + "_NAME"] = "ZeeNet Session"
            env["GIT_" + role + "_EMAIL"] = "session@example.invalid"
            env.pop("GIT_" + role + "_DATE", None)
        env["TZ"] = "UTC"
    try:
        p = subprocess.run(args, cwd=root, env=env, input=data or b"", capture_output=True,
                           timeout=40)
        if optional and p.returncode == 1 and not p.stdout:
            return ""
        if p.returncode != 0:
            raise _Failed(args[0] + " " + args[1] + " failed. Check access, branch and network.")
        return p.stdout.decode("utf-8").rstrip("\r\n")
    except (OSError, UnicodeError, subprocess.TimeoutExpired):
        raise _Failed(args[0] + " interrupted or unavailable.") from None


def _git(root, *args, **kwargs):
    return _run(root, ["git", *args], **kwargs)


def check_origin(root):
    for args in (("config", "--get-all", "remote.origin.url"),
                 ("remote", "get-url", "--all", "origin"),
                 ("remote", "get-url", "--push", "--all", "origin"),
                 ("ls-remote", "--get-url", "origin")):
        _require(_git(root, *args) == URL, "Expected the exact ZeeNet HTTPS origin.")
    unsafe = r"^(url\..*\.(pushinsteadof|insteadof)|remote\.origin\.(mirror|uploadpack|receivepack|vcs))$"
    _require(not _git(root, "config", "--name-only", "--get-regexp", unsafe, optional=True),
             "Unexpected Git origin configuration.")
    _require(_git(root, "config", "--type=bool", "--get-urlmatch", "http.sslverify", URL,
                  optional=True) != "false", "Git TLS verification is required.")


def _identity(root):
    check_origin(root)
    response = _run(root, ["gh", "api", "--hostname", "github.com", "--include",
                           "repos/starqom/ZeeNet"]).replace("\r\n", "\n")
    try:
        header, body = response.split("\n\n", 1)
        date = next(line for line in header.splitlines() if line.lower().startswith("date:"))
        stamp = int(parsedate_to_datetime(date[5:].strip()).timestamp())
        info = json.loads(body)
        access = info["visibility"]
        _require(info["id"] == 1499613882 and info["full_name"] == "starqom/ZeeNet"
                 and info["default_branch"] == "main" and info["archived"] is False
                 and info["permissions"]["push"] is True and access in ("private", "public")
                 and info["private"] is (access == "private"), "Expected writable ZeeNet main.")
        return stamp, access
    except (KeyError, StopIteration, TypeError, ValueError, OverflowError):
        raise ValueError("Check GitHub identity, server time and write permission.") from None


def require_private(root: Path) -> None:
    """Fresh GitHub check before entering P4 or any later phase."""
    root = root.resolve()
    _base(root)
    _require(_identity(root)[1] == "private", "Private ZeeNet required from P4.")


def _phase_guard(root, revision, visibility):
    blob = _git(root, "show", revision + ":" + PHASES)
    try:
        phases = json.loads(blob)["phases"]
        statuses = [p["status"] for p in phases]
        _require([p["id"] for p in phases] == [f"P{i}" for i in range(12)]
                 and set(statuses) <= {"active", "done", "pending"}, "Invalid phases.")
    except (KeyError, TypeError, ValueError):
        raise ValueError("Invalid phase data in Git.") from None
    if any(status != "pending" for status in statuses[4:]):
        _require(visibility == "private", "Owner must make this repository private before P4.")


def _local(root):
    folder = root / ".zeenet/local"
    _require(folder.resolve() == folder, "Unsafe local directory.")
    return folder


def _base(root):
    _require(Path(_git(root, "rev-parse", "--show-toplevel")).resolve() == root
             and _git(root, "symbolic-ref", "-q", "HEAD") == MAIN
             and _git(root, "rev-parse", "--is-shallow-repository") == "false",
             "Use the full ZeeNet clone on main.")
    work = Path(_git(root, "rev-parse", "--absolute-git-dir"))
    for name in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "BISECT_LOG",
                 "rebase-merge", "rebase-apply", "sequencer", "index.lock"):
        _require(not (work / name).exists(), "Resolve the pending Git operation first.")
    _require(not _git(root, "config", "--get-all", "branch.main.mergeoptions", optional=True),
             "Unexpected main merge options.")
    _local(root)
    _git(root, "check-ignore", "--no-index", "--quiet", ".zeenet/local/writer.key")
    _require(not _git(root, "ls-files", "-z", "--", ".zeenet/local", ".env"),
             "Local configuration must not be tracked.")
    return _git(root, "rev-parse", "--verify", "HEAD")


def _dirty(root):
    _require(all(x.startswith("H ") for x in _git(root, "ls-files", "-v", "-z").split("\0") if x),
             "Resolve hidden or unmerged index entries.")
    _git(root, "diff", "--cached", "--quiet", "--ignore-submodules=none", "HEAD", "--")
    return bool(_git(root, "status", "--porcelain=v1", "--untracked-files=all",
                     "--ignore-submodules=none", "-z"))


def _fetch(root, ref):
    tracking = "refs/remotes/origin/" + ref.rsplit("/", 1)[1]
    _git(root, "fetch", "--no-tags", "--no-prune", "--no-recurse-submodules",
         "--refmap=", "origin", ref + ":" + tracking)
    sha = _git(root, "rev-parse", "--verify", tracking + "^{commit}")
    _require(SHA.fullmatch(sha), "Invalid remote commit.")
    return sha


def _tip(root, visibility):
    target = _fetch(root, MAIN)
    _phase_guard(root, target, visibility)
    return target


def tip(root: Path) -> str:
    """Refresh origin/main without touching the worktree. Dirty paths allowed."""
    root = root.resolve()
    local = _base(root)
    _, visibility = _identity(root)
    _phase_guard(root, local, visibility)
    return _tip(root, visibility)


def _safe_tree(root, target):
    entries = _git(root, "ls-tree", "-r", "-z", target)
    seen = set()
    for entry in filter(None, entries.split("\0")):
        meta, name = entry.split("\t", 1)
        parts = name.casefold().split("/")
        _require(meta.startswith(("100644 blob ", "100755 blob ")) and name.casefold() not in seen
                 and parts[:2] != [".zeenet", "local"] and parts[0] not in {"private", "docs"}
                 and all(p not in {".git", ".", "..", ""} and p == p.rstrip(". ") for p in parts)
                 and "\\" not in name and ":" not in name and name.isprintable()
                 and (name == ".env.example" or not any(p.startswith(".env") for p in parts)),
                 "Incoming Git paths need review.")
        seen.add(name.casefold())


def _sync(root, before, visibility, recover=False):
    target = _tip(root, visibility)
    _require(_base(root) == before, "Local branch changed during fetch.")
    dirty = _dirty(root)
    if target == before:
        _require(recover or not dirty, "Pending changes. Preserve local work first.")
        return target
    if recover and _git(root, "rev-list", "--parents", "-n1", before) == before + " " + target:
        path = _local(root) / "pending.json"
        _require(path.resolve() == path and path.is_file(), "Missing recovery receipt.")
        pending = json.loads(path.read_text(encoding="utf-8"))
        _require(isinstance(pending, dict) and pending.get("parent") == target
                 and pending.get("revision") == before
                 and pending.get("tree") == _git(root, "rev-parse", before + "^{tree}"),
                 "Recovery receipt mismatch.")
        return before
    _require(not dirty, "Pending changes. Preserve local work first.")
    _git(root, "merge-base", "--is-ancestor", before, target)
    _safe_tree(root, target)
    _require(_base(root) == before and not _dirty(root), "Local work changed. Sync stopped.")
    _git(root, "merge", "--ff-only", "--no-autostash", "--no-overwrite-ignore", target)
    _require(_base(root) == target and not _dirty(root), "Verify local state after sync.")
    return target


def sync(root: Path) -> str:
    """Read-only with respect to the remote. Fast-forward a clean local main."""
    root = root.resolve()
    before = _base(root)
    _require(not _dirty(root), "Local work requires review.")
    _, visibility = _identity(root)
    _phase_guard(root, before, visibility)
    return _sync(root, before, visibility)


def _owner(root, key):
    # A plain clone never gets the secret. Copying a folder across machines/paths
    # also changes this binding, without publishing an identifier or a local path.
    binding = [socket.gethostname(), str(root), key]
    return hashlib.sha256(json.dumps(binding).encode()).hexdigest()


def _read(root):
    ref = _git(root, "ls-remote", "--refs", "origin", SESSION)
    if not ref:
        return None, {"owner": "", "expires": 0}
    prev = _fetch(root, SESSION)
    _require(re.fullmatch(r"100644 blob [0-9a-f]{40}\tlease\.json\x00",
                          _git(root, "ls-tree", "-z", prev)), "Unexpected session tree.")
    _require(int(_git(root, "cat-file", "-s", prev + ":lease.json")) < 1024, "Invalid lease size.")
    data = json.loads(_git(root, "show", prev + ":lease.json"))
    _require(isinstance(data, dict) and set(data) == {"owner", "expires", "nonce"}
             and type(data["expires"]) is int and data["expires"] >= 0
             and isinstance(data["owner"], str) and isinstance(data["nonce"], str)
             and KEY.fullmatch(data["nonce"])
             and ((data["expires"] == 0 and not data["owner"]) or KEY.fullmatch(data["owner"])),
             "Invalid session record.")
    return prev, data


def _append(root, previous, owner, expiry, revision=None):
    data = {"nonce": secrets.token_hex(32), "owner": owner, "expires": expiry}
    blob = _git(root, "hash-object", "-w", "--stdin", data=json.dumps(data).encode())
    tree = _git(root, "mktree", data=f"100644 blob {blob}\tlease.json\n".encode())
    parents = ["-p", previous] if previous else []
    commit = _git(root, "-c", "commit.gpgsign=false", "commit-tree", tree, *parents,
                  "-m", "ZeeNet session", author=True)
    refs = [commit + ":" + SESSION]
    if revision:
        refs.append(revision + ":" + MAIN)
    _git(root, "push", "--atomic", "--no-follow-tags", "--recurse-submodules=no", "origin", *refs)


def _holder(root):
    _base(root)
    started = time.monotonic()
    now, visibility = _identity(root)
    f = _local(root) / "writer.key"
    _require(f.resolve() == f and f.is_file() and f.stat().st_size == 64, "No local writer key.")
    key = f.read_text(encoding="ascii")
    prev, data = _read(root)
    _require(KEY.fullmatch(key) and data["owner"] == _owner(root, key)
             and now + time.monotonic() - started < data["expires"] <= now + TTL,
             "Lease lost or expired. Stop writing.")
    return prev, data["owner"], now, visibility


def assert_writer(root: Path) -> None:
    _holder(root.resolve())


def renew(root: Path) -> None:
    root = root.resolve()
    prev, owner, now, visibility = _holder(root)
    _phase_guard(root, "HEAD", visibility)
    _append(root, prev, owner, now + TTL)


def release(root: Path) -> None:
    root = root.resolve()
    prev, _, _, _ = _holder(root)
    _append(root, prev, "", 0)
    (_local(root) / "writer.key").unlink(missing_ok=True)


def acquire(root: Path, recover=False) -> bool:
    """Busy -> False. Offline, conflicting or untrusted state -> ValueError."""
    root = root.resolve()
    before = _base(root)
    now, visibility = _identity(root)
    _phase_guard(root, before, visibility)
    prev, current = _read(root)
    if current["expires"] > now:
        return False
    _require(recover or not _dirty(root), "Local work requires explicit recovery.")
    folder = _local(root)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    key = secrets.token_hex(32)
    dest = folder / "writer.key"
    _require(dest.resolve() == dest, "Unsafe writer path.")
    fd, tmp = tempfile.mkstemp(dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="ascii") as f:
            f.write(key)
        try:
            _append(root, prev, _owner(root, key), now + TTL)
        except _Failed:
            latest, record = _read(root)
            if latest != prev and record["expires"] > now and record["owner"] != _owner(root, key):
                return False
            raise
        os.replace(tmp, dest)
    finally:
        Path(tmp).unlink(missing_ok=True)
    try:
        _sync(root, before, visibility, recover)
        assert_writer(root)
    except Exception:
        try:
            release(root)
        except (ValueError, OSError):
            pass  # The remote session expires even if the network is down.
        raise
    return True


def push(root: Path, expected: str, revision: str, *, allow_unstaged=False) -> None:
    """Atomically advance an externally validated commit and the writer lease.

    The watcher may preserve subsequent edits for the next round. _dirty always
    verifies that the index still matches HEAD, even when unstaged work is allowed.
    """
    root = root.resolve()
    _require(SHA.fullmatch(expected) and SHA.fullmatch(revision), "Full SHAs required.")
    _require(_base(root) == revision and (not _dirty(root) or allow_unstaged is True),
             "Expected approved HEAD and unchanged index.")
    _require(_git(root, "rev-list", "--parents", "-n1", revision) == revision + " " + expected,
             "Publish one checked commit at a time.")
    _safe_tree(root, revision)
    _require(tip(root) == expected, "Remote main changed. Preserve local work.")
    prev, owner, now, visibility = _holder(root)
    _phase_guard(root, revision, visibility)
    _require(_base(root) == revision and (not _dirty(root) or allow_unstaged is True),
             "Work changed during verification.")
    _append(root, prev, owner, now + TTL, revision)
    _require(tip(root) == revision, "Verify remote main before retry.")
