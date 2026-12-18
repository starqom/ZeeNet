#!/usr/bin/env python3
"""Deterministic local verification for the ZeeNet V5 P0-05 writer lease.

Runs only against a temporary local bare Git remote and temporary clones; it
never contacts GitHub, mutates the real repository's remotes, or starts Docker.
It proves the local lease/guard protocol (acquisition, CAS conflict, session
binding, stale-base blocking, renewal, release, expiry/recovery, concurrent
acquisition, and fail-closed parsing). It is NOT a second-member GitHub viewer
test or an unauthorized-push rejection test.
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
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEASE_PY = ROOT / "tools" / "zn_lease.py"
LEASE_SH = ROOT / "tools" / "zn_lease.sh"
PY = [sys.executable, "-X", "utf8", "-B"]
GIT = "git"

EXIT_OK = 0
EXIT_ERROR = 2
EXIT_CONFLICT = 4
EXIT_EXPIRED = 5
EXIT_STALE = 6
EXIT_MISMATCH = 7

SCHEMA = "zeenet-lease-v1"
LEASE_REF = "refs/heads/zeenet/lease"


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
            "ZN_LEASE_OWNER",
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


def run(args, cwd=None, env_extra=None, input_data=None, check=True, timeout=90):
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


def parse_ts(value: str) -> float:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc).timestamp()


def is_uuid(value) -> bool:
    if not isinstance(value, str):
        return False
    try:
        return str(uuid.UUID(value)) == value
    except ValueError:
        return False


def lease_cmd(repo: Path, args: list):
    return PY + [str(LEASE_PY), "--repo", str(repo)] + list(args)


def lease(repo: Path, args: list, expect: int = 0, env_extra=None):
    proc, stdout, stderr = run(lease_cmd(repo, args), env_extra=env_extra, check=False)
    if proc.returncode != expect:
        raise AssertionError(
            "zn_lease %s expected exit %d, got %d\nstdout: %s\nstderr: %s"
            % (" ".join(args), expect, proc.returncode, stdout, stderr)
        )
    data = None
    if "--json" in args and proc.returncode == 0:
        data = json.loads(stdout)
    return data, stdout.strip(), stderr.strip()


def clone(tmp: Path, remote: Path, name: str) -> Path:
    target = tmp / name
    run([GIT, "clone", "--quiet", git_url(remote), target])
    git(target, "config", "core.autocrlf", "false")
    return target


def init_fixture(tmp: Path):
    remote = tmp / "remote.git"
    remote_url = git_url(remote)
    run([GIT, "init", "--bare", "--initial-branch=main", remote])
    seed = tmp / "seed"
    run([GIT, "init", "--initial-branch=main", seed])
    git(seed, "config", "core.autocrlf", "false")
    (seed / ".gitignore").write_bytes(b".zeenet/local/\n")
    (seed / "README.md").write_bytes(b"# P0-05 local writer-lease verification fixture\n")
    git(seed, "add", ".gitignore", "README.md")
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


def remote_lease(remote: Path):
    proc = git(remote, "rev-parse", "--verify", LEASE_REF + "^{commit}", check=False)
    if proc[0].returncode != 0:
        return None, None, None
    commit = proc[1].strip()
    show = git(remote, "show", "%s:lease.json" % commit)
    raw = show[1]
    names = git_stdout(remote, "ls-tree", "-r", "--name-only", LEASE_REF)
    return commit, json.loads(raw), raw


def assert_lease_shape(data: dict, owner: str, base_sha: str):
    lease_obj = data.get("lease")
    assert isinstance(lease_obj, dict), data
    assert lease_obj["schema"] == SCHEMA, lease_obj
    assert lease_obj["owner"] == owner, lease_obj
    assert lease_obj["state"] == "active", lease_obj
    assert lease_obj["branch"] == "main", lease_obj
    assert lease_obj["base_sha"] == base_sha, lease_obj
    assert is_uuid(lease_obj["lease_id"]), lease_obj
    assert is_uuid(lease_obj["session_id"]), lease_obj
    assert lease_obj["device_id"].startswith("dev-") and is_uuid(lease_obj["device_id"][4:]), lease_obj
    assert 1 <= lease_obj["ttl_seconds"] <= 86400, lease_obj
    assert parse_ts(lease_obj["expires_at"]) > parse_ts(lease_obj["acquired_at"]), lease_obj
    assert lease_obj["released_at"] is None, lease_obj
    return lease_obj


def _make_writable_and_retry(func, path, _exc_info):
    try:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
    except OSError:
        pass
    try:
        func(path)
    except OSError:
        pass


def push_raw_lease(repo: Path, remote: Path, payload: bytes, parent: str, message: str) -> str:
    blob = git(repo, "hash-object", "-w", "--stdin", input_data=payload)[1].strip()
    tree = git(repo, "mktree", input_data=("100644 blob %s\tlease.json\n" % blob).encode("ascii"))[1].strip()
    commit = git(repo, "commit-tree", tree, "-p", parent, "-m", message)[1].strip()
    git(repo, "push", "--quiet", "origin", "%s:%s" % (commit, LEASE_REF))
    return commit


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
            time.sleep(0.2)
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, ignore_errors=True, onexc=_make_writable_and_retry)
    else:
        shutil.rmtree(path, ignore_errors=True, onerror=_make_writable_and_retry)


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="zn-p005-"))
    try:
        # The real repository's ignored state rules must cover lease local state.
        for rel in (".zeenet/local/lease/device.json", ".zeenet/local/lease/session.json"):
            proc, _, _ = run([GIT, "check-ignore", "-q", rel], cwd=ROOT, check=False)
            assert proc.returncode == 0, rel
        print("local_state_ignored=PASS")

        remote, remote_url, seed, base0 = init_fixture(tmp)
        clone_a = clone(tmp, remote, "clone-a")
        clone_b = clone(tmp, remote, "clone-b")
        clone_c = clone(tmp, remote, "clone-c")
        assert rev_parse(clone_a, "origin/main") == rev_parse(clone_b, "origin/main") == base0
        assert remote_lease(remote)[0] is None
        print("fixture_setup=PASS local_bare_remote=yes lease_absent=yes")

        data, out, _ = lease(clone_a, ["status", "--json"])
        assert data["status"] == "none" and data["origin_main"] == base0 and data["lease"] is None
        print("baseline_status=PASS state=none")

        # Shared wrapper works identically (Bash + Python wrapper, no agent-specific path).
        bash = shutil.which("bash")
        if bash and LEASE_SH.exists():
            probe = subprocess.run(
                [bash, "-c", 'test -f "$1"', "_", str(LEASE_SH)],
                env=base_env(),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            if probe.returncode == 0:
                proc, stdout, stderr = run(
                    [bash, str(LEASE_SH), "--repo", str(clone_b), "status", "--json"], check=False
                )
                assert proc.returncode == 0, stderr
                wrapped = json.loads(stdout)
                assert wrapped["status"] == "none" and wrapped["origin_main"] == base0
                print("shared_wrapper_entrypoint=PASS")
            else:
                print("shared_wrapper_entrypoint=SKIP(bash_cannot_access_workspace_path)")
        else:
            print("shared_wrapper_entrypoint=SKIP(no_bash)")

        # Invalid input is rejected before any lease exists.
        lease(clone_a, ["acquire", "--owner", "bad/handle", "--ttl", "60"], expect=EXIT_ERROR)
        lease(clone_a, ["acquire", "--owner", "dev-alpha", "--ttl", "0"], expect=EXIT_ERROR)
        lease(clone_a, ["acquire", "--owner", "dev-alpha", "--ttl", "86401"], expect=EXIT_ERROR)
        assert remote_lease(remote)[0] is None
        print("invalid_inputs_rejected=PASS exit=2")

        # Acquire by user A on base main; verify branch contents and public-safety.
        acquired, _, _ = lease(
            clone_a, ["acquire", "--owner", "dev-alpha", "--ttl", "120", "--json"]
        )
        lease_a = assert_lease_shape(acquired, "dev-alpha", base0)
        remote_commit, remote_payload, remote_raw = remote_lease(remote)
        assert remote_commit == acquired["lease_commit"]
        assert remote_payload == lease_a
        assert remote_raw.rstrip("\n").endswith("}") and "\r" not in remote_raw
        assert list(git_stdout(remote, "show", "--name-only", "--format=", LEASE_REF).splitlines()) == ["lease.json"]
        assert "\\" not in remote_raw and "C:/" not in remote_raw and "@" not in remote_raw
        assert set(json.loads(remote_raw).keys()) == {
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
        commit_ident = git_stdout(remote, "show", "-s", "--format=%an%n%ae%n%cn%n%ce", LEASE_REF).splitlines()
        assert commit_ident == ["ZeeNet Lease", "lease@zeenet.invalid", "ZeeNet Lease", "lease@zeenet.invalid"]
        session_path = clone_a / ".zeenet/local/lease/session.json"
        assert session_path.exists()
        local_session = json.loads(session_path.read_text(encoding="utf-8"))
        assert local_session["lease_id"] == lease_a["lease_id"] and local_session["session_id"] == lease_a["session_id"]
        assert git(clone_a, "check-ignore", "-q", ".zeenet/local/lease/session.json")[0].returncode == 0
        print("acquire=PASS schema=zeenet-lease-v1 base_matches_main=yes lease_blob_lf_only=yes")

        guard, _, _ = lease(clone_a, ["guard", "--json"])
        assert guard["result"] == "PASS" and guard["base_sha"] == base0 and guard["origin_main"] == base0

        # Reader/outside-shift and second-session controls: no session, wrong session, same owner elsewhere.
        _, _, err = lease(clone_b, ["acquire", "--owner", "dev-beta", "--ttl", "60"], expect=EXIT_CONFLICT)
        assert "held by dev-alpha" in err
        lease(clone_b, ["acquire", "--owner", "dev-alpha", "--ttl", "60"], expect=EXIT_CONFLICT)
        clone_a2 = clone(tmp, remote, "clone-a2")
        lease(clone_a2, ["acquire", "--owner", "dev-alpha", "--ttl", "60"], expect=EXIT_CONFLICT)
        assert remote_lease(remote)[0] == remote_commit
        print("second_writer_and_same_owner_second_session_conflict=PASS exit=4")

        lease(clone_b, ["guard", "--json"], expect=EXIT_MISMATCH)
        lease(clone_b, ["renew", "--ttl", "60", "--json"], expect=EXIT_MISMATCH)
        lease(clone_b, ["release", "--json"], expect=EXIT_MISMATCH)
        status_b, _, _ = lease(clone_b, ["status", "--json"])
        assert status_b["status"] == "active" and status_b["lease"]["owner"] == "dev-alpha"
        assert remote_lease(remote)[0] == remote_commit
        print("outside_shift_control=PASS guard=7 renew=7 release=7 lease_unchanged=yes")

        # Renewal extends expiry and keeps the holder active.
        renewed, _, _ = lease(clone_a, ["renew", "--ttl", "120", "--json"])
        assert renewed["lease"]["lease_id"] == lease_a["lease_id"]
        assert renewed["lease"]["owner"] == "dev-alpha"
        assert parse_ts(renewed["lease"]["expires_at"]) > parse_ts(lease_a["expires_at"])
        lease_a = renewed["lease"]
        guard, _, _ = lease(clone_a, ["guard", "--json"])
        assert guard["result"] == "PASS"
        print("renew_and_guard=PASS")

        # Stale publication: A prepares local work, C advances origin/main independently.
        local_writer_commit = commit_file(
            clone_a, "writer-change.txt", "writer change based on stale main\n", "fixture: writer change"
        )
        assert local_writer_commit != base0
        main1 = commit_file(
            clone_c, "external-change.txt", "external advance\n", "fixture: external main advance"
        )
        git(clone_c, "push", "--quiet", "origin", "main")
        assert rev_parse(remote, "refs/heads/main") == main1

        _, _, err = lease(clone_a, ["guard", "--json"], expect=EXIT_STALE)
        assert "stale base" in err
        assert rev_parse(remote, "refs/heads/main") == main1
        assert "writer-change.txt" not in git_stdout(remote, "ls-tree", "-r", "--name-only", "main").splitlines()
        lease(clone_a, ["renew", "--base-sha", base0, "--ttl", "120", "--json"], expect=EXIT_STALE)
        print("stale_publication_blocked=PASS exit=6 remote_main_unchanged=yes wrong_base_rejected=yes")

        # Sync/rebase onto new main, checkpoint the lease base explicitly, then publish.
        git(clone_a, "pull", "--quiet", "--rebase", "origin", "main")
        assert git(clone_a, "merge-base", "--is-ancestor", main1, "HEAD", check=False)[0].returncode == 0
        head_after_sync = rev_parse(clone_a, "HEAD")
        assert head_after_sync != main1
        checkpoint, _, _ = lease(clone_a, ["renew", "--base-sha", main1, "--ttl", "120", "--json"])
        assert checkpoint["lease"]["base_sha"] == main1 and checkpoint["lease"]["lease_id"] == lease_a["lease_id"]
        guard, _, _ = lease(clone_a, ["guard", "--json"])
        assert guard["result"] == "PASS" and guard["origin_main"] == main1
        git(clone_a, "push", "--quiet", "origin", "main")
        main2 = rev_parse(remote, "refs/heads/main")
        assert main2 == head_after_sync
        lease(clone_a, ["guard", "--json"], expect=EXIT_STALE)
        checkpoint2, _, _ = lease(clone_a, ["renew", "--base-sha", main2, "--ttl", "120", "--json"])
        assert checkpoint2["lease"]["base_sha"] == main2
        guard, _, _ = lease(clone_a, ["guard", "--json"])
        assert guard["result"] == "PASS" and guard["origin_main"] == main2
        print("sync_renew_guard_publish=PASS")

        # Release and simulated crash-retry (remote already released, local session retained).
        session_saved = (clone_a / ".zeenet/local/lease/session.json").read_bytes()
        released, _, _ = lease(clone_a, ["release", "--json"])
        assert released["already_released"] is False and released["lease"]["state"] == "released"
        assert released["lease"]["released_at"] is not None
        assert not (clone_a / ".zeenet/local/lease/session.json").exists()
        (clone_a / ".zeenet/local/lease/session.json").write_bytes(session_saved)
        retry, _, _ = lease(clone_a, ["release", "--json"])
        assert retry["already_released"] is True and retry["lease"]["state"] == "released"
        assert not (clone_a / ".zeenet/local/lease/session.json").exists()
        lease(clone_a, ["guard", "--json"], expect=EXIT_MISMATCH)
        print("release_and_crash_retry=PASS already_released=yes post_release_guard=7")

        # Expiry: active lease blocks others; renewal extends; after real TTL expiry guard/renew block.
        acquired_b, _, _ = lease(
            clone_b, ["acquire", "--owner", "dev-beta", "--ttl", "5", "--json"]
        )
        lease_b = assert_lease_shape(acquired_b, "dev-beta", main2)
        renewed_b, _, _ = lease(clone_b, ["renew", "--ttl", "5", "--json"])
        assert renewed_b["lease"]["lease_id"] == lease_b["lease_id"]
        expiry = parse_ts(renewed_b["lease"]["expires_at"])
        guard_b, _, _ = lease(clone_b, ["guard", "--json"])
        assert guard_b["result"] == "PASS"
        lease(clone_a, ["acquire", "--owner", "dev-alpha", "--ttl", "60", "--json"], expect=EXIT_CONFLICT)
        print("active_lease_blocks_other_writer=PASS exit=4")

        wait_seconds = expiry - time.time() + 0.35
        if wait_seconds > 0:
            time.sleep(wait_seconds)
        expired_status, _, _ = lease(clone_a, ["status", "--json"])
        assert expired_status["status"] == "expired" and expired_status["active"] is False
        assert expired_status["expired"] is True and expired_status["lease"]["lease_id"] == lease_b["lease_id"]
        _, _, err = lease(clone_b, ["guard", "--json"], expect=EXIT_EXPIRED)
        assert "expired" in err
        lease(clone_b, ["renew", "--ttl", "4", "--json"], expect=EXIT_EXPIRED)
        print("lease_expiry_blocks_publication=PASS exit=5")

        # Expired takeover records recovery metadata; previous holder cannot release the new lease.
        acquired_a, _, _ = lease(
            clone_a, ["acquire", "--owner", "dev-alpha", "--ttl", "120", "--json"]
        )
        lease_a2 = assert_lease_shape(acquired_a, "dev-alpha", main2)
        recovery = acquired_a["recovered_previous"]
        assert recovery["mode"] == "expired" and recovery["reason"] == "lease-expired"
        assert recovery["previous_lease_id"] == lease_b["lease_id"]
        assert recovery["previous_owner"] == "dev-beta"
        assert recovery["previous_expires_at"] == renewed_b["lease"]["expires_at"]
        assert lease_a2["lease_id"] != lease_b["lease_id"]
        lease(clone_b, ["guard", "--json"], expect=EXIT_MISMATCH)
        lease(clone_b, ["release", "--json"], expect=EXIT_MISMATCH)
        assert remote_lease(remote)[1]["owner"] == "dev-alpha"
        print("expired_lease_recovery=PASS mode=expired previous_holder_locked_out=yes")

        # Break-glass: active lease cannot be stolen without --force; invalid reason rejected.
        _, _, err = lease(
            clone_b, ["recover", "--owner", "dev-beta", "--reason", "handoff", "--json"], expect=EXIT_CONFLICT
        )
        assert "--force" in err
        lease(
            clone_b, ["recover", "--owner", "dev-beta", "--reason", "   ", "--json"], expect=EXIT_ERROR
        )
        lease(
            clone_b, ["recover", "--owner", "dev-beta", "--reason", "bad\x07reason", "--json"], expect=EXIT_ERROR
        )
        lease(
            clone_b, ["recover", "--owner", "dev-beta", "--reason", "bad\x7freason", "--json"], expect=EXIT_ERROR
        )
        lease(
            clone_b, ["recover", "--owner", "dev-beta", "--reason", "bad\treason", "--json"], expect=EXIT_ERROR
        )
        lease(
            clone_b, ["recover", "--owner", "dev-beta", "--reason", "bad\nreason", "--json"], expect=EXIT_ERROR
        )
        lease(
            clone_b, ["recover", "--owner", "dev-beta", "--reason", "bad\u202ereason", "--json"], expect=EXIT_ERROR
        )
        forced, _, _ = lease(
            clone_b,
            [
                "recover",
                "--owner",
                "dev-beta",
                "--reason",
                "  break-glass:   stuck shift handoff  ",
                "--force",
                "--ttl",
                "60",
                "--json",
            ],
        )
        lease_b2 = assert_lease_shape(forced, "dev-beta", main2)
        frec = forced["recovered_previous"]
        assert frec["mode"] == "forced-active"
        assert frec["reason"] == "break-glass: stuck shift handoff"
        assert frec["previous_lease_id"] == lease_a2["lease_id"] and frec["previous_owner"] == "dev-alpha"
        assert lease_b2["lease_id"] != lease_a2["lease_id"]
        lease(clone_a, ["guard", "--json"], expect=EXIT_MISMATCH)
        lease(clone_a, ["release", "--json"], expect=EXIT_MISMATCH)
        assert remote_lease(remote)[1]["owner"] == "dev-beta"
        guard_b2, _, _ = lease(clone_b, ["guard", "--json"])
        assert guard_b2["result"] == "PASS"
        print("forced_recovery=PASS mode=forced-active previous_holder_locked_out=yes")

        released_b, _, _ = lease(clone_b, ["release", "--json"])
        assert released_b["lease"]["state"] == "released"
        print("release_after_recovery=PASS")

        # Concurrent acquisition from two separate clones: exactly one CAS winner.
        racer1 = clone(tmp, remote, "racer-1")
        racer2 = clone(tmp, remote, "racer-2")
        p1 = subprocess.Popen(
            lease_cmd(racer1, ["acquire", "--owner", "dev-racer-1", "--ttl", "120", "--json"]),
            env=base_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        p2 = subprocess.Popen(
            lease_cmd(racer2, ["acquire", "--owner", "dev-racer-2", "--ttl", "120", "--json"]),
            env=base_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        out1, err1 = p1.communicate(timeout=90)
        out2, err2 = p2.communicate(timeout=90)
        results = [
            (p1.returncode, out1.decode("utf-8", "replace"), err1.decode("utf-8", "replace"), racer1),
            (p2.returncode, out2.decode("utf-8", "replace"), err2.decode("utf-8", "replace"), racer2),
        ]
        assert sorted(r[0] for r in results) == [EXIT_OK, EXIT_CONFLICT], results
        winners = [r for r in results if r[0] == EXIT_OK]
        losers = [r for r in results if r[0] == EXIT_CONFLICT]
        assert len(winners) == 1 and len(losers) == 1
        winner_data = json.loads(winners[0][1])
        winner_lease = winner_data["lease"]
        remote_payload = remote_lease(remote)[1]
        assert remote_payload["lease_id"] == winner_lease["lease_id"]
        assert remote_payload["owner"] == winner_lease["owner"]
        guard_w, _, _ = lease(winners[0][3], ["guard", "--json"])
        assert guard_w["result"] == "PASS"
        lease(losers[0][3], ["guard", "--json"], expect=EXIT_MISMATCH)
        lease(losers[0][3], ["release", "--json"], expect=EXIT_MISMATCH)
        lease(winners[0][3], ["release", "--json"])
        print("concurrent_acquire_race=PASS successes=1 conflicts=1 lease_consistent=yes")

        # Malformed local state must fail cleanly with exit 2, never an uncaught traceback.
        local_state = clone_c / ".zeenet/local/lease"
        local_state.mkdir(parents=True, exist_ok=True)
        (local_state / "session.json").write_bytes(b"\xff\xfe\n")
        lease(clone_c, ["guard", "--json"], expect=EXIT_ERROR)
        (local_state / "session.json").write_text(json.dumps({"lease_id": "x", "owner": "x"}), encoding="utf-8")
        (local_state / "device.json").write_bytes(b"\xff\xfe\n")
        lease(clone_c, ["guard", "--json"], expect=EXIT_ERROR)
        print("corrupt_local_state_fails_cleanly=PASS exit=2")

        # Corrupt lease content in the temporary remote must fail closed, not overwrite main.
        released_commit, released_lease, _ = remote_lease(remote)
        main_before = rev_parse(remote, "refs/heads/main")
        serialized = (json.dumps(released_lease, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("utf-8")
        tampered = dict(released_lease)
        tampered["ttl_seconds"] = tampered["ttl_seconds"] + 1
        tampered_raw = (json.dumps(tampered, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("utf-8")
        duplicate_raw = serialized.replace(
            b"{\n", b'{\n  "schema": "zeenet-lease-v1",\n', 1
        )
        corrupt_variants = [
            ("incomplete", b'{"schema":"zeenet-lease-v1","lease_id":"broken"}\n'),
            ("crlf", serialized.replace(b"\n", b"\r\n")),
            ("duplicate_key", duplicate_raw),
            ("tampered_expiry", tampered_raw),
        ]
        git(clone_c, "fetch", "--quiet", "origin", LEASE_REF)
        assert git_stdout(clone_c, "rev-parse", "FETCH_HEAD") == released_commit
        parent = released_commit
        for label, payload in corrupt_variants:
            parent = push_raw_lease(
                clone_c, remote, payload, parent, "fixture: corrupt lease (%s)" % label
            )
            lease(clone_a, ["status", "--json"], expect=EXIT_ERROR)
            lease(clone_a, ["acquire", "--owner", "dev-alpha", "--ttl", "30", "--json"], expect=EXIT_ERROR)
            lease(clone_a, ["guard", "--json"], expect=EXIT_ERROR)
            assert rev_parse(remote, "refs/heads/main") == main_before == main2
        print(
            "corrupt_lease_fails_closed=PASS exit=2 variants=incomplete,crlf,duplicate_key,tampered_expiry main_unchanged=yes"
        )

        print("scope=local_git_fixture_only github_mutation=no second_member_test=not_claimed")
        print("P0-05 local lease verification: PASS")
        return 0
    finally:
        cleanup(tmp)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as exc:
        print("FAIL: %s" % exc, file=sys.stderr)
        sys.exit(1)
    except subprocess.TimeoutExpired as exc:
        print("FAIL: command timed out: %s" % exc, file=sys.stderr)
        sys.exit(1)
