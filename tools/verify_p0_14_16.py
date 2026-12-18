#!/usr/bin/env python3
"""Local-only P0-14/P0-16 verification with synthetic data on the test stack.

Exercises only the local `test` Docker Compose profile and synthetic values:

* PostgreSQL synthetic database dump, negative guard cases, destructive-loss
  simulation, and real custom-format restore.
* Redis protection configuration, manual RDB snapshot, isolated temporary
  Redis container restore, and AOF data survival across a stack restart.
* Controlled release failure with an unhealthy candidate image (automatic
  restoration of the previous healthy image), healthy local image switch,
  stale/no-op deploy and stale-state refusal, unhealthy/missing rollback-target
  rejection with current-healthy restoration, and healthy rollback to the
  previous local image while synthetic database/Redis data stay intact.

It never contacts GitHub, a registry, or a VPS; never removes named volumes;
never overwrites the accepted P0-11 image/manifest; and cleans its temporary
resources before stopping the test stack (volumes preserved). Local results
are not real-VPS acceptance evidence for P0-14/P0-16.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RECOVERY = ROOT / "tools" / "zn_recovery.py"
PY = [sys.executable, "-X", "utf8", "-B"]
GIT = "git"
REDIS_IMAGE = "redis:8.12.2-alpine@sha256:7c001f908c1ff6b7cb87fabf75dce17abea4de0f4a4a1e26d94a43a7c2a4ddb2"
BROKEN_IMAGE = "nginx:1.30.9-alpine@sha256:83cc137be6094da4a311e2882a048eb15d463ff06250f4c05dd611d27468bdce"
PREV_IMAGE = "zeenet/php-fpm:8.5.14-p0.4"
NEW_IMAGE = "zeenet/php-fpm:8.5.14-p0.11-40eb10b9d67d"

EXIT_OK = 0
EXIT_ERROR = 2
EXIT_CONFLICT = 4
EXIT_HEALTH = 5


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
            "COMPOSE_PROJECT_NAME",
            "ZN_ENV",
            "ZN_PROJECT_NAME",
            "ZN_HTTP_BIND",
            "ZN_HTTP_PORT",
            "ZN_SECRETS_DIR",
            "ZN_DB_NAME",
            "ZN_DB_USER",
        }
    }
    env["GIT_TERMINAL_PROMPT"] = "0"
    if extra:
        env.update(extra)
    return env


def run(args, cwd=None, timeout=300, input_data=None, check=True):
    proc = subprocess.run(
        [str(arg) for arg in args],
        cwd=str(cwd) if cwd is not None else None,
        env=base_env(),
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


def parse_kv(line: str) -> dict:
    result = {}
    for token in line.strip().split():
        if "=" in token:
            key, value = token.split("=", 1)
            result[key] = value
    return result


def recovery(args, expect=EXIT_OK, timeout=300):
    command = PY + [str(RECOVERY), "--repo", str(ROOT)] + list(args)
    proc, stdout, stderr = run(command, timeout=timeout, check=False)
    if proc.returncode != expect:
        raise AssertionError(
            "zn_recovery %s expected exit %d, got %d\nstdout: %s\nstderr: %s"
            % (" ".join(args), expect, proc.returncode, stdout, stderr)
        )
    return parse_kv(stdout.strip().splitlines()[-1] if stdout.strip() else ""), stdout.strip(), stderr.strip()


def find_bash():
    candidates = []
    if os.name == "nt":
        program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
        for rel in ("Git/bin/bash.exe", "Git/usr/bin/bash.exe"):
            path = Path(program_files) / rel
            if path.exists():
                candidates.append(str(path))
    discovered = shutil.which("bash")
    if discovered:
        candidates.append(discovered)
    target = (ROOT / "infra" / "stack.sh").as_posix()
    for candidate in candidates:
        if not candidate:
            continue
        try:
            probe = subprocess.run(
                [candidate, "-c", 'test -f "$1"', "_", target],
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


def stack_cmd(bash, command, timeout=240):
    return run([bash, "./infra/stack.sh", "--env", "test", command], cwd=ROOT, timeout=timeout)


def compose_base(args, timeout=120, input_data=None, check=True):
    command = [
        "docker",
        "compose",
        "--env-file",
        "env/test.env",
        "-f",
        "compose.yaml",
    ] + list(args)
    return run(command, cwd=ROOT / "infra", timeout=timeout, input_data=input_data, check=check)


def psql(sql, db="postgres", timeout=60):
    script = 'PGPASSWORD="$(cat /run/secrets/postgres_password)" exec psql -U "$POSTGRES_USER" -d "$1" -v ON_ERROR_STOP=1 -At -c "$2"'
    proc, stdout, stderr = compose_base(
        ["exec", "-T", "postgres", "sh", "-ec", script, "sh", db, sql],
        timeout=timeout,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError("psql failed: %s %s" % (stdout.strip(), stderr.strip()))
    return stdout.strip()


def redis_cli(*args, timeout=60):
    script = 'REDISCLI_AUTH="$(cat /run/secrets/redis_password)" exec redis-cli --no-auth-warning "$@"'
    proc, stdout, stderr = compose_base(
        ["exec", "-T", "redis", "sh", "-ec", script, "sh"] + [str(arg) for arg in args],
        timeout=timeout,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError("redis-cli failed: %s %s" % (stdout.strip(), stderr.strip()))
    return stdout.strip()


def image_id(ref: str) -> str:
    proc, stdout, stderr = run(["docker", "image", "inspect", ref, "--format", "{{.Id}}"], check=False, timeout=30)
    if proc.returncode != 0:
        raise AssertionError("image unavailable: %s %s" % (ref, stderr.strip()))
    value = stdout.strip()
    assert value.startswith("sha256:") and len(value) == 71, value
    return value


def rows_state() -> str:
    return psql(
        "SELECT string_agg(id || ':' || label || ':' || amount, ',' ORDER BY id) FROM synthetic_items;",
        db="zn_p014_synthetic",
    )


def redis_keys_present(marker_key: str, ttl_key: str, expected_marker: str) -> bool:
    return redis_cli("GET", marker_key) == expected_marker and redis_cli("EXISTS", ttl_key) == "1"


def redis_restore_isolated(tmp: Path, rdb_file: Path, expected_marker: str) -> int:
    restore_dir = tmp / "redis-restore-data"
    restore_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(rdb_file, restore_dir / "dump.rdb")
    script = (
        "redis-server --dir /data --dbfilename dump.rdb --appendonly no --save '' "
        "--bind 127.0.0.1 --port 6380 --daemonize yes >/dev/null 2>&1; "
        "sleep 1; "
        "printf 'restored_value=%s\\n' \"$(redis-cli -p 6380 --raw GET zn:p014:marker)\"; "
        "printf 'restored_ttl_key=%s\\n' \"$(redis-cli -p 6380 --raw GET zn:p014:ttl)\"; "
        "redis-cli -p 6380 shutdown nosave >/dev/null 2>&1 || true"
    )
    proc, stdout, stderr = run(
        [
            "docker",
            "run",
            "--rm",
            "--network",
            "none",
            "--entrypoint",
            "/bin/sh",
            "-v",
            "%s:/data" % restore_dir.resolve().as_posix(),
            REDIS_IMAGE,
            "-ec",
            script,
        ],
        timeout=90,
        check=False,
    )
    assert proc.returncode == 0, (stdout, stderr)
    lines = parse_multi(stdout)
    assert lines.get("restored_value") == expected_marker, (lines, stdout, stderr)
    assert lines.get("restored_ttl_key") == "temporary", (lines, stdout)
    return 0


def parse_multi(text: str) -> dict:
    result = {}
    for line in text.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            result[key.strip()] = value.strip()
    return result


def assert_data_intact(expected_rows, marker_key, ttl_key, marker_value):
    assert rows_state() == expected_rows
    assert redis_keys_present(marker_key, ttl_key, marker_value)


def verify(tmp: Path) -> None:
    bash = find_bash()
    assert bash, "bash is required to run infra/stack.sh"
    cleanup_state = {"bash": bash, "scratch_created": False, "done": False}

    try:
        stack_cmd(bash, "start")
        prev_id = image_id(PREV_IMAGE)
        new_id = image_id(NEW_IMAGE)
        broken_id = image_id(BROKEN_IMAGE)
        assert broken_id != prev_id and new_id != prev_id
        st = recovery(["status", "--state", str(tmp / "state" / "state.json")])
        assert st[0].get("status") == "ok" and st[0].get("app_health") == "healthy", st
        assert st[0].get("state") == "missing", st
        assert prev_id in st[0].get("app_image", ""), st
        print("local_stack_ready=PASS profile=test app=zeenet/php-fpm:8.5.14-p0.4 health=healthy")

        # Redis protection + snapshot/backup + isolated restore.
        rcfg = recovery(["redis-check"])
        assert rcfg[0].get("redis_config") == "PASS", rcfg
        marker_value = "p014-" + uuid.uuid4().hex
        marker_key = "zn:p014:marker"
        ttl_key = "zn:p014:ttl"
        assert redis_cli("SET", marker_key, marker_value) == "OK"
        assert redis_cli("SET", ttl_key, "temporary", "PX", "600000") == "OK"
        rdb_file = tmp / "redis-snapshot.rdb"
        rb, out, err = recovery(["redis-backup", "--output", str(rdb_file)])
        assert rb.get("redis_backup") == "PASS" and int(rb.get("bytes", "0")) >= 9, (rb, out, err)
        assert rdb_file.read_bytes().startswith(b"REDIS")
        before_redis = rdb_file.read_bytes()
        _, _, err = recovery(["redis-backup", "--output", str(rdb_file)], expect=EXIT_ERROR)
        assert "already exists" in err, err
        assert rdb_file.read_bytes() == before_redis
        redis_restore_isolated(tmp, rdb_file, marker_value)
        print(
            "redis_data_protection=PASS appendonly=yes noeviction=yes auth_required=yes "
            "backup_bytes=%s isolated_restore=yes existing_output_refused=yes" % rb.get("bytes")
        )

        # PostgreSQL synthetic scratch database backup/restore.
        psql("DROP DATABASE IF EXISTS zn_p014_synthetic;")
        psql("CREATE DATABASE zn_p014_synthetic;")
        cleanup_state["scratch_created"] = True
        psql(
            "CREATE TABLE synthetic_items (id integer PRIMARY KEY, label text NOT NULL, amount numeric(12,2) NOT NULL); "
            "INSERT INTO synthetic_items VALUES (1, 'alpha', 10.50), (2, 'beta', 20.25), (3, 'gamma', 30.75);",
            db="zn_p014_synthetic",
        )
        expected_rows = "1:alpha:10.50,2:beta:20.25,3:gamma:30.75"
        assert rows_state() == expected_rows, rows_state()
        dump_file = tmp / "postgres-synthetic.dump"
        pb, out, err = recovery(
            ["pg-backup", "--database", "zn_p014_synthetic", "--output", str(dump_file)]
        )
        assert pb.get("pg_backup") == "PASS" and int(pb.get("bytes", "0")) > 5, (pb, out, err)
        assert dump_file.read_bytes().startswith(b"PGDMP")
        dump_sha = pb.get("sha256")
        _, _, err = recovery(
            ["pg-backup", "--database", "zn_p014_synthetic", "--output", str(dump_file)],
            expect=EXIT_ERROR,
        )
        assert "already exists" in err and pb.get("sha256") == dump_sha
        # Corrupt archive, confirmation mismatch, and digest mismatch are rejected without data loss.
        corrupt = tmp / "corrupt.dump"
        corrupt.write_bytes(b"not-a-postgres-dump\n")
        _, _, err = recovery(
            [
                "pg-restore",
                "--database",
                "zn_p014_synthetic",
                "--confirm-database",
                "zn_p014_synthetic",
                "--input",
                str(corrupt),
            ],
            expect=EXIT_ERROR,
        )
        assert "not a valid PostgreSQL" in err, err
        assert rows_state() == expected_rows
        _, _, err = recovery(
            [
                "pg-restore",
                "--database",
                "zn_p014_synthetic",
                "--confirm-database",
                "wrong_database",
                "--input",
                str(dump_file),
            ],
            expect=EXIT_ERROR,
        )
        assert "confirmation does not match" in err, err
        assert rows_state() == expected_rows
        _, _, err = recovery(
            [
                "pg-restore",
                "--database",
                "zn_p014_synthetic",
                "--confirm-database",
                "zn_p014_synthetic",
                "--input",
                str(dump_file),
                "--sha256",
                "0" * 64,
            ],
            expect=EXIT_ERROR,
        )
        assert "sha256 does not match" in err, err
        assert rows_state() == expected_rows
        # Simulate loss and perform the real restore.
        psql("DROP TABLE synthetic_items;", db="zn_p014_synthetic")
        assert psql(
            "SELECT coalesce(to_regclass('public.synthetic_items')::text, 'absent');",
            db="zn_p014_synthetic",
        ) == "absent"
        pr, out, err = recovery(
            [
                "pg-restore",
                "--database",
                "zn_p014_synthetic",
                "--confirm-database",
                "zn_p014_synthetic",
                "--input",
                str(dump_file),
                "--sha256",
                dump_sha,
            ]
        )
        assert pr.get("pg_restore") == "PASS" and pr.get("sha256") == dump_sha, (pr, out, err)
        assert rows_state() == expected_rows, rows_state()
        print(
            "postgres_backup_restore=PASS database=synthetic rows=3 restore_sha256=verified "
            "negative_cases=3 existing_output_refused=yes"
        )

        # Restart persistence for PostgreSQL and Redis (AOF).
        stack_cmd(bash, "restart")
        assert_data_intact(expected_rows, marker_key, ttl_key, marker_value)
        print("restart_data_preserved=PASS postgres_rows=3 redis_marker_and_ttl=yes")

        # P0-16 local version handling with synthetic data kept intact.
        state_path = tmp / "state" / "state.json"
        failure_receipt = state_path.parent / "last-failure.json"
        d0, out, err = recovery(["status", "--state", str(state_path)])
        assert d0.get("state") == "missing", d0

        # 1) Controlled release failure: unhealthy candidate is rejected and previous is restored.
        bad, out, err = recovery(
            ["deploy", "--image", BROKEN_IMAGE, "--state", str(state_path), "--health-timeout", "100"],
            expect=EXIT_HEALTH,
            timeout=300,
        )
        assert bad.get("deploy") == "REJECTED" and bad.get("rolled_back") == "yes", (bad, out, err)
        assert bad.get("previous_restored") == "yes" and bad.get("previous_image") == PREV_IMAGE, bad
        state_doc = json.loads(state_path.read_text(encoding="utf-8"))
        assert state_doc["active"]["image"] == PREV_IMAGE and state_doc["active"]["image_id"] == prev_id, state_doc
        assert state_doc["previous"] is None, state_doc
        receipt = json.loads(failure_receipt.read_text(encoding="utf-8"))
        assert receipt["action"] == "deploy" and receipt["previous_restored"] is True, receipt
        assert "health check failed" in receipt["reason"], receipt
        d1 = recovery(["status", "--state", str(state_path)])[0]
        assert d1.get("state") == "match" and d1.get("app") == PREV_IMAGE and d1.get("app_image") == prev_id and d1.get("app_health") == "healthy", d1
        assert_data_intact(expected_rows, marker_key, ttl_key, marker_value)
        print(
            "controlled_release_failure=PASS candidate_unhealthy=yes auto_rolled_back=yes "
            "previous_restored=yes state_unchanged=yes data_intact=yes"
        )

        # 2) Healthy local new release succeeds and records previous version.
        dep, out, err = recovery(
            ["deploy", "--image", NEW_IMAGE, "--state", str(state_path), "--health-timeout", "100"],
            timeout=300,
        )
        assert dep.get("deploy") == "PASS" and dep.get("image_id") == new_id, (dep, out, err)
        assert dep.get("previous_image") == PREV_IMAGE and dep.get("previous_image_id") == prev_id, dep
        d2 = recovery(["status", "--state", str(state_path)])[0]
        assert d2.get("state") == "match" and d2.get("app") == NEW_IMAGE and d2.get("app_image") == new_id and d2.get("app_health") == "healthy", d2
        assert_data_intact(expected_rows, marker_key, ttl_key, marker_value)
        print("deploy_healthy_new=PASS image=%s revision=40eb10b9d67d state=active data_intact=yes" % NEW_IMAGE)

        # 3) Stale/no-op deploy of the already-active version is refused.
        _, _, err = recovery(
            ["deploy", "--image", NEW_IMAGE, "--state", str(state_path), "--health-timeout", "100"],
            expect=EXIT_CONFLICT,
            timeout=120,
        )
        assert "already the active version" in err, err
        state_doc = json.loads(state_path.read_text(encoding="utf-8"))
        assert state_doc["active"]["image"] == NEW_IMAGE and state_doc["previous"]["image"] == PREV_IMAGE, state_doc
        assert_data_intact(expected_rows, marker_key, ttl_key, marker_value)
        print("stale_noop_deploy_refused=PASS exit=4 state_unchanged=yes data_intact=yes")

        # 4) Stale local version state relative to live container is refused.
        drifted = tmp / "state" / "drifted.json"
        drifted_doc = json.loads(state_path.read_text(encoding="utf-8"))
        drifted_doc["active"] = {"image": PREV_IMAGE, "image_id": prev_id, "at": drifted_doc["active"]["at"]}
        drifted_doc["previous"] = {"image": NEW_IMAGE, "image_id": new_id, "at": drifted_doc["active"]["at"]}
        drifted.write_text(json.dumps(drifted_doc, ensure_ascii=True, indent=2) + "\n", encoding="utf-8", newline="\n")
        _, _, err = recovery(
            ["rollback", "--image", PREV_IMAGE, "--state", str(drifted), "--health-timeout", "100"],
            expect=EXIT_CONFLICT,
            timeout=120,
        )
        assert "stale relative to the running app image" in err, err
        d3 = recovery(["status", "--state", str(state_path)])[0]
        assert d3.get("app") == NEW_IMAGE and d3.get("app_image") == new_id and d3.get("app_health") == "healthy", d3
        print("stale_state_refused=PASS exit=4 live_container_unchanged=yes")

        # 5) Rollback to an unhealthy image is rejected and current healthy image restored.
        rb_bad, out, err = recovery(
            ["rollback", "--image", BROKEN_IMAGE, "--state", str(state_path), "--health-timeout", "100"],
            expect=EXIT_HEALTH,
            timeout=300,
        )
        assert rb_bad.get("rollback") == "REJECTED" and rb_bad.get("restored") == "yes", (rb_bad, out, err)
        assert rb_bad.get("active_image") == NEW_IMAGE and rb_bad.get("active_image_id") == new_id, rb_bad
        state_doc = json.loads(state_path.read_text(encoding="utf-8"))
        assert state_doc["active"]["image"] == NEW_IMAGE and state_doc["previous"]["image"] == PREV_IMAGE, state_doc
        receipt = json.loads(failure_receipt.read_text(encoding="utf-8"))
        assert receipt["action"] == "rollback" and receipt["previous_restored"] is True, receipt
        assert "failed health check" in receipt["reason"], receipt
        d4 = recovery(["status", "--state", str(state_path)])[0]
        assert d4.get("state") == "match" and d4.get("app") == NEW_IMAGE and d4.get("app_image") == new_id and d4.get("app_health") == "healthy", d4
        assert_data_intact(expected_rows, marker_key, ttl_key, marker_value)
        print(
            "rollback_unhealthy_rejected=PASS exit=5 current_restored=yes state_unchanged=yes data_intact=yes"
        )

        # 6) Rollback to a missing image is rejected without switching.
        _, _, err = recovery(
            ["rollback", "--image", "zeenet/php-fpm:does-not-exist", "--state", str(state_path)],
            expect=EXIT_ERROR,
            timeout=60,
        )
        assert "not available locally; rollback rejected" in err, err
        d5 = recovery(["status", "--state", str(state_path)])[0]
        assert d5.get("app") == NEW_IMAGE and d5.get("app_image") == new_id and d5.get("app_health") == "healthy", d5
        print("rollback_missing_target_rejected=PASS exit=2 live_container_unchanged=yes")

        # 7) Rollback to the previous healthy image succeeds and preserves data.
        rbk, out, err = recovery(
            ["rollback", "--image", PREV_IMAGE, "--state", str(state_path), "--health-timeout", "100"],
            timeout=300,
        )
        assert rbk.get("rollback") == "PASS" and rbk.get("image_id") == prev_id, (rbk, out, err)
        assert rbk.get("previous_image") == NEW_IMAGE and rbk.get("previous_image_id") == new_id, rbk
        d6 = recovery(["status", "--state", str(state_path)])[0]
        assert d6.get("state") == "match" and d6.get("app") == PREV_IMAGE and d6.get("app_image") == prev_id and d6.get("app_health") == "healthy", d6
        assert_data_intact(expected_rows, marker_key, ttl_key, marker_value)
        print("rollback_to_previous_healthy=PASS image=%s health=healthy data_intact=yes" % PREV_IMAGE)

        print("scope=local_test_profile_only synthetic_data_only github_mutation=no registry_push=no vps_deploy=no")
    finally:
        # Best-effort cleanup of synthetic data, base-compose normalization, and stack stop.
        try:
            if cleanup_state.get("scratch_created"):
                try:
                    psql("DROP DATABASE IF EXISTS zn_p014_synthetic;")
                except Exception:
                    pass
            try:
                redis_cli("DEL", "zn:p014:marker", "zn:p014:ttl")
            except Exception:
                pass
            try:
                stack_cmd(bash, "start")
            except Exception:
                pass
            cleanup_state["done"] = True
            try:
                stack_cmd(bash, "stop")
            except Exception:
                pass
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="zn-p01416-"))
    try:
        verify(tmp)
    except Exception as exc:  # noqa: BLE001 - concise failure without temp path
        detail = str(exc)
        for variant in {str(tmp), tmp.as_posix(), str(tmp).replace("\\", "/")}:
            detail = detail.replace(variant, "<tmp>")
        print("P0-14/P0-16 local recovery verification: FAIL")
        print("%s: %s" % (type(exc).__name__, detail))
        return 1
    print("P0-14/P0-16 local recovery verification: PASS")
    print("limits=local_synthetic_only real_vps_restore_not_claimed full_row_acceptance_blocked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
