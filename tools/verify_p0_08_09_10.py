#!/usr/bin/env python3
"""Deterministic local verification for ZeeNet V5 P0-08/P0-09/P0-10 tooling.

Creates a temporary local bare Git remote seeded with this checkout's reviewed
files, then exercises the local watcher/lease gate, debounce publication with
affected checks, negative security scans using runtime-built synthetic data
only, stale/worktree-change blocking, ignored local state, and the Persian A4
dashboard generated from `plan-status.json` (plus blocker labels from the
canonical gaps register).

No GitHub, VPS, or external service is contacted and the real repository is
not mutated. Local fixture results exercise tooling behavior only; row
acceptance remains a separate evidence-backed review act.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OPS = ROOT / "tools" / "zn_ops.py"
LEASE = ROOT / "tools" / "zn_lease.py"
PY = [sys.executable, "-X", "utf8", "-B"]
GIT = "git"

EXIT_OK = 0
EXIT_ERROR = 2
EXIT_CONFLICT = 4
EXIT_LOCK = 6
EXIT_SESSION = 7

SEED_ITEMS = (".gitignore", ".gitattributes", "infra", "tools", "docs")
MAX_SCAN_BYTES = 2 * 1024 * 1024

HELPER_SOURCE = """\
import os, subprocess, sys
from pathlib import Path

mode = sys.argv[1]
marker = Path(sys.argv[2])
marker.write_text("called\\n", encoding="utf-8")

if mode == "fail":
    raise SystemExit(1)
if mode == "pass":
    raise SystemExit(0)
if mode == "mutate":
    target = Path(sys.argv[3])
    with open(target, "a", encoding="utf-8", newline="\\n") as handle:
        handle.write("changed during test\\n")
    raise SystemExit(0)
if mode == "advance":
    seed = Path(sys.argv[3])
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    (seed / "remote-advance.txt").write_text(
        "remote advance during build\\n", encoding="utf-8", newline="\\n"
    )
    subprocess.run(["git", "-C", str(seed), "add", "--", "remote-advance.txt"], check=True, env=env)
    subprocess.run(
        ["git", "-C", str(seed), "commit", "--quiet", "-m", "fixture: remote advance during build"],
        check=True,
        env=env,
    )
    subprocess.run(["git", "-C", str(seed), "push", "--quiet", "origin", "main"], check=True, env=env)
    raise SystemExit(0)
raise SystemExit(2)
"""


def base_env(extra=None):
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
    if extra:
        env.update(extra)
    return env


def run(args, cwd=None, env_extra=None, check=True, timeout=120, input_data=None):
    shell = isinstance(args, str)
    command = args if shell else [str(arg) for arg in args]
    proc = subprocess.run(
        command,
        cwd=str(cwd) if cwd else None,
        env=base_env(env_extra),
        input=input_data,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        check=False,
        shell=shell,
    )
    stdout = proc.stdout.decode("utf-8", "replace")
    stderr = proc.stderr.decode("utf-8", "replace")
    if check and proc.returncode != 0:
        raise AssertionError(
            "command failed (exit %d): %s\nstdout: %s\nstderr: %s"
            % (proc.returncode, command if shell else " ".join(command), stdout, stderr)
        )
    return proc, stdout, stderr


def git(repo, *args, check=True, input_data=None):
    return run([GIT, "-C", str(repo)] + list(args), check=check, input_data=input_data)


def git_stdout(repo, *args):
    return git(repo, *args)[1].strip()


def rev_parse(repo, rev):
    return git_stdout(repo, "rev-parse", rev)


def configure_identity(repo):
    git(repo, "config", "core.autocrlf", "false")
    git(repo, "config", "user.name", "ZeeNet Verify")
    git(repo, "config", "user.email", "verify@zeenet.invalid")


def assert_clean(repo):
    status = git_stdout(repo, "status", "--porcelain=v1", "--untracked-files=all")
    assert status == "", status
    assert git_stdout(repo, "stash", "list") == ""


def copy_seed(seed):
    ignore = shutil.ignore_patterns("secrets", "__pycache__", "*.pyc", ".pytest_cache", ".zeenet")
    for name in SEED_ITEMS:
        source = ROOT / name
        target = seed / name
        if source.is_dir():
            shutil.copytree(source, target, ignore=ignore)
        else:
            shutil.copy2(source, target)


def make_fixture(tmp):
    remote = tmp / "remote.git"
    remote_url = remote.resolve().as_posix()
    run([GIT, "init", "--bare", "--initial-branch=main", remote])
    seed = tmp / "seed"
    run([GIT, "init", "--initial-branch=main", seed])
    configure_identity(seed)
    copy_seed(seed)
    git(seed, "add", "-A")
    git(seed, "commit", "--quiet", "-m", "fixture: initial main")
    base = rev_parse(seed, "HEAD")
    git(seed, "remote", "add", "origin", remote_url)
    git(seed, "push", "--quiet", "-u", "origin", "main")
    return remote, remote_url, seed, base


def clone_member(tmp, remote_url, name):
    member = tmp / name
    run([GIT, "clone", "--quiet", remote_url, member])
    configure_identity(member)
    return member


def ops(repo, args, expect=EXIT_OK, timeout=120):
    command = PY + [str(OPS)]
    if repo is not None:
        command += ["--repo", str(repo)]
    command += list(args)
    proc, stdout, stderr = run(command, check=False, timeout=timeout)
    if proc.returncode != expect:
        raise AssertionError(
            "zn_ops %s expected exit %d, got %d\nstdout: %s\nstderr: %s"
            % (" ".join(args), expect, proc.returncode, stdout, stderr)
        )
    return stdout, stderr


def lease(repo, args, expect=EXIT_OK):
    command = PY + [str(LEASE), "--repo", str(repo), "--remote", "origin"] + list(args)
    proc, stdout, stderr = run(command, check=False)
    if proc.returncode != expect:
        raise AssertionError(
            "zn_lease %s expected exit %d, got %d\nstdout: %s\nstderr: %s"
            % (" ".join(args), expect, proc.returncode, stdout, stderr)
        )
    return stdout, stderr


def lease_json(repo, args, expect=EXIT_OK):
    stdout, stderr = lease(repo, args + ["--json"], expect=expect)
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError("lease JSON unreadable: %s\n%s" % (exc, stderr)) from exc
    assert isinstance(data, dict), data
    return data


def test_command(helper, mode, marker, *extra):
    parts = [
        '"%s"' % sys.executable,
        "-X",
        "utf8",
        "-B",
        '"%s"' % helper,
        mode,
        '"%s"' % marker,
    ]
    for item in extra:
        parts.append('"%s"' % item)
    return " ".join(parts)


def kv_line(line):
    result = {}
    for token in line.split():
        if "=" in token:
            key, value = token.split("=", 1)
            result[key] = value
    return result


def wait_for(predicate, timeout, interval=0.1):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return False


def _make_writable_and_retry(func, path, _exc_info):
    try:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
    except OSError:
        pass
    try:
        func(path)
    except OSError:
        pass


def cleanup(path):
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


def synthetic_payloads():
    token_value = "ghp_" + "Zx9Qp2Lm7Rt4Vw8Ns3Kd6Hf1Ab2Cd3Ef4Gh5"
    key_header = "-----BEGIN " + "PRIVATE KEY-----"
    assignment_value = "Qw8Er7Ty6Ui5Op4As3Df2Gh1Jk9Lm0"
    url_value = "postgres://" + "app:" + "SyntheticPass9" + "@db.internal/app"
    phone_value = "0912" + "3456789"
    email_value = "customer" + "@" + "mail.test"
    national_id_line = "national_" + "id = " + "1234567890"
    card_line = "card_" + "number = " + "6037 9912 3456 7890"
    local_path = "C:" + "\\" + "Users" + "\\" + "synthetic" + "\\note.txt"
    return {
        "notes/synthetic-token.txt": token_value + "\n",
        "notes/synthetic-key.txt": key_header + "\nc3ludGhldGljLWtleS1ib2R5\n",
        "notes/synthetic-assignment.txt": "api_" + "key = " + assignment_value + "\n",
        "notes/synthetic-url.txt": url_value + "\n",
        "notes/synthetic-customer.txt": "\n".join(
            [phone_value, email_value, national_id_line, card_line, local_path]
        )
        + "\n",
        "customers.csv": "name,phone\nsynthetic," + phone_value + "\n",
        "notes/binary.bin": b"\x00\x01\x02synthetic",
        "notes/large.txt": "A" * (MAX_SCAN_BYTES + 1),
    }


def write_bad_files(repo, payloads):
    for rel, content in payloads.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8", newline="\n")


def remove_bad_files(repo, payloads):
    for rel in payloads:
        target = repo / rel
        if target.exists():
            target.unlink()
    for folder in ("notes",):
        candidate = repo / folder
        if candidate.is_dir():
            shutil.rmtree(candidate)


def verify(tmp):
    remote, remote_url, seed, base0 = make_fixture(tmp)
    print("fixture_setup=PASS local_bare_remote=yes seed_commit_valid=yes")
    from zn_ops import worktree_signature
    before = [(" M", "README.md"), ("??", "new.md")]
    staged = [("A ", "new.md"), ("M ", "README.md")]
    assert worktree_signature(seed, before, content_only=True) == worktree_signature(seed, staged, content_only=True)
    assert worktree_signature(seed, before) != worktree_signature(seed, staged)

    member = clone_member(tmp, remote_url, "member-a")
    assert rev_parse(member, "HEAD") == base0
    assert_clean(member)

    stdout, _ = ops(member, ["scan", "--all"])
    assert "scan=PASS mode=all" in stdout, stdout
    for rel in (
        ".zeenet/local/watch/last.json",
        ".zeenet/local/watch/lock.bin",
        ".zeenet/local/dashboard/index.html",
    ):
        assert git(member, "check-ignore", "-q", "--", rel, check=False)[0].returncode == 0
    print("scan_baseline=PASS local_state_ignored=PASS")

    helper = tmp / "test_helper.py"
    helper.write_text(HELPER_SOURCE, encoding="utf-8", newline="\n")
    markers = tmp / "markers"
    markers.mkdir()

    # P0-08: publication requires the active writer lease/session.
    draft = member / "draft.txt"
    draft.write_text("safe draft for no-lease gate\n", encoding="utf-8", newline="\n")
    marker = markers / "no-lease.txt"
    _, err = ops(
        member,
        [
            "watch",
            "--once",
            "--push-mode",
            "none",
            "--test-command",
            test_command(helper, "pass", marker),
        ],
        expect=EXIT_SESSION,
    )
    assert "writer session/lease guard failed" in err, err
    assert not marker.exists()
    assert rev_parse(member, "HEAD") == base0
    assert rev_parse(remote, "refs/heads/main") == base0
    assert draft.read_text(encoding="utf-8") == "safe draft for no-lease gate\n"
    assert not (member / ".zeenet" / "local" / "watch" / "last.json").exists()
    draft.unlink()
    assert_clean(member)
    print("watch_no_lease_blocked=PASS exit=7 build_not_run=yes no_commit_push=yes preserved=yes")

    acquired = lease_json(member, ["acquire", "--owner", "writer-a", "--ttl", "600"])
    assert acquired.get("result") == "PASS" and acquired["lease"]["base_sha"] == base0, acquired
    assert acquired["lease"]["owner"] == "writer-a"
    print("writer_lease_acquired=PASS owner=writer-a base_matches_origin_main=yes")

    # P0-09: synthetic negative tests for secrets, sensitive files, and private data.
    payloads = synthetic_payloads()
    draft.write_text(payloads["notes/synthetic-token.txt"], encoding="utf-8")
    git(member, "add", "--", draft.name)
    draft.write_text("clean worktree\n", encoding="utf-8")
    stdout, _ = ops(member, ["scan", "--staged"], expect=EXIT_ERROR)
    assert "finding=draft.txt:github-token" in stdout, stdout
    git(member, "rm", "--cached", "-f", "--", draft.name)
    draft.unlink()
    print("index_secret_hidden_by_clean_worktree=PASS")
    write_bad_files(member, payloads)
    stdout, _ = ops(member, ["scan", "--all"], expect=EXIT_ERROR)
    expected_findings = (
        "notes/synthetic-token.txt:github-token",
        "notes/synthetic-key.txt:private-key",
        "notes/synthetic-assignment.txt:generic-secret-assignment",
        "notes/synthetic-url.txt:credential-url",
        "notes/synthetic-customer.txt:personal-path",
        "notes/synthetic-customer.txt:personal-email",
        "notes/synthetic-customer.txt:customer-phone",
        "notes/synthetic-customer.txt:national-id",
        "notes/synthetic-customer.txt:card-number",
        "customers.csv:private-data-file",
        "notes/binary.bin:binary-file",
        "notes/large.txt:large-file",
    )
    for token in expected_findings:
        assert ("finding=%s" % token) in stdout, (token, stdout)
    assert "scan=FAIL mode=all" in stdout, stdout
    marker = markers / "security-scan.txt"
    stdout, _ = ops(
        member,
        ["watch", "--once", "--test-command", test_command(helper, "pass", marker)],
        expect=EXIT_ERROR,
    )
    assert "finding=notes/synthetic-token.txt:github-token" in stdout, stdout
    assert not marker.exists()
    assert rev_parse(member, "HEAD") == base0
    assert rev_parse(remote, "refs/heads/main") == base0
    assert (member / "customers.csv").is_file() and (member / "notes" / "large.txt").is_file()
    assert not (member / ".zeenet" / "local" / "watch" / "last.json").exists()
    remove_bad_files(member, payloads)
    assert_clean(member)
    print(
        "security_negative_synthetic=PASS secrets=content-rules pii=path/email/phone/national-id/card "
        "data=csv/binary/large build_not_run=yes no_commit_push=yes preserved_during_block=yes"
    )

    # Ignored sensitive file names are caught when force-added to the index.
    ignored_payloads = {
        "config/.env": "APP_KEY=example-placeholder-not-a-secret\n",
        "api.pem": "synthetic placeholder not a real key\n",
        "secrets/token.txt": "synthetic placeholder\n",
        "app.log": "synthetic log placeholder\n",
        "bundle.zip": "synthetic archive placeholder\n",
    }
    write_bad_files(member, ignored_payloads)
    ignored_paths = sorted(ignored_payloads)
    git(member, "add", "-f", "--", *ignored_paths)
    stdout, _ = ops(member, ["scan", "--staged"], expect=EXIT_ERROR)
    for token in (
        "config/.env:env-file",
        "api.pem:secret-file",
        "secrets/token.txt:secrets-path",
        "app.log:log-file",
        "bundle.zip:archive-file",
    ):
        assert ("finding=%s" % token) in stdout, (token, stdout)
    marker = markers / "security-path.txt"
    stdout, _ = ops(
        member,
        ["watch", "--once", "--test-command", test_command(helper, "pass", marker)],
        expect=EXIT_ERROR,
    )
    assert "finding=config/.env:env-file" in stdout, stdout
    assert not marker.exists()
    assert rev_parse(member, "HEAD") == base0
    assert rev_parse(remote, "refs/heads/main") == base0
    assert (member / "config" / ".env").is_file()
    assert not marker.exists()
    git(member, "rm", "--cached", "-q", "--", *ignored_paths)
    for rel in ignored_paths:
        (member / rel).unlink()
    for folder in ("config", "secrets"):
        candidate = member / folder
        if candidate.is_dir():
            candidate.rmdir()
    assert_clean(member)
    print(
        "security_negative_paths=PASS env=env-file key=secret-file dir=secrets-path log=log-file "
        "archive=archive-file staged_force_add_blocked=yes build_not_run=yes"
    )

    safe_example = member / "config" / "app.env.example"
    safe_example.parent.mkdir(parents=True, exist_ok=True)
    safe_example.write_text(
        "APP_ENV=local\nAPP_KEY=example-placeholder-not-a-secret\n",
        encoding="utf-8",
        newline="\n",
    )
    stdout, _ = ops(member, ["scan", "--all"])
    assert "scan=PASS mode=all" in stdout, stdout
    safe_example.unlink()
    safe_example.parent.rmdir()
    assert_clean(member)
    print("security_positive_template=PASS safe_env_example_allowed=yes")

    # Affected checks and race/stale guards preserve local files and never commit on block.
    note = member / "docs" / "watch-note.md"
    sample = member / "tools" / "watch_sample.py"
    note_content = "# Watcher fixture note\n\nSafe synthetic documentation change.\n"
    sample_content = "def sample_value():\n    return 1\n"
    note.write_text(note_content, encoding="utf-8", newline="\n")
    sample.write_text(sample_content, encoding="utf-8", newline="\n")

    first, second = member / "a.sh", member / "b.sh"
    first.write_text("true\n", encoding="utf-8")
    second.write_text("if true; then\n", encoding="utf-8")
    marker = markers / "custom-skip.txt"
    custom = ["watch", "--once", "--test-command", test_command(helper, "pass", marker)]
    _, err = ops(member, custom, expect=EXIT_CONFLICT)
    assert "shell syntax check failed" in err and not marker.exists(), err
    first.unlink()
    second.unlink()
    sample.write_text("def broken(:\n", encoding="utf-8")
    _, err = ops(member, custom, expect=EXIT_CONFLICT)
    assert "Python syntax check failed" in err and not marker.exists(), err
    sample.write_text(sample_content, encoding="utf-8", newline="\n")
    print("mandatory_checks_before_custom=PASS second_shell_script=yes python=yes")

    marker = markers / "test-fail.txt"
    _, err = ops(
        member,
        ["watch", "--once", "--test-command", test_command(helper, "fail", marker)],
        expect=EXIT_CONFLICT,
    )
    assert "custom affected test failed" in err, err
    assert marker.exists()
    assert rev_parse(member, "HEAD") == base0
    assert rev_parse(remote, "refs/heads/main") == base0
    assert note.read_text(encoding="utf-8") == note_content
    assert sample.read_text(encoding="utf-8") == sample_content
    assert not (member / ".zeenet" / "local" / "watch" / "last.json").exists()
    print("affected_test_failure_blocks=PASS exit=4 no_commit_push=yes files_preserved=yes")

    marker = markers / "worktree-mutate.txt"
    _, err = ops(
        member,
        [
            "watch",
            "--once",
            "--test-command",
            test_command(helper, "mutate", marker, note),
        ],
        expect=EXIT_CONFLICT,
    )
    assert "worktree changed during build" in err, err
    assert marker.exists()
    assert "changed during test" in note.read_text(encoding="utf-8")
    assert rev_parse(member, "HEAD") == base0
    assert rev_parse(remote, "refs/heads/main") == base0
    assert not (member / ".zeenet" / "local" / "watch" / "last.json").exists()
    print("worktree_change_during_build_blocked=PASS exit=4 no_commit_push=yes")

    marker = markers / "stale-advance.txt"
    _, err = ops(
        member,
        [
            "watch",
            "--once",
            "--test-command",
            test_command(helper, "advance", marker, seed),
        ],
        expect=EXIT_CONFLICT,
    )
    assert "origin/main moved during build" in err, err
    assert marker.exists()
    main1 = rev_parse(remote, "refs/heads/main")
    assert main1 != base0
    assert rev_parse(member, "HEAD") == base0
    assert note.is_file() and sample.is_file()
    assert not (member / ".zeenet" / "local" / "watch" / "last.json").exists()
    note.unlink()
    sample.unlink()
    assert_clean(member)
    git(member, "fetch", "--quiet", "origin", "main")
    git(member, "merge", "--ff-only", "FETCH_HEAD")
    assert rev_parse(member, "HEAD") == main1
    assert_clean(member)
    renewed = lease_json(member, ["renew", "--base-sha", main1, "--ttl", "600"])
    assert renewed.get("result") == "PASS" and renewed["lease"]["base_sha"] == main1, renewed
    print("stale_remote_during_build_blocked=PASS exit=4 no_commit_push=yes")
    print("fixture_fast_forward_and_lease_rebase=PASS head_equals_origin_main=yes")

    # P0-08: real watch loop debounce, affected checks, receipt, commit, push, lease checkpoint.
    watch_log = tmp / "watch.out"
    watch_handle = open(watch_log, "wb")
    watch_proc = subprocess.Popen(
        [sys.executable, "-u", "-X", "utf8", "-B", str(OPS), "--repo", str(member), "watch", "--debounce", "2.0", "--interval", "0.2", "--push-mode", "direct"],
        cwd=str(member),
        env=base_env(),
        stdout=watch_handle,
        stderr=subprocess.STDOUT,
    )

    def watch_output_text():
        return watch_log.read_text(encoding="utf-8", errors="replace")

    def wait_watch_output(needle, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if needle in watch_output_text():
                return
            if watch_proc.poll() is not None:
                raise AssertionError(
                    "watcher exited early code=%s output=%s"
                    % (watch_proc.returncode, watch_output_text())
                )
            time.sleep(0.1)
        raise AssertionError("watcher output timeout for %r: %s" % (needle, watch_output_text()))

    try:
        wait_watch_output("watch=started")
        assert "debounce=2.0s" in watch_output_text(), watch_output_text()

        marker = markers / "watch-lock.txt"
        _, err = ops(
            member,
            ["watch", "--once", "--test-command", test_command(helper, "pass", marker)],
            expect=EXIT_LOCK,
        )
        assert "another watcher already holds" in err, err
        assert not marker.exists()
        print("watch_single_instance_lock=PASS exit=6")

        note = member / "docs" / "watch-note.md"
        sample = member / "tools" / "watch_sample.py"
        note.write_text(note_content, encoding="utf-8", newline="\n")
        time.sleep(1.1)
        assert rev_parse(remote, "refs/heads/main") == main1
        sample.write_text(sample_content, encoding="utf-8", newline="\n")
        time.sleep(0.95)
        # More than 2.0s since the first edit, but not since the second edit:
        # the debounce timer must have reset instead of publishing early.
        assert rev_parse(remote, "refs/heads/main") == main1
        print("debounce_timer_reset=PASS first_edit_aged_out=yes second_edit_pending=yes")

        published = None
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if watch_proc.poll() is not None:
                raise AssertionError(
                    "watcher exited before publication code=%s output=%s"
                    % (watch_proc.returncode, watch_output_text())
                )
            current = rev_parse(remote, "refs/heads/main")
            if current != main1:
                published = current
                break
            time.sleep(0.15)
        assert published is not None, watch_output_text()
        receipt_path = member / ".zeenet" / "local" / "watch" / "last.json"

        def receipt_ready():
            if not receipt_path.is_file():
                return False
            try:
                data = json.loads(receipt_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return False
            return data.get("status") == "published" and data.get("head") == published

        assert wait_for(receipt_ready, 5.0), watch_output_text()
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    finally:
        if watch_proc.poll() is None:
            watch_proc.terminate()
            try:
                watch_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                watch_proc.kill()
                watch_proc.wait(timeout=5)
        watch_handle.close()

    output_text = watch_log.read_text(encoding="utf-8", errors="replace")
    assert "watch=published files=2 head=%s push=verified" % published in output_text, output_text
    assert receipt["schema"] == "zeenet-watch-receipt-v1", receipt
    assert receipt["status"] == "published", receipt
    assert receipt["base"] == main1 and receipt["head"] == published, receipt
    assert receipt["files"] == 2, receipt
    assert receipt["push"] == "verified" and receipt["scan"] == "PASS", receipt
    assert receipt["tests"] == ["python-syntax", "markdown-links:0"], receipt
    assert receipt["lease"] == "renewed", receipt
    assert rev_parse(member, "HEAD") == published
    assert rev_parse(remote, "refs/heads/main") == published
    assert rev_parse(remote, "refs/heads/main^") == main1
    identity = git_stdout(remote, "show", "-s", "--format=%an <%ae>|%cn <%ce>|%s", "refs/heads/main")
    assert identity == (
        "ZeeNet Watcher <watcher@zeenet.invalid>|"
        "ZeeNet Watcher <watcher@zeenet.invalid>|"
        "watcher: publish 2 files"
    ), identity
    body = git_stdout(remote, "show", "-s", "--format=%B", "refs/heads/main")
    for piece in (
        "base: %s" % main1,
        "diff_sha256: %s" % receipt["diff_sha256"],
        "tests: python-syntax,markdown-links:0",
        "scan: PASS",
    ):
        assert piece in body, (piece, body)
    assert_clean(member)
    assert git(member, "check-ignore", "-q", ".zeenet/local/watch/last.json", check=False)[0].returncode == 0
    lease_status = lease_json(member, ["status"])
    assert lease_status["status"] == "active", lease_status
    assert lease_status["lease"]["base_sha"] == published, lease_status
    assert lease_status["origin_main"] == published, lease_status
    print("watch_debounced_publish=PASS debounce_reset=yes interval=0.2s")
    print("watch_receipt_commit_push=PASS receipt=published push=verified files=2 tests=python-syntax+markdown-links:0 placeholder_identity=yes")
    print("watch_lease_checkpoint=PASS base_matches_published_head=yes local_clean=yes")

    released = lease_json(member, ["release"])
    assert released.get("result") == "PASS", released
    print("writer_lease_released=PASS")

    # P0-10: dashboard from single plan-status.json source with A4/RTL/cards and versions.
    dashboard_out = tmp / "dashboard.html"
    dash_stdout, _ = ops(member, ["dashboard", "--offline", "--output", str(dashboard_out)])
    summary = kv_line(dash_stdout.strip().splitlines()[-1])
    html = dashboard_out.read_text(encoding="utf-8")
    source_plan = json.loads((member / "docs" / "07-plan" / "plan-status.json").read_text(encoding="utf-8"))
    expected_total = len([row for phase in source_plan["phases"] for row in phase["rows"]])
    expected_accepted = len([row for phase in source_plan["phases"] for row in phase["rows"] if row["status"] == "accepted"])
    expected_pending = expected_total - expected_accepted
    assert source_plan["total"] == expected_total, source_plan
    assert source_plan["accepted"] == expected_accepted and source_plan["pending"] == expected_pending, source_plan
    first_open = None
    for phase in source_plan["phases"]:
        if phase["id"] == source_plan.get("active_phase"):
            for row in phase["rows"]:
                if row["status"] != "accepted":
                    first_open = row["id"]
                    break
            break
    assert first_open is not None, source_plan
    progress = "%.2f%%" % (expected_accepted * 100.0 / expected_total)
    assert summary.get("dashboard") == "generated", summary
    assert summary.get("phases") == "12" and summary.get("tasks") == "118", summary
    assert summary.get("accepted") == str(expected_accepted) and summary.get("pending") == str(expected_pending), summary
    assert summary.get("progress") == progress, summary
    assert summary.get("current") == first_open, summary
    blockers_count = int(summary["blockers"])
    assert blockers_count > 0, summary
    assert summary.get("vps") == "unknown", summary
    short_published = published[:12]
    assert summary.get("local") == short_published, summary
    assert summary.get("github") == short_published, summary
    assert '<html lang="fa" dir="rtl">' in html
    assert "@page{size:A4;margin:10mm}" in html and "@media print" in html
    assert len(re.findall(r'data-phase="[^"]+"', html)) == 12
    assert len(re.findall(r'data-row="[^"]+"', html)) == 118
    assert html.count('type="checkbox"') == 118
    assert html.count('type="checkbox" disabled checked') == expected_accepted
    assert progress in html and ("%d از %d" % (expected_accepted, expected_total)) in html
    assert "چک‌لیست ۱۲ فاز و ۱۱۸ وظیفه" in html
    assert ('data-section="current" data-current-task="%s"' % first_open) in html
    assert 'data-section="blockers" data-blocker-count="%d"' % blockers_count in html
    assert 'data-version="local"' in html and 'data-version="github"' in html
    assert (
        '<div class="version" data-version="vps" data-version-status="unknown">'
        "<b>نسخه VPS</b><code>Unknown</code>"
    ) in html
    assert "plan-status.json" in html and "فایل وضعیت موازی" in html
    gate = source_plan.get("development_gate") or {}
    assert gate.get("id") == "P0-LDG-01" and gate.get("status") == "accepted", gate
    assert gate.get("owner_approval") == "approved" and gate.get("independent_review") == "accepted", gate
    assert gate.get("independent_review_verdict") == "PASS", gate
    assert 'data-section="development-gate" data-gate-id="P0-LDG-01"' in html
    assert 'data-gate-status="accepted"' in html
    assert 'data-owner-approval="approved"' in html and 'data-independent-review="accepted"' in html
    assert "P0-LDG-01" in html and "دروازه P0-LDG-01 پذیرفته شده است" in html
    print(
        "dashboard_generated=PASS phases=12 tasks=118 accepted=%d pending=%d progress=%s "
        "current=%s blockers=%d versions_separate=yes vps=Unknown a4_rtl_print=yes "
        "gate=P0-LDG-01/accepted"
        % (expected_accepted, expected_pending, progress, first_open, blockers_count)
    )

    # Auto-refresh after plan-status.json changes (temp copy only; no status duplication).
    dash_dir = tmp / "dashwatch"
    dash_dir.mkdir()
    plan_copy = dash_dir / "plan-status.json"
    gaps_copy = dash_dir / "gaps.md"
    watch_html = dash_dir / "index.html"
    dash_log = dash_dir / "out.txt"
    shutil.copy2(member / "docs" / "07-plan" / "plan-status.json", plan_copy)
    shutil.copy2(member / "docs" / "00-governance" / "gaps-and-missing-items.md", gaps_copy)
    dash_handle = open(dash_log, "wb")
    dash_proc = subprocess.Popen(
        [
            sys.executable,
            "-u",
            "-X",
            "utf8",
            "-B",
            str(OPS),
            "--repo",
            str(member),
            "dashboard",
            "--plan",
            str(plan_copy),
            "--gaps",
            str(gaps_copy),
            "--output",
            str(watch_html),
            "--offline",
            "--watch",
            "--interval",
            "0.2",
            "--max-seconds",
            "3",
        ],
        cwd=str(member),
        env=base_env(),
        stdout=dash_handle,
        stderr=subprocess.STDOUT,
    )
    try:
        def initial_html():
            if not watch_html.is_file():
                return False
            try:
                return progress in watch_html.read_text(encoding="utf-8")
            except OSError:
                return False

        assert wait_for(initial_html, 5.0), "dashboard initial generation timed out"
        data = json.loads(plan_copy.read_text(encoding="utf-8"))
        assert data["accepted"] == expected_accepted and data["pending"] == expected_pending, data
        active_pending = []
        for phase in data["phases"]:
            if phase["id"] == data.get("active_phase"):
                active_pending = [row for row in phase["rows"] if row["status"] != "accepted"]
                break
        assert len(active_pending) >= 2, active_pending
        target = active_pending[0]
        target_id = target["id"]
        assert target_id == first_open, (target_id, first_open)
        target["status"] = "accepted"
        target["receipt"] = {"fixture_only": "temporary dashboard refresh test"}
        expected_next_open = active_pending[1]["id"]
        new_accepted = expected_accepted + 1
        new_pending = expected_pending - 1
        next_open = None
        for phase in data["phases"]:
            if phase["id"] == data.get("active_phase"):
                for row in phase["rows"]:
                    if row["status"] != "accepted":
                        next_open = row["id"]
                        break
                break
        assert next_open == expected_next_open, next_open
        new_progress = "%.2f%%" % (new_accepted * 100.0 / expected_total)
        data["accepted"] = new_accepted
        data["pending"] = new_pending
        data["accepted_percent"] = round(new_accepted * 100.0 / expected_total, 2)
        for phase in data["phases"]:
            rows = phase["rows"]
            phase_accepted = sum(1 for row in rows if row["status"] == "accepted")
            if "accepted" in phase:
                phase["accepted"] = phase_accepted
            if "pending" in phase:
                phase["pending"] = len(rows) - phase_accepted
        plan_copy.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n\n",
            encoding="utf-8",
            newline="\n",
        )

        def refreshed_html():
            try:
                text = watch_html.read_text(encoding="utf-8")
            except OSError:
                return False
            return (
                new_progress in text
                and ('<tr data-row="%s" class="accepted">' % target_id) in text
                and ('data-current-task="%s"' % next_open) in text
            )

        assert wait_for(refreshed_html, 5.0), "dashboard auto-refresh timed out"
        rc = dash_proc.wait(timeout=6)
        assert rc == EXIT_OK, (rc, dash_log.read_text(encoding="utf-8", errors="replace"))
    finally:
        if dash_proc.poll() is None:
            dash_proc.terminate()
            try:
                dash_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                dash_proc.kill()
                dash_proc.wait(timeout=5)
        dash_handle.close()
    dash_out = dash_log.read_text(encoding="utf-8", errors="replace")
    assert dash_out.count("dashboard=generated") >= 2, dash_out
    assert ("progress=%s current=%s" % (progress, first_open)) in dash_out, dash_out
    assert ("progress=%s current=%s" % (new_progress, next_open)) in dash_out, dash_out
    print("dashboard_auto_refresh=PASS initial=%s updated=%s current=%s->%s" % (
        progress, new_progress, first_open, next_open))

    # Both pre-existing merges and a second parent introduced during commit
    # must fail before publication, even when the resulting tree is identical.
    merge_repo = clone_member(tmp, str(remote), "merge-member")
    lease_json(merge_repo, ["acquire", "--owner", "merge-writer", "--ttl", "600"])
    side = git_stdout(merge_repo, "commit-tree", "HEAD^{tree}", "-p", published, "-m", "fixture")
    merge_head = merge_repo / ".git" / "MERGE_HEAD"
    merge_head.write_text(side + "\n", encoding="ascii", newline="\n")
    (merge_repo / "draft.txt").write_text("merge check\n", encoding="utf-8")
    _, err = ops(merge_repo, ["watch", "--once"], expect=EXIT_CONFLICT)
    assert "pending merge" in err and merge_head.exists(), err
    assert not git_stdout(merge_repo, "diff", "--cached", "--name-only")
    assert rev_parse(merge_repo, "HEAD") == published
    merge_head.unlink()
    late_hook = merge_repo / ".git" / "hooks" / "post-commit"
    late_hook.parent.mkdir(exist_ok=True)
    late_hook.write_text(
        "#!/bin/sh\nset -e\n"
        f"merged=$(git commit-tree HEAD^{{tree}} -p {published} -p {side} -m fixture)\n"
        'git update-ref HEAD "$merged"\n',
        encoding="utf-8", newline="\n",
    )
    late_hook.chmod(0o755)
    _, err = ops(merge_repo, ["watch", "--once"], expect=EXIT_CONFLICT)
    assert "sole parent" in err, err
    assert rev_parse(merge_repo, "HEAD^2") == side
    assert rev_parse(remote, "refs/heads/main") == published
    lease_json(merge_repo, ["release"])
    print("watch_merge_blocked=PASS before_staging=yes late_second_parent=yes")

    # A local commit can finish after the writer session has been lost.
    lease_json(member, ["acquire", "--owner", "writer-a", "--ttl", "600"])
    hook = member / ".git" / "hooks" / "post-commit"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(
        "#!/bin/sh\nmv .zeenet/local/lease/session.json .zeenet/local/lease/session.saved\n",
        encoding="utf-8", newline="\n",
    )
    hook.chmod(0o755)
    draft.write_text("test session loss\n", encoding="utf-8")
    _, err = ops(member, ["watch", "--once"], expect=EXIT_SESSION)
    assert "writer session/lease guard failed" in err, err
    blocked = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert blocked["status"] == "push_blocked_lease" and blocked["push"] == "blocked"
    assert rev_parse(member, "HEAD") == blocked["head"] != published
    assert rev_parse(remote, "refs/heads/main") == published
    print("watch_final_lease_guard=PASS local_commit_preserved=yes push_blocked=yes")
    print("scope=local_temp_fixture_only github_mutation=no vps_deployment=no row_acceptance=not_claimed")


def main():
    tmp = Path(tempfile.mkdtemp(prefix="zn-p080910-"))
    failed = None
    try:
        verify(tmp)
    except Exception as exc:  # noqa: BLE001 - concise failure report without temp path
        failed = exc
    finally:
        cleanup(tmp)
    if failed is not None:
        detail = str(failed)
        for variant in {str(tmp), tmp.as_posix(), str(tmp).replace("\\", "/")}:
            detail = detail.replace(variant, "<tmp>")
        print("P0-08/P0-09/P0-10 local ops verification: FAIL")
        print("%s: %s" % (type(failed).__name__, detail))
        return 1
    print("P0-08/P0-09/P0-10 local ops verification: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
