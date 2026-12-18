#!/usr/bin/env python3
"""Deterministic local verification for ZeeNet V5 P0-06/P0-07 shift tooling.

Creates a temporary local bare Git remote seeded with this checkout's reviewed
infra/tooling files, then exercises a new-member bootstrap, shared wrapper and
launcher, start-of-shift fast-forward sync, stale-checkout blocking, network
loss and session recovery, dirty/diverged conflict blocking, crashed local
lock busy/expiry recovery, and corrupt lock fail-closed behavior.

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


def create_crashed_lock(repo: Path, ttl: int) -> None:
    code = (
        "import os, sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "import zn_shift\n"
        "lock = zn_shift.ShiftLock(sys.argv[2], 'sync', int(sys.argv[3]))\n"
        "lock.__enter__()\n"
        "os._exit(17)\n"
    )
    proc, _, _ = run(
        [sys.executable, "-X", "utf8", "-B", "-c", code, str(ROOT / "tools"), str(repo), str(ttl)],
        check=False,
    )
    assert proc.returncode == 17, proc.returncode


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


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="zn-p0607-"))
    failed = None
    try:
        verify(tmp)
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
