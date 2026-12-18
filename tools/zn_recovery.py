#!/usr/bin/env python3
"""Local-only P0-14/P0-16 backup, data-protection, and version/rollback helper.

This tool manages only the local `test` Compose profile of the P0-04 baseline
using the already-running local Docker daemon and synthetic/local data:

* `pg-backup` / `pg-restore` - custom-format PostgreSQL dump and restore with
  explicit database confirmation and archive integrity checks.
* `redis-check` / `redis-backup` - verify runtime Redis protection settings and
  copy a manual RDB snapshot to an ignored/private local file.
* `deploy` / `rollback` / `status` - local app-image version state with real
  container health/HTTP checks, automatic restoration of the previous healthy
  image on failed deploy, and rejection of unhealthy/stale rollback targets.

It is deliberately conservative: it never contacts GitHub, a registry, a VPS,
or a production database; it never removes named volumes; it never prints
secret values; and it records only local ignored state/receipts. Local fixture
results are not real-VPS acceptance evidence for P0-14/P0-16.

Exit codes: 0 success; 2 invalid input, guard refusal, missing/corrupt state
or archive; 4 conflict/stale version state; 5 health check failed/rejected.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

STATE_SCHEMA = "zeenet-local-recovery-state-v1"
FAILURE_SCHEMA = "zeenet-local-recovery-failure-v1"
ALLOWED_ENV = "test"
DEFAULT_STATE = Path(".zeenet/local/recovery/state.json")
LOCAL_STATE_DIR = Path(".zeenet/local/recovery")

EXIT_OK = 0
EXIT_ERROR = 2
EXIT_CONFLICT = 4
EXIT_HEALTH = 5

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
IMAGE_ID_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
DB_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,62}$")
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z$")


class RecoveryError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def repo_root(value: str) -> Path:
    root = Path(value or ".").resolve()
    if not (root / "infra" / "compose.yaml").is_file():
        raise RecoveryError(EXIT_ERROR, "repository root does not contain infra/compose.yaml")
    return root


def clean_env() -> dict:
    env = {
        key: value
        for key, value in os.environ.items()
        if key
        not in {
            "GIT_DIR",
            "GIT_WORK_TREE",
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
    return env


def run_cmd(args, cwd=None, timeout=120, input_data=None):
    try:
        return subprocess.run(
            [str(arg) for arg in args],
            cwd=str(cwd) if cwd is not None else None,
            env=clean_env(),
            input=input_data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise RecoveryError(EXIT_ERROR, "required command is not available: %s" % args[0]) from exc
    except subprocess.TimeoutExpired as exc:
        raise RecoveryError(EXIT_ERROR, "command timed out: %s" % args[0]) from exc
    except OSError as exc:
        raise RecoveryError(EXIT_ERROR, "cannot execute command: %s" % args[0]) from exc


def parse_env_file(path: Path) -> dict:
    values = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise RecoveryError(EXIT_ERROR, "environment profile is unreadable: %s" % path.name) from exc
    for line in lines:
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise RecoveryError(EXIT_ERROR, "environment profile line is malformed")
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def require_test_env(env_name: str) -> None:
    if env_name != ALLOWED_ENV:
        raise RecoveryError(
            EXIT_ERROR,
            "this local recovery helper only manages the local test profile; staging/VPS deployment is blocked",
        )


def compose(repo: Path, args, override_path=None, timeout=120, input_data=None):
    require_test_env(ALLOWED_ENV)
    infra = repo / "infra"
    if not (infra / "compose.yaml").is_file() or not (infra / "env" / "test.env").is_file():
        raise RecoveryError(EXIT_ERROR, "test Compose profile is missing")
    command = [
        "docker",
        "compose",
        "--env-file",
        "env/test.env",
        "-f",
        "compose.yaml",
    ]
    if override_path is not None:
        command += ["-f", str(override_path)]
    command += list(args)
    return run_cmd(command, cwd=infra, timeout=timeout, input_data=input_data)


def compose_output(repo: Path, args, override_path=None, timeout=120, input_data=None) -> bytes:
    proc = compose(repo, args, override_path=override_path, timeout=timeout, input_data=input_data)
    if proc.returncode != 0:
        detail = " ".join((proc.stdout + b" " + proc.stderr).decode("utf-8", "replace").strip().split())[:240]
        raise RecoveryError(EXIT_ERROR, "docker compose %s failed: %s" % (args[0], detail or "no detail"))
    return proc.stdout


def ensure_ignored(repo: Path, path: Path) -> None:
    try:
        rel = path.resolve().relative_to(repo)
    except ValueError:
        return
    proc = run_cmd(["git", "-C", str(repo), "check-ignore", "-q", "--", rel.as_posix()], timeout=15)
    if proc.returncode != 0:
        raise RecoveryError(EXIT_ERROR, "refusing to write non-ignored local state path: %s" % rel.as_posix())


def sha256_bytes(data: bytes) -> str:
    import hashlib

    return hashlib.sha256(data).hexdigest()


def read_file_bytes(path: Path, label: str) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        raise RecoveryError(EXIT_ERROR, "%s is unreadable" % label) from exc


def write_private_file(repo: Path, path: Path, data: bytes, force: bool = False) -> None:
    ensure_ignored(repo, path)
    if path.exists() and not force:
        raise RecoveryError(EXIT_ERROR, "output file already exists; pass --force to replace it")
    parent = path.parent
    try:
        parent.mkdir(parents=True, exist_ok=True)
        tmp = parent / (".%s.tmp-%s" % (path.name, uuid.uuid4().hex))
        tmp.write_bytes(data)
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(str(tmp), str(path))
    except OSError as exc:
        raise RecoveryError(EXIT_ERROR, "cannot write output file") from exc
    finally:
        try:
            if "tmp" in locals() and tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def validate_db_name(value: str, label: str) -> str:
    if not isinstance(value, str) or not DB_RE.fullmatch(value):
        raise RecoveryError(EXIT_ERROR, "%s name is invalid" % label)
    return value


def validate_sha(value: str, label: str) -> str:
    if not isinstance(value, str) or not SHA256_RE.fullmatch(value.lower()):
        raise RecoveryError(EXIT_ERROR, "%s sha256 is invalid" % label)
    return value.lower()


def postgres_script(repo: Path, script: str, extra_arg: str, timeout=180, input_data=None) -> bytes:
    return compose_output(
        repo,
        ["exec", "-T", "postgres", "sh", "-ec", script, "sh", extra_arg],
        timeout=timeout,
        input_data=input_data,
    )


def cmd_pg_backup(args) -> int:
    repo = repo_root(args.repo)
    database = validate_db_name(args.database, "database")
    script = 'PGPASSWORD="$(cat /run/secrets/postgres_password)" exec pg_dump -U "$POSTGRES_USER" -d "$1" -Fc'
    data = postgres_script(repo, script, database, timeout=args.timeout)
    if len(data) < 5 or not data.startswith(b"PGDMP"):
        raise RecoveryError(EXIT_ERROR, "pg_dump did not return a valid custom-format archive")
    output = Path(args.output)
    write_private_file(repo, output, data, force=args.force)
    print(
        "pg_backup=PASS database=%s bytes=%d sha256=%s path=%s"
        % (database, len(data), sha256_bytes(data), output.as_posix())
    )
    return EXIT_OK


def cmd_pg_restore(args) -> int:
    repo = repo_root(args.repo)
    database = validate_db_name(args.database, "database")
    confirm = validate_db_name(args.confirm_database, "confirm-database")
    if confirm != database:
        raise RecoveryError(EXIT_ERROR, "restore database confirmation does not match the target database")
    source = Path(args.input)
    data = read_file_bytes(source, "backup input")
    if len(data) < 5 or not data.startswith(b"PGDMP"):
        raise RecoveryError(EXIT_ERROR, "backup input is not a valid PostgreSQL custom-format archive")
    digest = sha256_bytes(data)
    if args.sha256 and validate_sha(args.sha256, "backup") != digest:
        raise RecoveryError(EXIT_ERROR, "backup input sha256 does not match the expected digest")
    # No --clean here: restoring must never drop existing objects automatically.
    script = (
        'PGPASSWORD="$(cat /run/secrets/postgres_password)" exec pg_restore '
        '-U "$POSTGRES_USER" -d "$1" --no-owner --exit-on-error'
    )
    compose_output(
        repo,
        ["exec", "-T", "postgres", "sh", "-ec", script, "sh", database],
        timeout=args.timeout,
        input_data=data,
    )
    print(
        "pg_restore=PASS database=%s bytes=%d sha256=%s"
        % (database, len(data), digest)
    )
    return EXIT_OK


def redis_cli(repo: Path, *cli_args, timeout=60) -> str:
    script = 'REDISCLI_AUTH="$(cat /run/secrets/redis_password)" exec redis-cli --no-auth-warning "$@"'
    proc = compose(
        repo,
        ["exec", "-T", "redis", "sh", "-ec", script, "sh"] + [str(arg) for arg in cli_args],
        timeout=timeout,
    )
    if proc.returncode != 0:
        raise RecoveryError(EXIT_ERROR, "authenticated Redis command failed")
    return proc.stdout.decode("utf-8", "replace")


def redis_value(repo: Path, *cli_args) -> str:
    lines = [line.strip() for line in redis_cli(repo, *cli_args).splitlines()]
    if len(lines) < 2:
        raise RecoveryError(EXIT_ERROR, "unexpected Redis CONFIG reply")
    return lines[1]


def cmd_redis_check(args) -> int:
    repo = repo_root(args.repo)
    unauth = compose(repo, ["exec", "-T", "redis", "redis-cli", "--no-auth-warning", "ping"], timeout=30)
    unauth_text = (unauth.stdout + unauth.stderr).decode("utf-8", "replace").strip()
    if "NOAUTH" not in unauth_text:
        raise RecoveryError(EXIT_ERROR, "unauthenticated Redis PING was not rejected with NOAUTH")
    appendonly = redis_value(repo, "CONFIG", "GET", "appendonly")
    appendfsync = redis_value(repo, "CONFIG", "GET", "appendfsync")
    policy = redis_value(repo, "CONFIG", "GET", "maxmemory-policy")
    save = redis_value(repo, "CONFIG", "GET", "save")
    maxmemory = redis_value(repo, "CONFIG", "GET", "maxmemory")
    if appendonly != "yes" or appendfsync != "everysec":
        raise RecoveryError(EXIT_ERROR, "Redis AOF protection settings are not as expected")
    if policy != "noeviction":
        raise RecoveryError(EXIT_ERROR, "Redis maxmemory-policy is not noeviction")
    if save != "":
        raise RecoveryError(EXIT_ERROR, "Redis automatic RDB save is expected to be disabled (AOF is authoritative persistence)")
    if maxmemory != "67108864":
        raise RecoveryError(EXIT_ERROR, "Redis maxmemory is not the reviewed 64 MiB baseline")
    print(
        "redis_config=PASS appendonly=yes appendfsync=everysec maxmemory_policy=noeviction "
        "save=disabled auth_required=yes maxmemory=64mb"
    )
    return EXIT_OK


def cmd_redis_backup(args) -> int:
    repo = repo_root(args.repo)
    reply = redis_cli(repo, "SAVE", timeout=120).strip()
    if reply != "OK":
        raise RecoveryError(EXIT_ERROR, "Redis SAVE did not return OK")
    proc = compose(repo, ["exec", "-T", "redis", "cat", "/data/dump.rdb"], timeout=120)
    if proc.returncode != 0:
        raise RecoveryError(EXIT_ERROR, "cannot read Redis snapshot from the local test volume")
    data = proc.stdout
    if len(data) < 9 or not data.startswith(b"REDIS"):
        raise RecoveryError(EXIT_ERROR, "Redis snapshot is missing or has an invalid header")
    output = Path(args.output)
    write_private_file(repo, output, data, force=args.force)
    print(
        "redis_backup=PASS bytes=%d sha256=%s path=%s"
        % (len(data), sha256_bytes(data), output.as_posix())
    )
    return EXIT_OK


def inspect_service(repo: Path, service: str, override_path=None) -> dict:
    proc = compose(repo, ["ps", "-q", service], override_path=override_path, timeout=30)
    if proc.returncode != 0:
        raise RecoveryError(EXIT_ERROR, "cannot locate local %s container" % service)
    container = proc.stdout.decode("utf-8", "replace").strip().splitlines()
    if not container or not container[0].strip():
        raise RecoveryError(EXIT_ERROR, "local %s container is not created" % service)
    container_id = container[0].strip()
    fmt = "{{.State.Status}}|{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}|{{.Image}}|{{.Config.Image}}"
    info = run_cmd(["docker", "inspect", "--format", fmt, container_id], timeout=30)
    if info.returncode != 0:
        raise RecoveryError(EXIT_ERROR, "cannot inspect local %s container" % service)
    parts = info.stdout.decode("utf-8", "replace").strip().split("|", 3)
    if len(parts) != 4:
        raise RecoveryError(EXIT_ERROR, "local %s container inspection is unreadable" % service)
    return {
        "service": service,
        "container": container_id,
        "status": parts[0],
        "health": parts[1],
        "image_id": parts[2],
        "image": parts[3],
    }


def require_stack_healthy(repo: Path) -> dict:
    services = {name: inspect_service(repo, name) for name in ("app", "nginx", "postgres", "redis")}
    bad = [name for name, info in services.items() if info["status"] != "running" or info["health"] != "healthy"]
    if bad:
        raise RecoveryError(EXIT_ERROR, "local test stack is not healthy: %s" % ",".join(bad))
    return services


def image_inspect(ref: str) -> str:
    proc = run_cmd(["docker", "image", "inspect", ref, "--format", "{{.Id}}"], timeout=30)
    if proc.returncode != 0:
        raise RecoveryError(EXIT_ERROR, "image is not available locally: %s" % ref)
    image_id = proc.stdout.decode("utf-8", "replace").strip()
    if not IMAGE_ID_RE.fullmatch(image_id):
        raise RecoveryError(EXIT_ERROR, "local image id is invalid")
    return image_id


def make_override(repo: Path, image_ref: str) -> Path:
    state_dir = repo / LOCAL_STATE_DIR
    ensure_ignored(repo, state_dir / "state.json")
    try:
        state_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise RecoveryError(EXIT_ERROR, "cannot create local recovery state directory") from exc
    path = state_dir / (".compose-override-%s.yaml" % uuid.uuid4().hex)
    payload = ("services:\n  app:\n    image: %s\n" % json.dumps(image_ref)).encode("utf-8")
    try:
        path.write_bytes(payload)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    except OSError as exc:
        raise RecoveryError(EXIT_ERROR, "cannot write temporary Compose override") from exc
    return path


def wait_healthy(repo: Path, service: str, expected_image_id: str, timeout: float, override_path) -> tuple:
    deadline = time.monotonic() + timeout
    last = "unknown"
    while True:
        info = inspect_service(repo, service, override_path=override_path)
        last = "%s/%s" % (info["status"], info["health"])
        if info["status"] != "running":
            return False, last
        if info["health"] == "unhealthy":
            return False, last
        if info["health"] == "healthy" and info["image_id"] == expected_image_id:
            return True, last
        if time.monotonic() >= deadline:
            return False, "timeout:" + last
        time.sleep(0.5)


def http_check(url: str, expect_json: bool = False, timeout: float = 4.0) -> tuple:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            status = getattr(response, "status", response.getcode())
            body = response.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError, ValueError):
        return False, "request_failed"
    if status != 200:
        return False, "http=%d" % status
    if expect_json:
        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            return False, "json_invalid"
        if not isinstance(payload, dict) or payload.get("ok") is not True:
            return False, "json_not_ok"
        if payload.get("postgres") != "ok" or payload.get("redis") != "ok":
            return False, "dependency_not_ok"
        if payload.get("env") != ALLOWED_ENV:
            return False, "env_mismatch"
        return True, "ok"
    if body != "ok\n":
        return False, "body_mismatch"
    return True, "ok"


def end_to_end_check(repo: Path, retries: int = 20) -> tuple:
    profile = parse_env_file(repo / "infra" / "env" / "test.env")
    bind = profile.get("ZN_HTTP_BIND")
    port = profile.get("ZN_HTTP_PORT")
    if bind not in ("127.0.0.1", "localhost") or not port or not port.isdigit():
        raise RecoveryError(EXIT_ERROR, "local test HTTP endpoint is not loopback-only")
    base = "http://%s:%s" % (bind, port)
    last = "unknown"
    for attempt in range(retries):
        ok_live, detail_live = http_check(base + "/healthz")
        ok_index, detail_index = http_check(base + "/", expect_json=True)
        if ok_live and ok_index:
            return True, "ok"
        last = "healthz=%s,index=%s" % (detail_live, detail_index)
        if attempt + 1 < retries:
            time.sleep(0.5)
    return False, last


def switch_app_image(repo: Path, image_ref: str, image_id: str, timeout: float) -> tuple:
    override = make_override(repo, image_ref)
    try:
        proc = compose(
            repo,
            ["up", "-d", "--no-deps", "--force-recreate", "app"],
            override_path=override,
            timeout=120,
        )
        if proc.returncode != 0:
            return False, "compose_up_failed"
        ok, detail = wait_healthy(repo, "app", image_id, timeout, override)
        if not ok:
            return False, "app_" + detail
        proc = compose(
            repo,
            ["up", "-d", "--no-deps", "--force-recreate", "nginx"],
            override_path=override,
            timeout=120,
        )
        if proc.returncode != 0:
            return False, "nginx_recreate_failed"
        nginx = inspect_service(repo, "nginx", override_path=override)
        ok_nginx, detail_nginx = wait_healthy(repo, "nginx", nginx["image_id"], 90.0, override)
        if not ok_nginx:
            return False, "nginx_" + detail_nginx
        ok_http, detail_http = end_to_end_check(repo)
        if not ok_http:
            return False, "http_" + detail_http
        return True, "healthy"
    finally:
        try:
            override.unlink()
        except OSError:
            pass


def validate_record(data, label: str, allow_none=False):
    if data is None and allow_none:
        return None
    if not isinstance(data, dict) or set(data) != {"image", "image_id", "at"}:
        raise RecoveryError(EXIT_ERROR, "%s record is corrupt or incomplete" % label)
    if not isinstance(data["image"], str) or not data["image"] or len(data["image"]) > 200:
        raise RecoveryError(EXIT_ERROR, "%s image reference is invalid" % label)
    if not isinstance(data["image_id"], str) or not IMAGE_ID_RE.fullmatch(data["image_id"]):
        raise RecoveryError(EXIT_ERROR, "%s image id is invalid" % label)
    if not isinstance(data["at"], str) or not ISO_RE.fullmatch(data["at"]):
        raise RecoveryError(EXIT_ERROR, "%s timestamp is invalid" % label)
    return data


def validate_state(data) -> dict:
    if not isinstance(data, dict) or set(data) != {"schema", "env", "active", "previous"}:
        raise RecoveryError(EXIT_ERROR, "local version state is corrupt or incomplete")
    if data.get("schema") != STATE_SCHEMA or data.get("env") != ALLOWED_ENV:
        raise RecoveryError(EXIT_ERROR, "local version state schema/environment is invalid")
    validate_record(data.get("active"), "active")
    validate_record(data.get("previous"), "previous", allow_none=True)
    if data["previous"] is not None and data["previous"]["image_id"] == data["active"]["image_id"]:
        raise RecoveryError(EXIT_ERROR, "local version state active/previous are identical")
    return data


def state_path_for(repo: Path, value: str) -> Path:
    return Path(value) if value else repo / DEFAULT_STATE


def load_state(repo: Path, path: Path):
    if not path.exists():
        return None
    data = read_file_bytes(path, "local version state")
    try:
        raw = data.decode("utf-8")
        parsed = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RecoveryError(EXIT_ERROR, "local version state is malformed") from exc
    if "\r" in raw or raw.startswith("\ufeff"):
        raise RecoveryError(EXIT_ERROR, "local version state is malformed")
    return validate_state(parsed)


def write_json_private(repo: Path, path: Path, data: dict, force: bool = True) -> None:
    payload = (json.dumps(data, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("utf-8")
    write_private_file(repo, path, payload, force=force)


def live_record(info: dict) -> dict:
    return {"image": info["image"], "image_id": info["image_id"], "at": utc_now()}


def load_or_init_state(repo: Path, path: Path, live_app: dict) -> tuple:
    state = load_state(repo, path)
    created = False
    if state is None:
        state = {
            "schema": STATE_SCHEMA,
            "env": ALLOWED_ENV,
            "active": live_record(live_app),
            "previous": None,
        }
        validate_state(state)
        write_json_private(repo, path, state)
        created = True
    elif state["active"]["image_id"] != live_app["image_id"]:
        raise RecoveryError(
            EXIT_CONFLICT,
            "local version state is stale relative to the running app image; reconcile manually before deploy/rollback",
        )
    return state, created


def write_failure_receipt(repo: Path, state_path: Path, action: str, candidate: dict, active: dict, reason: str, restored: bool) -> None:
    path = state_path.parent / "last-failure.json"
    data = {
        "schema": FAILURE_SCHEMA,
        "at": utc_now(),
        "action": action,
        "candidate": candidate,
        "active": active,
        "reason": reason,
        "previous_restored": bool(restored),
    }
    try:
        ensure_ignored(repo, path)
        write_json_private(repo, path, data)
    except RecoveryError:
        # Failure receipt is evidence convenience; never mask the primary result.
        pass


def cmd_status(args) -> int:
    repo = repo_root(args.repo)
    services = {name: inspect_service(repo, name) for name in ("app", "nginx", "postgres", "redis")}
    path = state_path_for(repo, args.state)
    state = load_state(repo, path)
    if state is None:
        state_status = "missing"
        active_image = "none"
        previous_image = "none"
    elif state["active"]["image_id"] == services["app"]["image_id"]:
        state_status = "match"
        active_image = state["active"]["image"]
        previous_image = state["previous"]["image"] if state["previous"] else "none"
    else:
        state_status = "mismatch"
        active_image = state["active"]["image"]
        previous_image = state["previous"]["image"] if state["previous"] else "none"
    print(
        "status=ok app=%s app_image=%s app_health=%s nginx_health=%s postgres_health=%s redis_health=%s "
        "state=%s state_active=%s state_previous=%s"
        % (
            services["app"]["image"],
            services["app"]["image_id"],
            services["app"]["health"],
            services["nginx"]["health"],
            services["postgres"]["health"],
            services["redis"]["health"],
            state_status,
            active_image,
            previous_image,
        )
    )
    return EXIT_OK


def cmd_deploy(args) -> int:
    repo = repo_root(args.repo)
    services = require_stack_healthy(repo)
    live_app = services["app"]
    path = state_path_for(repo, args.state)
    state, created = load_or_init_state(repo, path, live_app)
    candidate_id = image_inspect(args.image)
    if candidate_id == state["active"]["image_id"]:
        active = dict(state["active"])
        write_failure_receipt(
            repo,
            path,
            "deploy",
            {"image": args.image, "image_id": candidate_id},
            {"image": active["image"], "image_id": active["image_id"]},
            "candidate image is already the active version; stale/no-op deploy refused",
            False,
        )
        raise RecoveryError(EXIT_CONFLICT, "candidate image is already the active version; stale/no-op deploy refused")
    ok, detail = switch_app_image(repo, args.image, candidate_id, args.health_timeout)
    if not ok:
        old = dict(state["active"])
        restored_ok, restored_detail = switch_app_image(repo, old["image"], old["image_id"], args.health_timeout)
        write_failure_receipt(
            repo,
            path,
            "deploy",
            {"image": args.image, "image_id": candidate_id},
            {"image": old["image"], "image_id": old["image_id"]},
            "candidate health check failed: " + detail,
            restored_ok,
        )
        if not restored_ok:
            raise RecoveryError(
                EXIT_HEALTH,
                "candidate failed health (%s) and previous healthy image restore also failed (%s)" % (detail, restored_detail),
            )
        print(
            "deploy=REJECTED reason=%s rolled_back=yes previous_restored=yes previous_image=%s previous_image_id=%s "
            "candidate_image=%s candidate_image_id=%s state=initialized:%s"
            % (detail, old["image"], old["image_id"], args.image, candidate_id, "yes" if created else "no")
        )
        return EXIT_HEALTH
    old = dict(state["active"])
    new_state = {
        "schema": STATE_SCHEMA,
        "env": ALLOWED_ENV,
        "active": {"image": args.image, "image_id": candidate_id, "at": utc_now()},
        "previous": {"image": old["image"], "image_id": old["image_id"], "at": old["at"]},
    }
    validate_state(new_state)
    write_json_private(repo, path, new_state)
    print(
        "deploy=PASS image=%s image_id=%s previous_image=%s previous_image_id=%s health=healthy "
        "state=%s data_service_touched=no"
        % (args.image, candidate_id, old["image"], old["image_id"], path.as_posix())
    )
    return EXIT_OK


def cmd_rollback(args) -> int:
    repo = repo_root(args.repo)
    services = require_stack_healthy(repo)
    live_app = services["app"]
    path = state_path_for(repo, args.state)
    state = load_state(repo, path)
    if state is None:
        raise RecoveryError(EXIT_CONFLICT, "no local version state exists; a healthy recorded rollback target is required")
    if state["active"]["image_id"] != live_app["image_id"]:
        raise RecoveryError(EXIT_CONFLICT, "local version state is stale relative to the running app image; rollback refused")
    try:
        target_id = image_inspect(args.image)
    except RecoveryError:
        write_failure_receipt(
            repo,
            path,
            "rollback",
            {"image": args.image, "image_id": "missing"},
            {"image": state["active"]["image"], "image_id": state["active"]["image_id"]},
            "rollback target image is not available locally",
            False,
        )
        raise RecoveryError(EXIT_ERROR, "rollback target image is not available locally; rollback rejected")
    if target_id == live_app["image_id"]:
        raise RecoveryError(EXIT_CONFLICT, "rollback target image is already active")
    ok, detail = switch_app_image(repo, args.image, target_id, args.health_timeout)
    if not ok:
        old = dict(state["active"])
        restored_ok, restored_detail = switch_app_image(repo, old["image"], old["image_id"], args.health_timeout)
        write_failure_receipt(
            repo,
            path,
            "rollback",
            {"image": args.image, "image_id": target_id},
            {"image": old["image"], "image_id": old["image_id"]},
            "rollback target failed health check: " + detail,
            restored_ok,
        )
        if not restored_ok:
            raise RecoveryError(
                EXIT_HEALTH,
                "rollback target failed health (%s) and current healthy image restore failed (%s)" % (detail, restored_detail),
            )
        print(
            "rollback=REJECTED reason=%s restored=yes active_image=%s active_image_id=%s target_image=%s target_image_id=%s"
            % (detail, old["image"], old["image_id"], args.image, target_id)
        )
        return EXIT_HEALTH
    old = dict(state["active"])
    new_state = {
        "schema": STATE_SCHEMA,
        "env": ALLOWED_ENV,
        "active": {"image": args.image, "image_id": target_id, "at": utc_now()},
        "previous": {"image": old["image"], "image_id": old["image_id"], "at": old["at"]},
    }
    validate_state(new_state)
    write_json_private(repo, path, new_state)
    print(
        "rollback=PASS image=%s image_id=%s previous_image=%s previous_image_id=%s health=healthy data_service_touched=no"
        % (args.image, target_id, old["image"], old["image_id"])
    )
    return EXIT_OK


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="ZeeNet local test-profile backup, Redis data-protection, and version/rollback helper (P0-14/P0-16 local portion)."
    )
    parser.add_argument("--repo", default=".", help="Repository root (default: current directory)")
    sub = parser.add_subparsers(dest="command", required=True)

    backup = sub.add_parser("pg-backup", help="Create a custom-format PostgreSQL dump from the local test stack")
    backup.add_argument("--env", default=ALLOWED_ENV)
    backup.add_argument("--database", required=True)
    backup.add_argument("--output", required=True)
    backup.add_argument("--force", action="store_true")
    backup.add_argument("--timeout", type=int, default=180)

    restore = sub.add_parser("pg-restore", help="Restore a custom-format PostgreSQL dump into an empty/prepared database")
    restore.add_argument("--env", default=ALLOWED_ENV)
    restore.add_argument("--database", required=True)
    restore.add_argument("--confirm-database", required=True, help="Must equal --database")
    restore.add_argument("--input", required=True)
    restore.add_argument("--sha256")
    restore.add_argument("--timeout", type=int, default=180)

    rcheck = sub.add_parser("redis-check", help="Verify Redis AOF/noeviction/auth protection settings")
    rcheck.add_argument("--env", default=ALLOWED_ENV)

    rbackup = sub.add_parser("redis-backup", help="Save and copy a Redis RDB snapshot from the local test stack")
    rbackup.add_argument("--env", default=ALLOWED_ENV)
    rbackup.add_argument("--output", required=True)
    rbackup.add_argument("--force", action="store_true")

    status = sub.add_parser("status", help="Show local stack health and version state")
    status.add_argument("--env", default=ALLOWED_ENV)
    status.add_argument("--state")

    deploy = sub.add_parser("deploy", help="Switch the local test app image after health checks; restore previous on failure")
    deploy.add_argument("--env", default=ALLOWED_ENV)
    deploy.add_argument("--image", required=True)
    deploy.add_argument("--state")
    deploy.add_argument("--health-timeout", type=float, default=120.0)

    rollback = sub.add_parser("rollback", help="Rollback the local test app image only to a healthy target; restore current on failure")
    rollback.add_argument("--env", default=ALLOWED_ENV)
    rollback.add_argument("--image", required=True)
    rollback.add_argument("--state")
    rollback.add_argument("--health-timeout", type=float, default=120.0)
    return parser


def main(argv=None) -> int:
    parser = make_parser()
    args = parser.parse_args(argv)
    try:
        if hasattr(args, "env"):
            require_test_env(args.env)
        if args.command == "pg-backup":
            return cmd_pg_backup(args)
        if args.command == "pg-restore":
            return cmd_pg_restore(args)
        if args.command == "redis-check":
            return cmd_redis_check(args)
        if args.command == "redis-backup":
            return cmd_redis_backup(args)
        if args.command == "status":
            return cmd_status(args)
        if args.command == "deploy":
            return cmd_deploy(args)
        if args.command == "rollback":
            return cmd_rollback(args)
        raise RecoveryError(EXIT_ERROR, "unknown command")
    except RecoveryError as exc:
        print("ERROR[%d]: %s" % (exc.code, exc.message), file=sys.stderr)
        return exc.code


if __name__ == "__main__":
    sys.exit(main())
