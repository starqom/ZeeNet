#!/usr/bin/env python3
"""Versioned panel image build, verification, recreate, update and rollback helper.

Only local Docker and the repository are used. Secrets are never printed or
copied into state; the tool records sanitized image references, IDs and results
under ignored `.zeenet/local/panel/`. Live profile mutations require the
explicit `--allow-live` flag.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

EXIT_OK = 0
EXIT_ERROR = 2
EXIT_CONFLICT = 4
EXIT_HEALTH = 5
LOCK_SCHEMA = "zeenet-panel-image-lock-v1"
STATE_SCHEMA = "zeenet-panel-state-v1"
PROFILES = ("dev", "test", "live")
IMAGE_ID_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
IMAGE_REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:/-]{0,200}$")
PROFILE_ENV = {"dev": "local", "test": "testing", "live": "production"}
TARGET_FOR_PROFILE = {"dev": "app", "test": "test", "live": "app"}


class PanelError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def repo_root(value: str | None) -> Path:
    root = Path(value or ".").resolve()
    if not (root / "infra" / "compose.yaml").is_file() or not (root / "release" / "panel.lock.json").is_file():
        raise PanelError(EXIT_ERROR, "repository root is missing infra/compose.yaml or release/panel.lock.json")
    return root


def run(cmd, cwd: Path | None = None, env: dict | None = None, timeout: float = 120, input_data=None):
    try:
        return subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            env=env,
            input=input_data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise PanelError(EXIT_ERROR, "required command not found: %s" % cmd[0]) from exc
    except subprocess.TimeoutExpired as exc:
        raise PanelError(EXIT_ERROR, "command timed out after %.0fs: %s" % (timeout, cmd[0])) from exc


def text(data: bytes | None) -> str:
    return (data or b"").decode("utf-8", "replace").strip()


def detail_of(proc) -> str:
    raw = (text(proc.stderr) + " " + text(proc.stdout)).strip()
    clean = " ".join(raw.split())
    return clean[:240] if clean else "no detail"


def git_text(repo: Path, args) -> str:
    proc = run(["git", "-C", str(repo)] + list(args), timeout=30)
    if proc.returncode != 0:
        raise PanelError(EXIT_ERROR, "git command failed: %s" % args[0])
    return text(proc.stdout)


def source_revision(repo: Path) -> tuple[str, bool]:
    head = git_text(repo, ["rev-parse", "HEAD"])
    if not re.fullmatch(r"[0-9a-f]{40}", head):
        raise PanelError(EXIT_ERROR, "HEAD is not a valid commit id")
    dirty = bool(git_text(repo, ["status", "--porcelain"]))
    return head, dirty


def load_lock(repo: Path) -> dict:
    try:
        lock = json.loads((repo / "release" / "panel.lock.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PanelError(EXIT_ERROR, "panel image lock is unreadable") from exc
    if not isinstance(lock, dict) or lock.get("schema") != LOCK_SCHEMA:
        raise PanelError(EXIT_ERROR, "panel image lock schema is invalid")
    image = lock.get("image")
    if not isinstance(image, dict) or not all(
        isinstance(image.get(k), str) and image.get(k) for k in ("repository", "test_repository", "version", "php_image", "composer_image")
    ):
        raise PanelError(EXIT_ERROR, "panel image lock metadata is incomplete")
    return lock


def profile_file(repo: Path, profile: str) -> Path:
    name = "live.env.example" if profile == "live" else "%s.env" % profile
    path = repo / "infra" / "env" / name
    if not path.is_file():
        raise PanelError(EXIT_ERROR, "Compose profile is missing for %s" % profile)
    return path


def profile_values(repo: Path, profile: str) -> dict:
    values = {}
    for line in profile_file(repo, profile).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise PanelError(EXIT_ERROR, "Compose profile line is malformed")
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def context_digest(repo: Path) -> str:
    """Hash only the files that enter the panel image build context."""
    tracked = [
        ".dockerignore",
        "artisan",
        "composer.json",
        "composer.lock",
        "phpunit.xml",
        "infra/php/healthcheck.php",
        "infra/php/conf/zz-zn-fpm.conf",
        "infra/smoke/public/index.php",
    ]
    trees = [
        "app",
        "bootstrap",
        "config",
        "database",
        "public",
        "routes",
        "tests",
        "infra/panel",
    ]
    paths = []
    for rel in tracked:
        path = repo / rel
        if not path.is_file():
            raise PanelError(EXIT_ERROR, "panel image input is missing: %s" % rel)
        paths.append(rel)
    for rel in trees:
        root = repo / rel
        if not root.is_dir():
            raise PanelError(EXIT_ERROR, "panel image input directory is missing: %s" % rel)
        for child in sorted(root.rglob("*")):
            if not child.is_file():
                continue
            relchild = child.relative_to(repo).as_posix()
            if relchild.startswith(("bootstrap/cache/", "storage/")):
                continue
            paths.append(relchild)
    digest = hashlib.sha256()
    for rel in sorted(set(paths)):
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        try:
            digest.update((repo / rel).read_bytes())
        except OSError as exc:
            raise PanelError(EXIT_ERROR, "panel image input is unreadable: %s" % rel) from exc
        digest.update(b"\0")
    return digest.hexdigest()[:8]


def default_image(repo: Path, profile: str) -> str:
    lock = load_lock(repo)
    image = lock["image"]
    head, dirty = source_revision(repo)
    version = image["version"]
    if not re.fullmatch(r"[0-9A-Za-z_.-]{1,64}", version):
        raise PanelError(EXIT_ERROR, "panel image version is invalid")
    short = head[:12]
    if dirty:
        short += "-modified-" + context_digest(repo)
    repository = image["test_repository"] if profile == "test" else image["repository"]
    tag = "%s:%s-%s" % (repository, version, short)
    if len(tag) > 200 or not IMAGE_REF_RE.fullmatch(tag):
        raise PanelError(EXIT_ERROR, "derived panel image reference is invalid")
    return tag


def ensure_ignored(repo: Path, path: Path) -> None:
    try:
        rel = path.resolve().relative_to(repo)
    except ValueError:
        return
    proc = run(["git", "-C", str(repo), "check-ignore", "-q", "--", rel.as_posix()], timeout=15)
    if proc.returncode != 0:
        raise PanelError(EXIT_ERROR, "refusing to write non-ignored local state: %s" % rel.as_posix())


def write_json_private(repo: Path, path: Path, data: dict) -> None:
    ensure_ignored(repo, path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.parent / (".%s.tmp-%s" % (path.name, uuid.uuid4().hex))
        tmp.write_text(json.dumps(data, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(str(tmp), str(path))
    except OSError as exc:
        raise PanelError(EXIT_ERROR, "cannot write local panel state") from exc


def state_path(repo: Path, profile: str) -> Path:
    return repo / ".zeenet" / "local" / "panel" / ("state-%s.json" % profile)


def load_state(repo: Path, profile: str) -> dict | None:
    path = state_path(repo, profile)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PanelError(EXIT_ERROR, "local panel state is unreadable; refusing to continue") from exc
    if not isinstance(data, dict) or data.get("schema") != STATE_SCHEMA or data.get("profile") != profile:
        raise PanelError(EXIT_ERROR, "local panel state is corrupt or for another profile")
    for label in ("active", "previous"):
        record = data.get(label)
        if record is None and label == "previous":
            continue
        if not isinstance(record, dict) or set(record) != {"image", "image_id", "at"}:
            raise PanelError(EXIT_ERROR, "local panel state %s record is invalid" % label)
        if not isinstance(record["image"], str) or not IMAGE_REF_RE.fullmatch(record["image"]):
            raise PanelError(EXIT_ERROR, "local panel state image reference is invalid")
        if not isinstance(record["image_id"], str) or not IMAGE_ID_RE.fullmatch(record["image_id"]):
            raise PanelError(EXIT_ERROR, "local panel state image id is invalid")
        if not isinstance(record["at"], str) or len(record["at"]) < 10:
            raise PanelError(EXIT_ERROR, "local panel state timestamp is invalid")
    if data["previous"] is not None and data["previous"]["image_id"] == data["active"]["image_id"]:
        raise PanelError(EXIT_ERROR, "local panel state active/previous are identical")
    return data


def compose_env(repo: Path, profile: str, image_ref: str) -> dict:
    env = os.environ.copy()
    for key in (
        "COMPOSE_PROFILES",
        "ZN_ENV",
        "ZN_PROJECT_NAME",
        "ZN_HTTP_BIND",
        "ZN_HTTP_PORT",
        "ZN_SECRETS_DIR",
        "ZN_DB_NAME",
        "ZN_DB_USER",
        "ZN_APP_ENV",
        "ZN_SOURCE_REVISION",
        "ZN_PANEL_IMAGE",
    ):
        env.pop(key, None)
    head, dirty = source_revision(repo)
    env["ZN_APP_ENV"] = PROFILE_ENV[profile]
    env["ZN_SOURCE_REVISION"] = head + ("-modified" if dirty else "")
    env["ZN_PANEL_IMAGE"] = image_ref
    return env


def compose_cmd(repo: Path, profile: str, image_ref: str, args) -> list[str]:
    infra = repo / "infra"
    env_name = profile_file(repo, profile).name
    cmd = [
        "docker",
        "compose",
        "-p",
        "zeenet-%s" % profile,
        "--env-file",
        "env/%s" % env_name,
        "-f",
        "compose.yaml",
        "-f",
        "compose.panel.yaml",
    ]
    if profile == "live":
        cmd += ["-f", "compose.live.yaml"]
    if profile in ("dev", "live"):
        cmd += ["--profile", "outbox"]
    if profile == "dev":
        cmd += ["--profile", "dev-collector"]
    cmd += list(args)
    return cmd


def compose(repo: Path, profile: str, image_ref: str, args, timeout: float = 120, input_data=None):
    return run(
        compose_cmd(repo, profile, image_ref, args),
        cwd=repo / "infra",
        env=compose_env(repo, profile, image_ref),
        timeout=timeout,
        input_data=input_data,
    )


def compose_ok(repo: Path, profile: str, image_ref: str, args, timeout: float = 120, input_data=None):
    proc = compose(repo, profile, image_ref, args, timeout=timeout, input_data=input_data)
    if proc.returncode != 0:
        raise PanelError(EXIT_ERROR, "docker compose %s failed: %s" % (args[0], detail_of(proc)))
    return proc


def image_id(repo: Path, ref: str) -> str:
    proc = run(["docker", "image", "inspect", ref, "--format", "{{.Id}}"], timeout=30)
    if proc.returncode != 0:
        raise PanelError(EXIT_ERROR, "image is not available locally: %s" % ref)
    value = text(proc.stdout)
    if not IMAGE_ID_RE.fullmatch(value):
        raise PanelError(EXIT_ERROR, "image id is invalid")
    return value


def image_labels(repo: Path, ref: str) -> dict:
    proc = run(["docker", "image", "inspect", ref, "--format", "{{json .Config.Labels}}"], timeout=30)
    if proc.returncode != 0:
        raise PanelError(EXIT_ERROR, "image is not available locally: %s" % ref)
    try:
        value = json.loads(text(proc.stdout) or "{}")
    except json.JSONDecodeError as exc:
        raise PanelError(EXIT_ERROR, "image labels are unreadable") from exc
    return value if isinstance(value, dict) else {}


def image_size(repo: Path, ref: str) -> int:
    proc = run(["docker", "image", "inspect", ref, "--format", "{{.Size}}"], timeout=30)
    if proc.returncode != 0:
        raise PanelError(EXIT_ERROR, "image is not available locally: %s" % ref)
    try:
        return int(text(proc.stdout))
    except ValueError as exc:
        raise PanelError(EXIT_ERROR, "image size is unreadable") from exc


def php_probe_script(lock: dict) -> str:
    required = list(lock["image"].get("required_extensions", []))
    forbidden = list(lock["image"].get("forbidden_extensions", []))
    return r"""
require '/srv/zeenet/vendor/autoload.php';
$required = %s;
$forbidden = %s;
$out = ['php_version' => PHP_VERSION, 'redis_version' => phpversion('redis'), 'required' => [], 'forbidden' => [], 'ini' => [], 'classmap' => 0, 'phpunit_class' => false, 'server_options' => false];
foreach ($required as $ext) { $out['required'][$ext] = extension_loaded($ext); }
foreach ($forbidden as $ext) { $out['forbidden'][$ext] = extension_loaded($ext); }
foreach (['opcache.enable','opcache.validate_timestamps','opcache.memory_consumption','opcache.interned_strings_buffer','opcache.max_accelerated_files','expose_php','display_errors','memory_limit'] as $key) {
    $out['ini'][$key] = ini_get($key);
}
$classmap = @include '/srv/zeenet/vendor/composer/autoload_classmap.php';
$out['classmap'] = is_array($classmap) ? count($classmap) : 0;
$out['phpunit_class'] = class_exists('PHPUnit\\Framework\\TestCase');
echo json_encode($out, JSON_THROW_ON_ERROR), PHP_EOL;
""" % (json.dumps(required), json.dumps(forbidden))


def verify_image(repo: Path, profile: str, ref: str) -> dict:
    lock = load_lock(repo)
    expected_target = TARGET_FOR_PROFILE[profile]
    labels = image_labels(repo, ref)
    if labels.get("zeenet.panel.version") != lock["image"]["version"]:
        raise PanelError(EXIT_ERROR, "image version label does not match release/panel.lock.json")
    if labels.get("zeenet.panel.target") != expected_target:
        raise PanelError(EXIT_ERROR, "image target label does not match profile %s" % profile)
    for label_name, lock_key in (
        ("zeenet.panel.php_base", "php_image"),
        ("zeenet.panel.composer_base", "composer_image"),
        ("zeenet.panel.pecl_redis", "pecl_redis"),
    ):
        if labels.get(label_name) != lock["image"].get(lock_key):
            raise PanelError(EXIT_ERROR, "image base metadata label does not match release/panel.lock.json: %s" % label_name)
    if not labels.get("org.opencontainers.image.revision"):
        raise PanelError(EXIT_ERROR, "image revision label is missing")
    size = image_size(repo, ref)
    max_size = int(lock.get("runtime", {}).get("max_image_bytes", 0))
    if max_size and size > max_size:
        raise PanelError(EXIT_ERROR, "image size exceeds release/panel.lock.json limit")
    php_version = re.search(r"php:([0-9]+\.[0-9]+\.[0-9]+)-", lock["image"]["php_image"])
    if not php_version:
        raise PanelError(EXIT_ERROR, "locked PHP version cannot be derived")
    expected_php = php_version.group(1)
    runtime = lock.get("runtime", {})
    forbidden_commands = list(runtime.get("forbidden_commands", []))
    forbidden_paths = list(runtime.get("forbidden_paths", []))
    script = r"""
set -eu
printf 'php_version=%s\n' "$(php -r 'echo PHP_VERSION;')"
php -r __PHP_PROBE__
for c in __FORBIDDEN_CMDS__; do
    if command -v "$c" >/dev/null 2>&1; then printf 'forbidden_cmd=%s\n' "$c"; fi
done
for p in __FORBIDDEN_PATHS__; do
    if [ -e "$p" ]; then printf 'forbidden_path=%s\n' "$p"; fi
done
if command -v su-exec >/dev/null 2>&1 && id www-data >/dev/null 2>&1; then printf 'su_exec=yes\n'; else printf 'su_exec=no\n'; fi
printf 'cache_files=%s\n' "$(find /srv/zeenet/bootstrap/cache -maxdepth 1 -type f -name '*.php' 2>/dev/null | wc -l | tr -d ' ')"
if [ -d /srv/zeenet/tests ]; then printf 'tests_dir=yes\n'; else printf 'tests_dir=no\n'; fi
if [ -d /srv/zeenet/vendor/phpunit ]; then printf 'phpunit_dir=yes\n'; else printf 'phpunit_dir=no\n'; fi
if [ -x /srv/zeenet/vendor/bin/phpunit ]; then printf 'phpunit_bin=yes\n'; else printf 'phpunit_bin=no\n'; fi
if [ -f /srv/zeenet/phpunit.xml ]; then printf 'phpunit_xml=yes\n'; else printf 'phpunit_xml=no\n'; fi
"""
    script = (
        script.replace("__PHP_PROBE__", shell_quote(php_probe_script(lock)))
        .replace("__FORBIDDEN_CMDS__", " ".join(shell_quote(c) for c in forbidden_commands))
        .replace("__FORBIDDEN_PATHS__", " ".join(shell_quote(p) for p in forbidden_paths))
    )
    proc = run(["docker", "run", "--rm", "--entrypoint", "sh", ref, "-ec", script], timeout=60)
    if proc.returncode != 0:
        raise PanelError(EXIT_ERROR, "image runtime probe failed: %s" % detail_of(proc))
    lines = text(proc.stdout).splitlines()
    values = {}
    probe_json = None
    for line in lines:
        if line.startswith("{"):
            probe_json = line
        elif "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
    if values.get("php_version") != expected_php:
        raise PanelError(EXIT_ERROR, "image PHP version does not match the locked base image")
    if probe_json is None:
        raise PanelError(EXIT_ERROR, "image PHP probe returned no data")
    try:
        probe = json.loads(probe_json)
    except json.JSONDecodeError as exc:
        raise PanelError(EXIT_ERROR, "image PHP probe output is unreadable") from exc
    locked_redis = lock["image"].get("pecl_redis", "")
    if locked_redis.startswith("redis-") and probe.get("redis_version") != locked_redis[len("redis-"):]:
        raise PanelError(EXIT_ERROR, "image Redis extension version does not match release/panel.lock.json")
    for name in lock["image"].get("required_extensions", []):
        if probe.get("required", {}).get(name) is not True:
            raise PanelError(EXIT_ERROR, "required PHP extension is missing: %s" % name)
    for name in lock["image"].get("forbidden_extensions", []):
        if probe.get("forbidden", {}).get(name) is not False:
            raise PanelError(EXIT_ERROR, "forbidden PHP extension is present: %s" % name)
    ini = probe.get("ini", {})
    if (
        str(ini.get("opcache.enable")) != "1"
        or str(ini.get("opcache.validate_timestamps")) != "0"
        or str(ini.get("opcache.memory_consumption")) != "64"
        or str(ini.get("opcache.interned_strings_buffer")) != "16"
        or str(ini.get("opcache.max_accelerated_files")) != "10000"
        or str(ini.get("expose_php")) in ("1", "On", "true")
        or str(ini.get("display_errors")) in ("1", "On", "true")
        or str(ini.get("memory_limit")) != "128M"
    ):
        raise PanelError(EXIT_ERROR, "production PHP/OPcache ini is not applied")
    min_classes = runtime.get("min_autoload_classes")
    if not isinstance(min_classes, int) or min_classes < 1:
        raise PanelError(EXIT_ERROR, "release/panel.lock.json min_autoload_classes is invalid")
    if int(probe.get("classmap", 0)) < min_classes:
        raise PanelError(EXIT_ERROR, "optimized Composer classmap is missing or too small")
    forbidden_cmds = sorted(line.split("=", 1)[1] for line in lines if line.startswith("forbidden_cmd="))
    forbidden_path_hits = sorted(line.split("=", 1)[1] for line in lines if line.startswith("forbidden_path="))
    if forbidden_cmds:
        raise PanelError(EXIT_ERROR, "forbidden build tool present in runtime image: %s" % ",".join(forbidden_cmds))
    if forbidden_path_hits:
        raise PanelError(EXIT_ERROR, "forbidden runtime path present in image")
    if values.get("su_exec") != "yes":
        raise PanelError(EXIT_ERROR, "su-exec or www-data is missing from runtime image")
    if values.get("cache_files") != "0":
        raise PanelError(EXIT_ERROR, "secret-bearing Laravel cache files were baked into the image")
    if expected_target == "app":
        if values.get("tests_dir") != "no" or values.get("phpunit_dir") != "no" or values.get("phpunit_bin") != "no" or probe.get("phpunit_class") is not False:
            raise PanelError(EXIT_ERROR, "production image contains development test dependencies")
    else:
        if values.get("tests_dir") != "yes" or values.get("phpunit_dir") != "yes" or values.get("phpunit_bin") != "yes" or values.get("phpunit_xml") != "yes" or probe.get("phpunit_class") is not True:
            raise PanelError(EXIT_ERROR, "test image is missing PHPUnit/test files")
    return {"image": ref, "image_id": image_id(repo, ref), "bytes": size, "target": expected_target, "labels": labels}


def shell_quote(value: str) -> str:
    return "'" + value.replace("'", "'\"'\"'") + "'"


def build_image(repo: Path, profile: str, tag_override: str | None = None) -> dict:
    lock = load_lock(repo)
    tag = tag_override or default_image(repo, profile)
    if not IMAGE_REF_RE.fullmatch(tag):
        raise PanelError(EXIT_ERROR, "invalid image tag")
    target = TARGET_FOR_PROFILE[profile]
    head, dirty = source_revision(repo)
    revision = head + ("-modified" if dirty else "")
    if tag_override is None:
        try:
            existing = verify_image(repo, profile, tag)
        except PanelError:
            existing = None
        if existing is not None and existing["labels"].get("org.opencontainers.image.revision") == revision:
            existing.update({"revision": revision, "version": lock["image"]["version"]})
            return existing
    dockerfile = lock.get("context", {}).get("dockerfile", "infra/panel/Dockerfile")
    if not (repo / dockerfile).is_file():
        raise PanelError(EXIT_ERROR, "panel Dockerfile is missing")
    cmd = [
        "docker",
        "build",
        "--pull=false",
        "-f",
        dockerfile,
        "--target",
        target,
        "--label",
        "zeenet.panel.version=%s" % lock["image"]["version"],
        "--label",
        "zeenet.panel.target=%s" % target,
        "--label",
        "org.opencontainers.image.version=%s" % lock["image"]["version"],
        "--label",
        "org.opencontainers.image.revision=%s" % revision,
        "-t",
        tag,
        ".",
    ]
    proc = run(cmd, cwd=repo, timeout=900)
    if proc.returncode != 0:
        raise PanelError(EXIT_ERROR, "docker build failed: %s" % detail_of(proc))
    info = verify_image(repo, profile, tag)
    info.update({"revision": revision, "version": lock["image"]["version"]})
    return info


def inspect_service(repo: Path, profile: str, image_ref: str, service: str) -> dict:
    proc = compose(repo, profile, image_ref, ["ps", "-q", service], timeout=30)
    if proc.returncode != 0:
        raise PanelError(EXIT_ERROR, "cannot locate %s container" % service)
    container = text(proc.stdout).splitlines()
    if not container or not container[0].strip():
        raise PanelError(EXIT_ERROR, "%s container is not created" % service)
    container_id = container[0].strip()
    fmt = "{{.State.Status}}|{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}|{{.Image}}|{{.Config.Image}}"
    info = run(["docker", "inspect", "--format", fmt, container_id], timeout=30)
    if info.returncode != 0:
        raise PanelError(EXIT_ERROR, "cannot inspect %s container" % service)
    parts = text(info.stdout).split("|", 3)
    if len(parts) != 4:
        raise PanelError(EXIT_ERROR, "%s container inspection is unreadable" % service)
    return {
        "service": service,
        "container": container_id,
        "status": parts[0],
        "health": parts[1],
        "image_id": parts[2],
        "image": parts[3],
    }


def inspect_service_unchecked(repo: Path, profile: str, image_ref: str, service: str) -> dict | None:
    try:
        return inspect_service(repo, profile, image_ref, service)
    except PanelError:
        return None


def require_stack_healthy(repo: Path, profile: str, image_ref: str) -> dict:
    services = {}
    for name in ("app", "nginx", "postgres", "redis"):
        services[name] = inspect_service(repo, profile, image_ref, name)
    bad = [name for name, info in services.items() if info["status"] != "running" or info["health"] != "healthy"]
    if bad:
        raise PanelError(EXIT_ERROR, "%s stack is not healthy: %s" % (profile, ",".join(bad)))
    return services


def wait_service_healthy(repo: Path, profile: str, image_ref: str, service: str, expected_id: str | None, timeout: float):
    deadline = time.monotonic() + timeout
    last = "unknown"
    while True:
        try:
            info = inspect_service(repo, profile, image_ref, service)
        except PanelError as exc:
            last = str(exc)
        else:
            last = "%s/%s" % (info["status"], info["health"])
            if info["status"] not in ("running", "restarting"):
                return False, "status:" + last
            if info["health"] == "unhealthy":
                return False, "unhealthy"
            if info["health"] == "healthy" and (expected_id is None or info["image_id"] == expected_id):
                return True, last
        if time.monotonic() >= deadline:
            return False, "timeout:" + last
        time.sleep(0.5)


def http_json(port: int, path: str, timeout: float = 10.0):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    url = "http://127.0.0.1:%d%s" % (port, path)
    try:
        with opener.open(url, timeout=timeout) as response:
            return getattr(response, "status", response.getcode()), response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()
    except (urllib.error.URLError, OSError, ValueError):
        return 0, b""


def verify_http(repo: Path, profile: str, timeout: float = 15.0):
    values = profile_values(repo, profile)
    try:
        port = int(values.get("ZN_HTTP_PORT", "8282"))
    except ValueError as exc:
        raise PanelError(EXIT_ERROR, "profile HTTP port is invalid") from exc
    deadline = time.monotonic() + timeout
    last = "unknown"
    while True:
        status, body = http_json(port, "/api/v1/ready", timeout=5.0)
        if status == 200:
            try:
                payload = json.loads(body.decode("utf-8", "replace"))
            except json.JSONDecodeError:
                payload = None
            if isinstance(payload, dict) and payload.get("status") == "ready" and payload.get("postgres") is True and payload.get("redis") is True:
                status2, body2 = http_json(port, "/api/v1/health", timeout=5.0)
                try:
                    health_payload = json.loads(body2.decode("utf-8", "replace"))
                except json.JSONDecodeError:
                    health_payload = None
                if status2 == 200 and health_payload == {"status": "ok"}:
                    status3, _ = http_json(port, "/healthz", timeout=5.0)
                    if status3 == 200:
                        return True, "ready"
                    last = "healthz=%d" % status3
                else:
                    last = "health=%d" % status2
            else:
                last = "ready_json_invalid"
        else:
            last = "ready_http=%d" % status
        if time.monotonic() >= deadline:
            return False, last
        time.sleep(0.5)


def verify_runtime_cache(repo: Path, profile: str, image_ref: str) -> None:
    proc = compose(
        repo,
        profile,
        image_ref,
        [
            "exec",
            "-T",
            "app",
            "sh",
            "-ec",
            "stat -f -c 'fs|%T' /srv/zeenet/bootstrap/cache; stat -c '%a|%U|%G' /srv/zeenet/bootstrap/cache /srv/zeenet/bootstrap/cache/config.php /srv/zeenet/bootstrap/cache/packages.php /srv/zeenet/bootstrap/cache/routes-v7.php /srv/zeenet/bootstrap/cache/services.php",
        ],
        timeout=30,
    )
    if proc.returncode != 0:
        raise PanelError(EXIT_ERROR, "runtime cache verification failed: %s" % detail_of(proc))
    rows = [line.strip() for line in text(proc.stdout).splitlines() if line.strip()]
    if len(rows) != 6:
        raise PanelError(EXIT_ERROR, "runtime cache statistics are incomplete")
    if rows[0] != "fs|tmpfs":
        raise PanelError(EXIT_ERROR, "runtime cache is not stored on tmpfs")
    for row in rows[1:]:
        parts = row.split("|")
        if len(parts) != 3:
            raise PanelError(EXIT_ERROR, "runtime cache statistics are malformed")
        try:
            mode = int(parts[0], 8)
        except ValueError as exc:
            raise PanelError(EXIT_ERROR, "runtime cache mode is invalid") from exc
        if mode & 0o077 or parts[1] != "www-data" or parts[2] != "www-data":
            raise PanelError(EXIT_ERROR, "runtime cache permissions are too broad or wrong owner")
    ext = compose(
        repo,
        profile,
        image_ref,
        ["exec", "-T", "-u", "www-data", "app", "php", "-r", 'exit(extension_loaded("redis") && extension_loaded("pdo_pgsql") ? 0 : 1);'],
        timeout=30,
    )
    if ext.returncode != 0:
        raise PanelError(EXIT_ERROR, "runtime PHP extensions are unavailable to www-data")


def extra_services(profile: str) -> list[str]:
    if profile == "dev":
        return ["worker", "scheduler", "collector"]
    if profile == "live":
        return ["worker", "scheduler"]
    return []


def refresh_extra_services(repo: Path, profile: str, image_ref: str, timeout: float = 60.0, force: bool = False) -> list[str]:
    services = extra_services(profile)
    if not services:
        return []
    args = ["up", "-d", "--wait", "--wait-timeout", str(int(timeout))]
    if force:
        args.append("--force-recreate")
    args += ["--no-deps"] + services
    proc = compose(repo, profile, image_ref, args, timeout=timeout + 30)
    if proc.returncode != 0:
        raise PanelError(EXIT_HEALTH, "runtime services failed: %s" % detail_of(proc))
    return services


def recreate_nginx(repo: Path, profile: str, image_ref: str) -> tuple[bool, str]:
    proc = compose(repo, profile, image_ref, ["up", "-d", "--no-deps", "--force-recreate", "nginx"], timeout=120)
    if proc.returncode != 0:
        return False, "nginx_recreate_failed:" + detail_of(proc)
    nginx = inspect_service_unchecked(repo, profile, image_ref, "nginx")
    if nginx is None:
        return False, "nginx_missing"
    ok, detail = wait_service_healthy(repo, profile, image_ref, "nginx", nginx["image_id"], 60.0)
    if not ok:
        return False, "nginx_" + detail
    return True, "healthy"


def switch_image(repo: Path, profile: str, image_ref: str, expected_id: str, timeout: float):
    try:
        proc = compose(repo, profile, image_ref, ["up", "-d", "--no-deps", "--force-recreate", "app"], timeout=180)
        if proc.returncode != 0:
            return False, "compose_up_failed:" + detail_of(proc)
        ok, detail = wait_service_healthy(repo, profile, image_ref, "app", expected_id, timeout)
        if not ok:
            return False, "app_" + detail
        ok, detail = recreate_nginx(repo, profile, image_ref)
        if not ok:
            return False, detail
        try:
            verify_runtime_cache(repo, profile, image_ref)
        except PanelError as exc:
            return False, "cache_check_failed:" + str(exc)
        ok, detail = verify_http(repo, profile, timeout=min(15.0, timeout))
        if not ok:
            return False, "http_" + detail
        return True, "healthy"
    except PanelError as exc:
        return False, "switch_failed:" + str(exc)


def migrate(repo: Path, profile: str, image_ref: str) -> None:
    proc = compose(
        repo,
        profile,
        image_ref,
        ["exec", "-T", "-u", "www-data", "app", "php", "artisan", "migrate", "--force"],
        timeout=120,
    )
    if proc.returncode != 0:
        raise PanelError(EXIT_ERROR, "database migration failed: %s" % detail_of(proc))


def write_failure_receipt(repo: Path, profile: str, action: str, candidate: dict, previous: dict | None, reason: str, restored: bool) -> None:
    clean = " ".join(reason.split())
    code_raw = clean.split(":", 1)[0]
    reason_code = code_raw[:64] if re.fullmatch(r"[A-Za-z0-9_.-]+", code_raw) else "failure"
    receipt = {
        "schema": "zeenet-panel-failure-v1",
        "utc": utc_now(),
        "profile": profile,
        "action": action,
        "candidate": candidate,
        "previous": previous,
        "reason_code": reason_code,
        "reason_detail": clean[:200],
        "restored": restored,
    }
    path = repo / ".zeenet" / "local" / "panel" / "failures" / ("%s-%s.json" % (profile, uuid.uuid4().hex))
    try:
        write_json_private(repo, path, receipt)
    except PanelError:
        pass


def cmd_default_image(args) -> int:
    repo = repo_root(args.repo)
    print(default_image(repo, args.profile))
    return EXIT_OK


def cmd_active_image(args) -> int:
    repo = repo_root(args.repo)
    state = load_state(repo, args.profile)
    print(state["active"]["image"] if state else default_image(repo, args.profile))
    return EXIT_OK


def cmd_build(args) -> int:
    repo = repo_root(args.repo)
    info = build_image(repo, args.profile, args.tag)
    print(
        "build=PASS profile=%s target=%s image=%s image_id=%s bytes=%d revision=%s version=%s"
        % (args.profile, info["target"], info["image"], info["image_id"], info["bytes"], info["revision"], info["version"])
    )
    return EXIT_OK


def cmd_verify_image(args) -> int:
    repo = repo_root(args.repo)
    info = verify_image(repo, args.profile, args.image)
    print(
        "verify_image=PASS profile=%s target=%s image=%s image_id=%s bytes=%d"
        % (args.profile, info["target"], info["image"], info["image_id"], info["bytes"])
    )
    return EXIT_OK


def require_live_flag(args) -> None:
    if args.profile == "live" and not getattr(args, "allow_live", False):
        raise PanelError(EXIT_CONFLICT, "live profile mutation requires the explicit --allow-live flag")


def cmd_update(args) -> int:
    require_live_flag(args)
    repo = repo_root(args.repo)
    state = load_state(repo, args.profile)
    if state is None:
        raise PanelError(
            EXIT_CONFLICT,
            "no recorded panel image state exists; run start (and --allow-live for live after owner approval) for the initial cutover before using update",
        )
    if args.image:
        candidate_ref = args.image
        if not IMAGE_REF_RE.fullmatch(candidate_ref):
            raise PanelError(EXIT_ERROR, "candidate image reference is invalid")
        info = verify_image(repo, args.profile, candidate_ref)
        candidate_id = info["image_id"]
        candidate_ref = args.image
    else:
        candidate_ref = default_image(repo, args.profile)
        info = build_image(repo, args.profile)
        candidate_id = info["image_id"]
    running_image = state["active"]["image"]
    services = require_stack_healthy(repo, args.profile, running_image)
    live_app = services["app"]
    if image_id(repo, running_image) != state["active"]["image_id"]:
        raise PanelError(EXIT_CONFLICT, "recorded active panel image tag no longer matches local state; update refused")
    if state["active"]["image_id"] != live_app["image_id"]:
        raise PanelError(EXIT_CONFLICT, "local panel state is stale relative to the running app image; update refused")
    if candidate_id == live_app["image_id"]:
        raise PanelError(EXIT_CONFLICT, "candidate image is already active; no-op update refused")
    previous = {"image": state["active"]["image"], "image_id": state["active"]["image_id"], "at": state["active"]["at"]}
    ok, detail = switch_image(repo, args.profile, candidate_ref, candidate_id, args.health_timeout)
    if ok:
        try:
            migrate(repo, args.profile, candidate_ref)
        except PanelError as exc:
            ok, detail = False, "migration_failed:" + str(exc)
    if ok:
        try:
            refresh_extra_services(repo, args.profile, candidate_ref, 60.0)
        except PanelError as exc:
            ok, detail = False, "runtime_services_failed:" + str(exc)
    if not ok:
        restored_ok, restore_detail = switch_image(repo, args.profile, previous["image"], previous["image_id"], args.health_timeout)
        if restored_ok:
            try:
                refresh_extra_services(repo, args.profile, previous["image"], 60.0)
            except PanelError as exc:
                restored_ok, restore_detail = False, "runtime_services_failed:" + str(exc)
        restored = restored_ok
        write_failure_receipt(
            repo,
            args.profile,
            "update",
            {"image": candidate_ref, "image_id": candidate_id},
            previous,
            detail,
            restored,
        )
        print(
            "update=REJECTED profile=%s reason=%s restored=%s previous=%s candidate=%s candidate_image_id=%s"
            % (args.profile, detail, "yes" if restored else "no", previous["image"], candidate_ref, candidate_id)
        )
        if not restored:
            raise PanelError(EXIT_HEALTH, "update failed and previous image restore also failed: %s" % restore_detail)
        return EXIT_HEALTH
    new_state = {
        "schema": STATE_SCHEMA,
        "profile": args.profile,
        "active": {"image": candidate_ref, "image_id": candidate_id, "at": utc_now()},
        "previous": previous,
    }
    write_json_private(repo, state_path(repo, args.profile), new_state)
    print(
        "update=PASS profile=%s image=%s image_id=%s previous=%s previous_image_id=%s health=healthy "
        "data_services_touched=no state=%s"
        % (
            args.profile,
            candidate_ref,
            candidate_id,
            previous["image"],
            previous["image_id"],
            state_path(repo, args.profile).relative_to(repo).as_posix(),
        )
    )
    return EXIT_OK


def cmd_rollback(args) -> int:
    require_live_flag(args)
    repo = repo_root(args.repo)
    state = load_state(repo, args.profile)
    if state is None:
        raise PanelError(EXIT_CONFLICT, "no local panel state exists; a recorded previous image is required for rollback")
    current_ref = state["active"]["image"]
    services = require_stack_healthy(repo, args.profile, current_ref)
    live_app = services["app"]
    if image_id(repo, current_ref) != state["active"]["image_id"]:
        raise PanelError(EXIT_CONFLICT, "recorded active panel image tag no longer matches local state; rollback refused")
    if state["active"]["image_id"] != live_app["image_id"]:
        raise PanelError(EXIT_CONFLICT, "local panel state is stale relative to the running app image; rollback refused")
    if args.image:
        target_ref = args.image
        if not IMAGE_REF_RE.fullmatch(target_ref):
            raise PanelError(EXIT_ERROR, "rollback image reference is invalid")
        info = verify_image(repo, args.profile, target_ref)
        target_id = info["image_id"]
    else:
        if state["previous"] is None:
            raise PanelError(EXIT_CONFLICT, "no previous healthy panel image is recorded")
        target_ref = state["previous"]["image"]
        if not IMAGE_REF_RE.fullmatch(target_ref):
            raise PanelError(EXIT_ERROR, "rollback image reference is invalid")
        labels = image_labels(repo, target_ref)
        if labels.get("zeenet.panel.target") != TARGET_FOR_PROFILE[args.profile]:
            raise PanelError(EXIT_CONFLICT, "rollback target image target does not match profile")
        target_id = image_id(repo, target_ref)
        if target_id != state["previous"]["image_id"]:
            raise PanelError(EXIT_CONFLICT, "recorded previous panel image id no longer matches local tag; rollback refused")
    if target_id == live_app["image_id"]:
        raise PanelError(EXIT_CONFLICT, "rollback target image is already active")
    ok, detail = switch_image(repo, args.profile, target_ref, target_id, args.health_timeout)
    if ok:
        try:
            refresh_extra_services(repo, args.profile, target_ref, 60.0)
        except PanelError as exc:
            ok, detail = False, "runtime_services_failed:" + str(exc)
    if not ok:
        restored_ok, restore_detail = switch_image(repo, args.profile, state["active"]["image"], state["active"]["image_id"], args.health_timeout)
        if restored_ok:
            try:
                refresh_extra_services(repo, args.profile, state["active"]["image"], 60.0)
            except PanelError as exc:
                restored_ok, restore_detail = False, "runtime_services_failed:" + str(exc)
        write_failure_receipt(
            repo,
            args.profile,
            "rollback",
            {"image": target_ref, "image_id": target_id},
            state["active"],
            detail,
            restored_ok,
        )
        print(
            "rollback=REJECTED profile=%s reason=%s restored=%s active_image=%s active_image_id=%s target=%s target_image_id=%s"
            % (args.profile, detail, "yes" if restored_ok else "no", state["active"]["image"], state["active"]["image_id"], target_ref, target_id)
        )
        if not restored_ok:
            raise PanelError(EXIT_HEALTH, "rollback failed and active image restore also failed: %s" % restore_detail)
        return EXIT_HEALTH
    new_state = {
        "schema": STATE_SCHEMA,
        "profile": args.profile,
        "active": {"image": target_ref, "image_id": target_id, "at": utc_now()},
        "previous": {"image": state["active"]["image"], "image_id": state["active"]["image_id"], "at": state["active"]["at"]},
    }
    write_json_private(repo, state_path(repo, args.profile), new_state)
    print(
        "rollback=PASS profile=%s image=%s image_id=%s previous=%s previous_image_id=%s health=healthy data_services_touched=no"
        % (args.profile, target_ref, target_id, state["active"]["image"], state["active"]["image_id"])
    )
    return EXIT_OK


def cmd_recreate(args) -> int:
    require_live_flag(args)
    repo = repo_root(args.repo)
    state = load_state(repo, args.profile)
    if state is not None:
        if args.image and args.image != state["active"]["image"]:
            raise PanelError(EXIT_CONFLICT, "recreate --image does not match the recorded active panel image")
        image_ref = state["active"]["image"]
        image_expected = state["active"]["image_id"]
        if not IMAGE_REF_RE.fullmatch(image_ref):
            raise PanelError(EXIT_ERROR, "recreate image reference is invalid")
        labels = image_labels(repo, image_ref)
        if labels.get("zeenet.panel.target") != TARGET_FOR_PROFILE[args.profile] or labels.get("zeenet.panel.version") is None:
            raise PanelError(EXIT_CONFLICT, "recreate image is not a verified panel image for this profile")
        actual_id = image_id(repo, image_ref)
        if image_expected != actual_id:
            raise PanelError(EXIT_CONFLICT, "recorded panel image id no longer matches local tag; recreate refused")
    elif args.image:
        image_ref = args.image
        if not IMAGE_REF_RE.fullmatch(image_ref):
            raise PanelError(EXIT_ERROR, "recreate image reference is invalid")
        info = verify_image(repo, args.profile, image_ref)
        actual_id = info["image_id"]
        image_expected = actual_id
    else:
        raise PanelError(EXIT_CONFLICT, "no local panel state exists; pass --image or run update first")
    services = {}
    for name in ("app", "postgres", "redis"):
        services[name] = inspect_service_unchecked(repo, args.profile, image_ref, name)
    if any(services[name] is None for name in ("app", "postgres", "redis")):
        raise PanelError(EXIT_ERROR, "stack containers are missing; run start instead of recreate")
    if services["app"]["image_id"] != actual_id and state is not None:
        raise PanelError(EXIT_CONFLICT, "local panel state is stale relative to the running app image; recreate refused")
    for name in ("postgres", "redis"):
        if services[name]["status"] != "running" or services[name]["health"] != "healthy":
            raise PanelError(EXIT_ERROR, "%s is not healthy; recreate refused" % name)
    targets = ["app"]
    runtime_targets = []
    extras = extra_services(args.profile)
    for name in extras:
        info = inspect_service_unchecked(repo, args.profile, image_ref, name)
        if info is not None and info["status"] == "running":
            runtime_targets.append(name)
    proc = compose(repo, args.profile, image_ref, ["up", "-d", "--force-recreate", "--no-deps", "app"], timeout=180)
    if proc.returncode != 0:
        raise PanelError(EXIT_ERROR, "recreate failed: %s" % detail_of(proc))
    ok, detail = wait_service_healthy(repo, args.profile, image_ref, "app", actual_id, args.health_timeout)
    if not ok:
        raise PanelError(EXIT_HEALTH, "recreated app failed health: %s" % detail)
    ok, detail = recreate_nginx(repo, args.profile, image_ref)
    if not ok:
        raise PanelError(EXIT_HEALTH, "nginx failed after recreate: %s" % detail)
    verify_runtime_cache(repo, args.profile, image_ref)
    ok, detail = verify_http(repo, args.profile)
    if not ok:
        raise PanelError(EXIT_HEALTH, "readiness failed after recreate: %s" % detail)
    if runtime_targets:
        proc = compose(
            repo,
            args.profile,
            image_ref,
            ["up", "-d", "--force-recreate", "--no-deps", "--wait", "--wait-timeout", "60"] + runtime_targets,
            timeout=120,
        )
        if proc.returncode != 0:
            raise PanelError(EXIT_HEALTH, "runtime services failed after recreate: %s" % detail_of(proc))
        targets += runtime_targets
    print(
        "recreate=PASS profile=%s image=%s image_id=%s services=%s health=healthy data_services_touched=no"
        % (args.profile, image_ref, actual_id, ",".join(targets))
    )
    return EXIT_OK


def cmd_start(args) -> int:
    require_live_flag(args)
    repo = repo_root(args.repo)
    state = load_state(repo, args.profile)
    if state is not None:
        image_ref = state["active"]["image"]
        info = verify_image(repo, args.profile, image_ref)
        if info["image_id"] != state["active"]["image_id"]:
            raise PanelError(EXIT_CONFLICT, "recorded active panel image id no longer matches the local tag; rebuild with a new tag and run update")
    else:
        image_ref = default_image(repo, args.profile)
        info = build_image(repo, args.profile)
    expected_id = info["image_id"]
    compose_ok(
        repo,
        args.profile,
        image_ref,
        ["up", "-d", "--wait", "--wait-timeout", "180", "postgres", "redis", "app", "nginx"],
        timeout=220,
    )
    app_info = inspect_service(repo, args.profile, image_ref, "app")
    if app_info["image_id"] != expected_id:
        raise PanelError(EXIT_CONFLICT, "running app image does not match the active panel image; use update or recreate")
    verify_runtime_cache(repo, args.profile, image_ref)
    migrate(repo, args.profile, image_ref)
    refresh_extra_services(repo, args.profile, image_ref, 60.0)
    ok, detail = verify_http(repo, args.profile, timeout=30.0)
    if not ok:
        raise PanelError(EXIT_HEALTH, "start readiness failed: %s" % detail)
    if state is None:
        new_state = {
            "schema": STATE_SCHEMA,
            "profile": args.profile,
            "active": {"image": image_ref, "image_id": expected_id, "at": utc_now()},
            "previous": None,
        }
        write_json_private(repo, state_path(repo, args.profile), new_state)
    print(
        "start=PASS profile=%s image=%s image_id=%s health=healthy state=%s"
        % (args.profile, image_ref, expected_id, state_path(repo, args.profile).relative_to(repo).as_posix())
    )
    return EXIT_OK


def cmd_tests(args) -> int:
    if args.profile != "test":
        raise PanelError(EXIT_CONFLICT, "PHPUnit runs only against the isolated test profile")
    repo = repo_root(args.repo)
    lock = load_lock(repo)
    tag = "%s:%s-verify" % (lock["image"]["test_repository"], lock["image"]["version"])
    if not IMAGE_REF_RE.fullmatch(tag):
        raise PanelError(EXIT_ERROR, "derived verification image reference is invalid")
    for name in ("postgres", "redis"):
        info = inspect_service_unchecked(repo, args.profile, tag, name)
        if info is None or info["status"] != "running" or info["health"] != "healthy":
            raise PanelError(EXIT_ERROR, "test %s service is not healthy; run panel.sh test start first" % name)
    build_image(repo, args.profile, tag)
    proc = compose(
        repo,
        args.profile,
        tag,
        ["run", "--rm", "--no-deps", "-T", "app", "php", "vendor/bin/phpunit", "--do-not-cache-result"],
        timeout=300,
    )
    if proc.stdout:
        sys.stdout.write(proc.stdout.decode("utf-8", "replace"))
        sys.stdout.flush()
    if proc.stderr:
        sys.stderr.write(proc.stderr.decode("utf-8", "replace"))
        sys.stderr.flush()
    return proc.returncode


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ZeeNet versioned panel image lifecycle helper.")
    parser.add_argument("--repo", default=".", help="Repository root (default: current directory)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("default-image", help="Print the deterministic default image tag for a profile")
    p.add_argument("--profile", required=True, choices=PROFILES)
    p.set_defaults(func=cmd_default_image)

    p = sub.add_parser("active-image", help="Print the recorded active image tag or the default tag")
    p.add_argument("--profile", required=True, choices=PROFILES)
    p.set_defaults(func=cmd_active_image)

    p = sub.add_parser("build", help="Build and verify the versioned image for a profile")
    p.add_argument("--profile", required=True, choices=PROFILES)
    p.add_argument("--tag")
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("verify-image", help="Verify an existing image against the panel lock and runtime rules")
    p.add_argument("--profile", required=True, choices=PROFILES)
    p.add_argument("--image", required=True)
    p.set_defaults(func=cmd_verify_image)

    p = sub.add_parser("start", help="Start the profile stack from the recorded or freshly built panel image")
    p.add_argument("--profile", required=True, choices=PROFILES)
    p.add_argument("--health-timeout", type=float, default=120.0)
    p.add_argument("--allow-live", action="store_true")
    p.set_defaults(func=cmd_start)

    p = sub.add_parser("tests", help="Build the current test image and run PHPUnit in an isolated one-off container")
    p.add_argument("--profile", required=True, choices=PROFILES)
    p.set_defaults(func=cmd_tests)

    p = sub.add_parser("update", help="Build or verify a candidate image, recreate runtime services and record state")
    p.add_argument("--profile", required=True, choices=PROFILES)
    p.add_argument("--image")
    p.add_argument("--health-timeout", type=float, default=120.0)
    p.add_argument("--allow-live", action="store_true")
    p.set_defaults(func=cmd_update)

    p = sub.add_parser("rollback", help="Switch back to the recorded previous healthy panel image")
    p.add_argument("--profile", required=True, choices=PROFILES)
    p.add_argument("--image")
    p.add_argument("--health-timeout", type=float, default=120.0)
    p.add_argument("--allow-live", action="store_true")
    p.set_defaults(func=cmd_rollback)

    p = sub.add_parser("recreate", help="Force-recreate runtime services from the active immutable image")
    p.add_argument("--profile", required=True, choices=PROFILES)
    p.add_argument("--image")
    p.add_argument("--health-timeout", type=float, default=120.0)
    p.add_argument("--allow-live", action="store_true")
    p.set_defaults(func=cmd_recreate)
    return parser


def main(argv=None) -> int:
    args = make_parser().parse_args(argv)
    try:
        return args.func(args)
    except PanelError as exc:
        sys.stderr.write("ERROR[%d]: %s\n" % (exc.code, exc))
        return exc.code


if __name__ == "__main__":
    sys.exit(main())
