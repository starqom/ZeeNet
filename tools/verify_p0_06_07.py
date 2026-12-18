#!/usr/bin/env python3
"""Deterministic local verification for ZeeNet V5 P0-06/P0-07 shift tooling.

Creates a temporary local bare Git remote seeded with this checkout's reviewed
infra/tooling files, then exercises a new-member bootstrap, shared wrapper and
launcher, start-of-shift fast-forward sync, stale-checkout blocking, network
loss and session recovery, dirty/diverged conflict blocking, crashed local
lock busy/expiry recovery, and corrupt lock fail-closed behavior.

The `lifecycle` scenario covers the explicit P0-07 stop/end-shift/recovery
lifecycle: stopping with unpublished changes preserved, end-shift refusal on
dirty/behind/ahead/diverged states without releasing lease/session, clean
end-shift delegating writer-lease release to zn_lease, unexpected-stop
recovery with an expired local lock and `unexpected_recovered` session state,
and corrupt-session fail-closed behavior.

It never contacts GitHub, changes real repository remotes, uses a second
device/member, force-pushes, auto-stashes, auto-deletes changes, or starts
Docker containers. The bootstrap validation runs Docker/Compose config checks
only. Local fixture results are not second-member/device acceptance evidence.
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHIFT_PY = ROOT / "tools" / "zn_shift.py"
LEASE_PY = ROOT / "tools" / "zn_lease.py"
PY = [sys.executable, "-X", "utf8", "-B"]
GIT = "git"

EXIT_OK = 0
EXIT_ERROR = 2
EXIT_OFFLINE = 3
EXIT_CONFLICT = 4
EXIT_STALE = 5
EXIT_LOCK = 6

SEED_ITEMS = (".gitignore", ".gitattributes", "infra", "tools")


def base_env(extra=None):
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
            "GIT_AUTHOR_NAME": "ZeeNet Verify",
            "GIT_AUTHOR_EMAIL": "verify@zeenet.invalid",
            "GIT_COMMITTER_NAME": "ZeeNet Verify",
            "GIT_COMMITTER_EMAIL": "verify@zeenet.invalid",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
        }
    )
    if extra:
        env.update(extra)
    return env


def run(args, cwd=None, env_extra=None, check=True, timeout=120, input_data=None):
    proc = subprocess.run(
        [str(arg) for arg in args],
        cwd=str(cwd) if cwd else None,
        env=base_env(env_extra),
        input=input_data,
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


def git(repo, *args, check=True, input_data=None):
    return run([GIT, "-C", str(repo)] + list(args), check=check, input_data=input_data)


def git_stdout(repo, *args):
    return git(repo, *args)[1].strip()


def git_url(path: Path) -> str:
    return path.resolve().as_posix()


def rev_parse(repo: Path, rev: str) -> str:
    return git_stdout(repo, "rev-parse", rev)


def assert_clean(repo: Path):
    status = git_stdout(repo, "status", "--porcelain=v1", "--untracked-files=all")
    assert status == "", status
    assert git_stdout(repo, "stash", "list") == ""


def parse_kv(text: str) -> dict:
    result = {}
    for token in text.split():
        if "=" in token:
            key, value = token.split("=", 1)
            result[key] = value
    return result


def shift(repo, args, expect=EXIT_OK):
    command = PY + [str(SHIFT_PY)]
    if repo is not None:
        command += ["--repo-dir", str(repo)]
    command += list(args)
    proc, stdout, stderr = run(command, check=False)
    if proc.returncode != expect:
        raise AssertionError(
            "zn_shift %s expected exit %d, got %d\nstdout: %s\nstderr: %s"
            % (" ".join(args), expect, proc.returncode, stdout, stderr)
        )
    return parse_kv(stdout), stdout.strip(), stderr.strip()


def copy_seed(seed: Path) -> None:
    ignore = shutil.ignore_patterns("secrets", "__pycache__", "*.pyc", ".pytest_cache")
    for name in SEED_ITEMS:
        source = ROOT / name
        target = seed / name
        if source.is_dir():
            shutil.copytree(source, target, ignore=ignore)
        else:
            shutil.copy2(source, target)


def make_fixture(tmp: Path):
    remote = tmp / "remote.git"
    remote_url = git_url(remote)
    run([GIT, "init", "--bare", "--initial-branch=main", remote])
    seed = tmp / "seed"
    run([GIT, "init", "--initial-branch=main", seed])
    git(seed, "config", "core.autocrlf", "false")
    copy_seed(seed)
    git(seed, "add", "-A")
    git(seed, "commit", "--quiet", "-m", "fixture: initial main")
    base = rev_parse(seed, "HEAD")
    git(seed, "remote", "add", "origin", remote_url)
    git(seed, "push", "--quiet", "-u", "origin", "main")
    return remote, remote_url, seed, base


def commit_file(repo: Path, filename: str, content: str, message: str) -> str:
    (repo / filename).write_bytes(content.encode("utf-8"))
    git(repo, "add", filename)
    git(repo, "commit", "--quiet", "-m", message)
    return rev_parse(repo, "HEAD")


def find_bash():
    candidates = [shutil.which("bash")]
    if os.name == "nt":
        program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
        for rel in ("Git/bin/bash.exe", "Git/usr/bin/bash.exe"):
            path = Path(program_files) / rel
            if path.exists():
                candidates.append(str(path))
    for candidate in candidates:
        if not candidate:
            continue
        try:
            probe = subprocess.run(
                [candidate, "-c", "exit 0"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if probe.returncode == 0:
            return candidate
    return None


def launcher_checks(clone: Path) -> str:
    details = []
    opencode = shutil.which("opencode")
    if opencode:
        data, out, err = shift(clone, ["launch", "opencode", "--", "--version"])
        del data
        combined = (out + "\n" + err).lower()
        assert "opencode" in combined, combined
        details.append("opencode:version_ok")
    else:
        details.append("opencode:unavailable")
    for name in ("claude", "codex"):
        if shutil.which(name) is None:
            _, out, err = shift(clone, ["launch", name, "--", "--version"], expect=EXIT_ERROR)
            assert "agent command is not available" in err, err
            details.append("%s:missing_exit_2" % name)
        else:
            _, out, err = shift(clone, ["launch", name, "--", "--version"])
            assert (out + err).strip(), name
            details.append("%s:version_ok" % name)
    return ",".join(details)


def create_crashed_lock(repo: Path, ttl: int, operation: str = "sync") -> None:
    code = (
        "import os, sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "import zn_shift\n"
        "lock = zn_shift.ShiftLock(sys.argv[2], sys.argv[4], int(sys.argv[3]))\n"
        "lock.__enter__()\n"
        "os._exit(17)\n"
    )
    proc, _, _ = run(
        [sys.executable, "-X", "utf8", "-B", "-c", code, str(ROOT / "tools"), str(repo), str(ttl), operation],
        check=False,
    )
    assert proc.returncode == 17, proc.returncode


def lease(repo: Path, args, expect=EXIT_OK):
    command = PY + [str(LEASE_PY), "--repo", str(repo), "--remote", "origin"] + list(args)
    proc, stdout, stderr = run(command, check=False)
    if proc.returncode != expect:
        raise AssertionError(
            "zn_lease %s expected exit %d, got %d\nstdout: %s\nstderr: %s"
            % (" ".join(args), expect, proc.returncode, stdout, stderr)
        )
    return stdout, stderr


def lease_json(repo: Path, args, expect=EXIT_OK):
    stdout, stderr = lease(repo, list(args) + ["--json"], expect=expect)
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError("lease JSON unreadable: %s\n%s" % (exc, stderr)) from exc
    assert isinstance(data, dict), data
    return data


def _make_writable_and_retry(func, path, _exc_info):
    try:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
    except OSError:
        pass
    try:
        func(path)
    except OSError:
        pass


def cleanup(path: Path) -> None:
    for _ in range(3):
        try:
            if sys.version_info >= (3, 12):
                shutil.rmtree(path, onexc=_make_writable_and_retry)
            else:
                shutil.rmtree(path, onerror=_make_writable_and_retry)
            return
        except FileNotFoundError:
            return
        except OSError:
            pass


def verify(tmp: Path) -> None:
    remote, remote_url, seed, base0 = make_fixture(tmp)
    print("fixture_setup=PASS local_bare_remote=yes seed_commit_valid=yes")

    # New-member bootstrap: clone, fast-forward state, environment/Docker config validation.
    member = tmp / "member-a"
    data, _, _ = shift(
        None,
        ["bootstrap", "--clone-url", remote_url, "--dest", str(member)],
    )
    assert data.get("bootstrap") == "PASS", data
    assert data.get("sync") == "up-to-date" and data.get("head") == base0, data
    assert data.get("lock_recovered") == "no", data
    assert data.get("validate") == "PASS" and data.get("compose_config") == "ok", data
    assert data.get("platform", "").startswith("linux/"), data
    assert data.get("git") and data.get("python") and data.get("docker") and data.get("compose"), data
    assert rev_parse(member, "HEAD") == base0
    assert git_stdout(member, "symbolic-ref", "--short", "HEAD") == "main"
    assert_clean(member)
    state_path = member / ".zeenet" / "local" / "shift" / "state.json"
    assert state_path.is_file()
    assert json.loads(state_path.read_text(encoding="utf-8"))["sha"] == base0
    for rel in (
        ".zeenet/local/shift/state.json",
        ".zeenet/local/shift/lock.json",
        ".zeenet/local/lease/session.json",
    ):
        assert git(member, "check-ignore", "-q", "--", rel, check=False)[0].returncode == 0
    print(
        "bootstrap_new_member=PASS clone=yes fast_forward_state=clean validate=PASS "
        "compose_config=ok agents=%s"
        % data.get("agents", "unknown")
    )
    print("local_state_ignored=PASS")

    # Bootstrap must refuse a non-empty destination without overwriting/deleting it.
    nonempty = tmp / "nonempty-dest"
    nonempty.mkdir()
    marker = nonempty / "keep.txt"
    marker.write_bytes(b"keep\n")
    _, _, err = shift(
        None,
        ["bootstrap", "--clone-url", remote_url, "--dest", str(nonempty)],
        expect=EXIT_ERROR,
    )
    assert "not empty" in err and marker.read_bytes() == b"keep\n"
    print("bootstrap_nonempty_dest_refused=PASS exit=2 content_preserved=yes")

    # Shared Bash entrypoint and shared agent launcher.
    bash = find_bash()
    if bash:
        proc, out, err = run(
            [bash, "./tools/zn_shift.sh", "status"],
            cwd=member,
            check=False,
        )
        assert proc.returncode == 0, (out, err)
        wrapper_data = parse_kv(out)
        assert wrapper_data.get("status") == "ok" and wrapper_data.get("session_state") == "aligned"
        print("shared_wrapper_entrypoint=PASS")
    else:
        print("shared_wrapper_entrypoint=SKIP(no_bash)")
    launcher_details = launcher_checks(member)
    print("shared_launcher=PASS %s" % launcher_details)

    # Start-of-shift fresh sync is idempotent and keeps the session aligned.
    data, _, _ = shift(member, ["sync"])
    assert data.get("sync") == "up-to-date" and data.get("origin_main") == base0, data
    status_data, _, _ = shift(member, ["status"])
    assert status_data.get("session_state") == "aligned", status_data
    print("start_shift_fresh=PASS session=aligned")

    # Remote advance: --check reports stale (exit 5) without moving HEAD; sync fast-forwards.
    main1 = commit_file(seed, "shift-fixture.txt", "remote advance 1\n", "fixture: remote advance 1")
    git(seed, "push", "--quiet", "origin", "main")
    assert rev_parse(remote, "refs/heads/main") == main1
    data, _, _ = shift(member, ["sync", "--check"], expect=EXIT_STALE)
    assert data.get("sync_check") == "stale", data
    assert data.get("ahead") == "0" and data.get("behind") == "1", data
    assert data.get("head") == base0 and data.get("origin_main") == main1, data
    assert rev_parse(member, "HEAD") == base0
    data, _, _ = shift(member, ["sync"])
    assert data.get("sync") == "fast-forwarded" and data.get("head") == main1, data
    assert rev_parse(member, "HEAD") == main1
    assert_clean(member)
    print("stale_checkout_blocked_check=PASS exit=5 behind=1 head_unchanged=yes")
    print("start_shift_fast_forward=PASS head_matches_origin_main=yes")

    # Network loss: fetch fails cleanly, local session/state stay intact; restoration recovers.
    state_before_offline = state_path.read_bytes()
    offline_remote = tmp / "remote.offline"
    remote.rename(offline_remote)
    try:
        _, out, err = shift(member, ["sync"], expect=EXIT_OFFLINE)
        assert out == ""
        assert "remote unavailable or fetch failed" in err
        assert state_path.read_bytes() == state_before_offline
        assert rev_parse(member, "HEAD") == main1
        assert_clean(member)
        status_data, _, _ = shift(member, ["status"])
        assert status_data.get("session_state") == "aligned", status_data
        main2 = commit_file(seed, "shift-fixture.txt", "remote advance 2\n", "fixture: remote advance 2")
    finally:
        offline_remote.rename(remote)
    git(seed, "push", "--quiet", "origin", "main")
    assert rev_parse(remote, "refs/heads/main") == main2
    data, _, _ = shift(member, ["sync"])
    assert data.get("sync") == "fast-forwarded" and data.get("head") == main2, data
    assert rev_parse(member, "HEAD") == main2
    assert_clean(member)
    assert json.loads(state_path.read_text(encoding="utf-8"))["sha"] == main2
    status_data, _, _ = shift(member, ["status"])
    assert status_data.get("session_state") == "aligned", status_data
    print("network_loss_session_recovery=PASS offline_exit=3 state_preserved=yes recovered=fast-forwarded")

    # Local changes block sync without auto-stash, overwrite, or deletion.
    original = (member / ".gitignore").read_bytes()
    changed = original + b"\n# fixture local change\n"
    (member / ".gitignore").write_bytes(changed)
    state_before_dirty = state_path.read_bytes()
    _, _, err = shift(member, ["sync"], expect=EXIT_CONFLICT)
    assert "local changes are present" in err
    assert (member / ".gitignore").read_bytes() == changed
    assert git_stdout(member, "stash", "list") == ""
    assert state_path.read_bytes() == state_before_dirty
    assert not (member / ".zeenet" / "local" / "shift" / "lock.json").exists()
    print("local_change_conflict=PASS exit=4 content_preserved=yes no_autostash=yes")
    (member / ".gitignore").write_bytes(original)
    assert_clean(member)

    # Diverged local commit blocks sync; no merge/rebase/reset/force-push/deletion.
    other = tmp / "member-b"
    run([GIT, "clone", "--quiet", remote_url, other])
    git(other, "config", "core.autocrlf", "false")
    local_commit = commit_file(other, "local-only.txt", "local commit\n", "fixture: local commit")
    main3 = commit_file(seed, "remote-only.txt", "remote commit\n", "fixture: remote commit")
    git(seed, "push", "--quiet", "origin", "main")
    assert rev_parse(remote, "refs/heads/main") == main3
    _, _, err = shift(other, ["sync"], expect=EXIT_CONFLICT)
    assert "diverged or local commits are unpushed" in err
    assert rev_parse(other, "HEAD") == local_commit
    assert (other / "local-only.txt").read_bytes() == b"local commit\n"
    assert_clean(other)
    assert not (other / "remote-only.txt").exists()
    assert git_stdout(other, "stash", "list") == ""
    assert rev_parse(remote, "refs/heads/main") == main3
    assert not (other / ".zeenet" / "local" / "shift" / "lock.json").exists()
    print("diverged_history_blocked=PASS exit=4 local_commit_preserved=yes remote_unchanged=yes")

    # Simulated process crash leaves an unexpired local lock: sync is busy (exit 6),
    # then after real TTL expiry recovers the lock and fast-forwards without data loss.
    lock_path = member / ".zeenet" / "local" / "shift" / "lock.json"
    state_before_lock = state_path.read_bytes()
    create_crashed_lock(member, 3)
    assert lock_path.is_file()
    lock_meta = json.loads(lock_path.read_text(encoding="utf-8"))
    assert lock_meta["operation"] == "sync" and lock_meta["ttl_seconds"] == 3
    _, _, err = shift(member, ["sync"], expect=EXIT_LOCK)
    assert "local shift operation lock is held" in err
    assert lock_path.is_file()
    assert json.loads(lock_path.read_text(encoding="utf-8"))["lock_id"] == lock_meta["lock_id"]
    assert state_path.read_bytes() == state_before_lock
    assert rev_parse(member, "HEAD") == main2
    print("crash_lock_busy=PASS exit=6 lock_preserved=yes")
    wait_seconds = float(lock_meta["expires_at"]) - time.time() + 0.25
    if wait_seconds > 0:
        time.sleep(wait_seconds)
    data, _, _ = shift(member, ["sync"])
    assert data.get("lock_recovered") == "yes", data
    assert data.get("sync") == "fast-forwarded" and data.get("head") == main3, data
    assert not lock_path.exists()
    assert rev_parse(member, "HEAD") == main3
    assert_clean(member)
    status_data, _, _ = shift(member, ["status"])
    assert status_data.get("session_state") == "aligned", status_data
    print("crash_lock_expiry_recovery=PASS recovered=yes sync=fast-forwarded head_matches_origin_main=yes")

    # Corrupt local lock fails closed (exit 2) and is not silently overwritten.
    state_before_corrupt = state_path.read_bytes()
    lock_path.write_bytes(b"{not-json\n")
    _, _, err = shift(member, ["sync"], expect=EXIT_ERROR)
    assert "local shift lock is malformed" in err
    assert lock_path.read_bytes() == b"{not-json\n"
    assert state_path.read_bytes() == state_before_corrupt
    assert rev_parse(member, "HEAD") == main3
    lock_path.unlink()
    assert_clean(member)
    print("corrupt_lock_fails_closed=PASS exit=2")

    assert rev_parse(remote, "refs/heads/main") == main3
    print("scope=local_temp_fixture_only github_mutation=no second_device_evidence=not_claimed")


def verify_lifecycle(tmp: Path) -> None:
    remote, remote_url, seed, base0 = make_fixture(tmp)
    member = tmp / "member-a"
    run([GIT, "clone", "--quiet", remote_url, member])
    git(member, "config", "core.autocrlf", "false")
    data, _, _ = shift(member, ["sync"])
    assert data.get("sync") == "up-to-date" and data.get("head") == base0, data
    state_path = member / ".zeenet" / "local" / "shift" / "state.json"
    session_path = member / ".zeenet" / "local" / "shift" / "session.json"
    lock_path = member / ".zeenet" / "local" / "shift" / "lock.json"
    lease_session_path = member / ".zeenet" / "local" / "lease" / "session.json"
    status_data, _, _ = shift(member, ["status"])
    assert status_data.get("session") == "active" and status_data.get("worktree") == "clean", status_data
    print("lifecycle_fixture_setup=PASS remote=local_bare session=active")

    # Writer lease held while the shift session is active.
    acquired = lease_json(member, ["acquire", "--owner", "writer-a", "--ttl", "600"])
    assert acquired.get("result") == "PASS" and acquired["lease"]["base_sha"] == base0, acquired
    assert lease_session_path.is_file()
    assert lease_json(member, ["status"]).get("status") == "active"
    print("lifecycle_writer_lease_acquired=PASS owner=writer-a")

    # Explicit stop preserves unpublished files and leaves the writer lease untouched.
    ignore_path = member / ".gitignore"
    original_ignore = ignore_path.read_bytes()
    changed_ignore = original_ignore + b"\n# unpublished local change\n"
    ignore_path.write_bytes(changed_ignore)
    untracked = member / "unpublished-note.txt"
    untracked.write_bytes(b"keep unpublished work\n")
    status_data, _, _ = shift(member, ["status"])
    assert status_data.get("worktree") == "dirty" and status_data.get("changed_files") == "2", status_data
    assert status_data.get("session") == "active", status_data
    data, _, _ = shift(member, ["stop"])
    assert data.get("stop") == "PASS" and data.get("session") == "stopped", data
    assert data.get("unpublished") == "yes" and data.get("changed_files") == "2", data
    assert data.get("preserved") == "yes", data
    assert ignore_path.read_bytes() == changed_ignore
    assert untracked.read_bytes() == b"keep unpublished work\n"
    assert git_stdout(member, "stash", "list") == ""
    assert not lock_path.exists()
    session_doc = json.loads(session_path.read_text(encoding="utf-8"))
    assert session_doc["state"] == "stopped" and session_doc["stop_reason"] == "normal", session_doc
    assert lease_json(member, ["status"]).get("status") == "active"
    assert lease_session_path.is_file()
    data, _, _ = shift(member, ["stop"])
    assert data.get("session") == "already_stopped" and data.get("preserved") == "yes", data
    print("shift_stop_preserves_unpublished=PASS files=2 lease=untouched autostash=no")

    # Clean up fixture files, restart session, then exercise end-shift refusals.
    ignore_path.write_bytes(original_ignore)
    untracked.unlink()
    assert_clean(member)
    data, _, _ = shift(member, ["sync"])
    assert data.get("sync") == "up-to-date", data
    status_data, _, _ = shift(member, ["status"])
    assert status_data.get("session") == "active" and status_data.get("worktree") == "clean", status_data
    ignore_path.write_bytes(changed_ignore)
    untracked.write_bytes(b"keep unpublished work\n")
    active_session_before = session_path.read_bytes()
    _, _, err = shift(member, ["end-shift"], expect=EXIT_CONFLICT)
    assert "unpublished local changes are present" in err, err
    assert ignore_path.read_bytes() == changed_ignore
    assert untracked.read_bytes() == b"keep unpublished work\n"
    assert git_stdout(member, "stash", "list") == ""
    assert session_path.read_bytes() == active_session_before
    assert lease_session_path.is_file()
    assert lease_json(member, ["status"]).get("status") == "active"
    assert not lock_path.exists()
    print("end_shift_dirty_refused=PASS exit=4 files_preserved=yes lease_session_untouched=yes")

    ignore_path.write_bytes(original_ignore)
    untracked.unlink()
    assert_clean(member)

    # Behind origin/main: end-shift exits stale without releasing lease/session.
    main4 = commit_file(seed, "shift-fixture.txt", "remote advance 4\n", "fixture: remote advance 4")
    git(seed, "push", "--quiet", "origin", "main")
    _, _, err = shift(member, ["end-shift"], expect=EXIT_STALE)
    assert "behind origin/main" in err, err
    assert rev_parse(member, "HEAD") == base0
    assert session_path.read_bytes() == active_session_before
    assert lease_session_path.is_file()
    assert lease_json(member, ["status"]).get("status") == "active"
    assert not lock_path.exists()
    data, _, _ = shift(member, ["sync"])
    assert data.get("sync") == "fast-forwarded" and data.get("head") == main4, data
    status_data, _, _ = shift(member, ["status"])
    assert status_data.get("session") == "active" and status_data.get("session_state") == "aligned", status_data
    print("end_shift_stale_refused=PASS exit=5 head_unchanged=yes lease_session_untouched=yes")

    # Ahead (unpublished local commit): end-shift refuses without release.
    local_commit = commit_file(member, "local-only.txt", "local unpublished\n", "fixture: unpublished local commit")
    active_session_before = session_path.read_bytes()
    _, _, err = shift(member, ["end-shift"], expect=EXIT_CONFLICT)
    assert "local commits are unpushed" in err, err
    assert rev_parse(member, "HEAD") == local_commit
    assert (member / "local-only.txt").read_bytes() == b"local unpublished\n"
    assert session_path.read_bytes() == active_session_before
    assert lease_session_path.is_file()
    assert lease_json(member, ["status"]).get("status") == "active"
    assert not lock_path.exists()
    print("end_shift_ahead_refused=PASS exit=4 local_commit_preserved=yes lease_session_untouched=yes")

    # Diverged history: end-shift refuses without reset/stash/lease release.
    main5 = commit_file(seed, "remote-only.txt", "remote advance 5\n", "fixture: remote advance 5")
    git(seed, "push", "--quiet", "origin", "main")
    _, _, err = shift(member, ["end-shift"], expect=EXIT_CONFLICT)
    assert "history has diverged" in err, err
    assert rev_parse(member, "HEAD") == local_commit
    assert (member / "local-only.txt").read_bytes() == b"local unpublished\n"
    assert session_path.read_bytes() == active_session_before
    assert lease_session_path.is_file()
    assert lease_json(member, ["status"]).get("status") == "active"
    assert git_stdout(member, "stash", "list") == ""
    assert not lock_path.exists()
    print("end_shift_diverged_refused=PASS exit=4 no_reset_or_stash=yes lease_session_untouched=yes")

    # Fixture reset to clean synced state, then clean end-shift releases lease and stops session.
    git(member, "reset", "--hard", main5)
    assert_clean(member)
    data, _, _ = shift(member, ["sync"])
    assert data.get("sync") == "up-to-date" and data.get("head") == main5, data
    data, _, _ = shift(member, ["end-shift"])
    assert data.get("end_shift") == "PASS" and data.get("worktree") == "clean", data
    assert data.get("head") == main5 and data.get("origin_main") == main5, data
    assert data.get("session") == "stopped" and data.get("lease_released") == "released", data
    assert not lease_session_path.exists()
    assert lease_json(member, ["status"]).get("status") == "released"
    session_doc = json.loads(session_path.read_text(encoding="utf-8"))
    assert session_doc["state"] == "stopped" and session_doc["stop_reason"] == "normal", session_doc
    assert not lock_path.exists()
    assert rev_parse(remote, "refs/heads/main") == main5
    print("end_shift_clean_releases_lease=PASS lease=released session=stopped worktree=clean")

    data, _, _ = shift(member, ["end-shift"])
    assert data.get("end_shift") == "PASS" and data.get("lease_released") == "none", data
    assert data.get("session") == "already_stopped", data
    print("end_shift_idempotent=PASS lease_session=none session=already_stopped")

    # Unexpected stop: expired local lock + active session recovered to unexpected_recovered,
    # preserving files and leaving an active writer lease untouched.
    acquired = lease_json(member, ["acquire", "--owner", "writer-a", "--ttl", "600"])
    assert acquired.get("result") == "PASS" and acquired["lease"]["base_sha"] == main5, acquired
    data, _, _ = shift(member, ["sync"])
    assert data.get("sync") == "up-to-date", data
    status_data, _, _ = shift(member, ["status"])
    assert status_data.get("session") == "active", status_data
    ignore_path.write_bytes(changed_ignore)
    untracked.write_bytes(b"recover keep me\n")
    create_crashed_lock(member, 1, "stop")
    assert lock_path.is_file()
    lock_meta = json.loads(lock_path.read_text(encoding="utf-8"))
    assert lock_meta["operation"] == "stop" and lock_meta["ttl_seconds"] == 1, lock_meta
    _, _, err = shift(member, ["recover"], expect=EXIT_LOCK)
    assert "local shift operation lock is held" in err, err
    assert lock_path.is_file() and lock_path.read_text(encoding="utf-8").strip()
    assert json.loads(session_path.read_text(encoding="utf-8"))["state"] == "active"
    assert ignore_path.read_bytes() == changed_ignore
    wait_seconds = float(lock_meta["expires_at"]) - time.time() + 0.25
    if wait_seconds > 0:
        time.sleep(wait_seconds)
    data, _, _ = shift(member, ["recover"])
    assert data.get("recover") == "PASS" and data.get("lock_recovered") == "yes", data
    assert data.get("session_recovered") == "yes" and data.get("session") == "stopped", data
    assert data.get("unpublished") == "yes" and data.get("changed_files") == "2", data
    assert data.get("preserved") == "yes", data
    assert ignore_path.read_bytes() == changed_ignore
    assert untracked.read_bytes() == b"recover keep me\n"
    assert git_stdout(member, "stash", "list") == ""
    assert not lock_path.exists()
    session_doc = json.loads(session_path.read_text(encoding="utf-8"))
    assert session_doc["state"] == "stopped" and session_doc["stop_reason"] == "unexpected_recovered", session_doc
    assert lease_json(member, ["status"]).get("status") == "active"
    assert lease_session_path.is_file()
    print("unexpected_stop_recovery=PASS lock_expired=yes session=unexpected_recovered files_preserved=yes lease=untouched")

    # Corrupt local session fails closed and preserves the corrupted file for inspection.
    corrupt = b"{not-json\n"
    session_path.write_bytes(corrupt)
    _, _, err = shift(member, ["status"], expect=EXIT_ERROR)
    assert "local shift session is malformed" in err, err
    assert session_path.read_bytes() == corrupt
    _, _, err = shift(member, ["stop"], expect=EXIT_ERROR)
    assert "local shift session is malformed" in err, err
    assert session_path.read_bytes() == corrupt
    assert not lock_path.exists()
    assert rev_parse(member, "HEAD") == main5
    print("corrupt_session_fails_closed=PASS exit=2 file_preserved=yes")

    assert rev_parse(remote, "refs/heads/main") == main5
    print("lifecycle_scope=local_temp_fixture_only github_mutation=no second_device_evidence=not_claimed")


def main() -> int:
    only = None
    args = sys.argv[1:]
    if args:
        if len(args) == 2 and args[0] == "--only" and args[1] in ("all", "legacy", "lifecycle"):
            only = args[1]
        else:
            print("usage: verify_p0_06_07.py [--only all|legacy|lifecycle]", file=sys.stderr)
            return 2
    tmp = Path(tempfile.mkdtemp(prefix="zn-p0607-"))
    failed = None
    try:
        if only == "lifecycle":
            verify_lifecycle(tmp)
        elif only == "legacy":
            verify(tmp)
        else:
            verify(tmp)
            lifecycle_tmp = tmp / "lifecycle"
            lifecycle_tmp.mkdir()
            verify_lifecycle(lifecycle_tmp)
    except Exception as exc:  # noqa: BLE001 - report concise failure without temp path
        failed = exc
    finally:
        cleanup(tmp)
    if failed is not None:
        detail = str(failed)
        for variant in {str(tmp), tmp.as_posix(), str(tmp).replace("\\", "/")}:
            detail = detail.replace(variant, "<tmp>")
        print("P0-06/P0-07 local shift verification: FAIL")
        print("%s: %s" % (type(failed).__name__, detail))
        return 1
    print("P0-06/P0-07 local shift verification: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
