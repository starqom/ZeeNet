#!/usr/bin/env python3
"""Bounded, sanitized performance measurement and regression check for ZeeNet.

This tool only talks to the isolated test stack (`zeenet-test`, port 18080) and
refuses port 8282 or any non-test container. It seeds random synthetic fixtures
inside the test database/Redis, measures public and authenticated read paths,
runs a bounded concurrent read-only load sample, verifies runtime invariants
(no runtime code bind mounts, guarded runtime caches, production OPcache), and
compares results with absolute budgets (release/perf-budget.json) and optionally
a previous report for relative regression checks.

Never prints or stores cookies, CSRF tokens, secret values, or response bodies.
Reports contain only sanitized timings, counters, classifications and hashes.
"""
from __future__ import annotations

import argparse
import base64
import concurrent.futures
import datetime as dt
import http.client
import json
import os
import platform
import re
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_ERROR = 2
REPORT_SCHEMA = "zeenet-perf-report-v1"
BUDGET_SCHEMA = "zeenet-perf-budget-v1"
DEFAULT_OUTDIR = ".zeenet/local/perf/results"
DEFAULT_CONTAINER = "zeenet-test-app-1"
DEFAULT_PORT = 18080
HTTP_TIMEOUT_S = 15.0

# Endpoint identity, expected status and group. Expected statuses are part of
# the contract, not a hidden timeout/cache tweak.
SEQUENTIAL_ENDPOINTS = [
    ("public", "healthz", "/healthz", {200}, "none"),
    ("public", "health", "/api/v1/health", {200}, "none"),
    ("public", "version", "/api/v1/version", {200}, "none"),
    ("public", "ready", "/api/v1/ready", {200}, "none"),
    ("public", "csrf", "/api/v1/csrf", {200}, "anonymous"),
    ("public", "session_unauthenticated", "/api/v1/session", {401}, "anonymous"),
    ("authenticated", "session_authenticated", "/api/v1/session", {200}, "admin"),
    ("authenticated", "support_targets", "/api/v1/admin/support-targets", {200}, "admin"),
    ("authenticated", "settings_otp", "/api/v1/settings/otp", {200}, "admin"),
    ("authenticated", "admin_queue", "/api/v1/admin/queue", {200}, "admin"),
    ("authenticated", "dashboard", "/api/v1/dashboard", {200}, "none"),
    ("authenticated", "account", "/api/v1/accounts/{account}", {200}, "support"),
]
SEQUENTIAL_BY_NAME = {item[1]: item for item in SEQUENTIAL_ENDPOINTS}

FIXTURE_PHP = r"""<?php
require 'vendor/autoload.php';
$app = require 'bootstrap/app.php';
$app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();

use Illuminate\Cookie\CookieValuePrefix;
use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Facades\Crypt;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Str;

$payload = json_decode(base64_decode('__PAYLOAD__'), true, 512, JSON_THROW_ON_ERROR);
$ids = $payload['ids'];

function perfSession(array $data): array
{
    $name = config('session.cookie');
    $store = app('session')->driver();
    $sid = Str::random(40);
    $store->setId($sid);
    $store->start();
    $store->flush();
    $store->regenerateToken();
    $data['_token'] = $data['_token'] ?? Str::random(40);
    $store->put($data);
    $store->save();
    $prefix = CookieValuePrefix::create($name, app('encrypter')->getKey());
    $cookie = app('encrypter')->encrypt($prefix.$sid, false);

    return ['cookie_name' => $name, 'cookie_value' => $cookie, 'sid' => $sid, 'csrf' => $data['_token']];
}

function cleanupFixture(array $ids, array $sessions, ?string $seedKey = null): void
{
    $actors = $ids['actors'];
    $accounts = $ids['accounts'];
    if ($seedKey !== null && $seedKey !== '') {
        try {
            $stored = Cache::pull('zn_perf_sessions:'.$seedKey);
            if (is_array($stored)) {
                $sessions = array_merge($sessions, $stored);
            }
        } catch (\Throwable) {
        }
    }
    $handler = null;
    try {
        $handler = app('session')->driver()->getHandler();
    } catch (\Throwable) {
        $handler = null;
    }
    foreach ($sessions as $sid) {
        if (! is_string($sid) || ! preg_match('/\A[a-zA-Z0-9]{40}\z/', $sid)) {
            continue;
        }
        try {
            if ($handler) {
                $handler->destroy($sid);
            }
        } catch (\Throwable) {
        }
        try {
            Cache::forget($sid);
        } catch (\Throwable) {
        }
    }
    DB::table('panel_audit')->where(function ($q) use ($actors, $accounts): void {
        $q->whereIn('actor_id', $actors)->orWhereIn('target_id', $accounts);
    })->delete();
    DB::table('support_sessions')->where(function ($q) use ($actors, $accounts): void {
        $q->whereIn('actor_id', $actors)->orWhereIn('account_id', $accounts);
    })->delete();
    DB::table('panel_grants')->where(function ($q) use ($actors, $accounts): void {
        $q->whereIn('principal_id', $actors)->orWhereIn('account_id', $accounts);
    })->delete();
    DB::table('login_challenges')->whereIn('principal_id', $actors)->delete();
    DB::table('otp_dispatches')->whereIn('actor_id', $actors)->delete();
    DB::table('otp_settings')->where('owner_id', $ids['actors']['admin'])->where('id', 1)->delete();
    DB::table('panel_principals')->whereIn('id', $actors)->delete();
    DB::table('accounts')->whereIn('id', $accounts)->delete();
}

if ($payload['action'] === 'cleanup') {
    cleanupFixture($ids, $payload['sessions'] ?? [], $payload['seed_key'] ?? null);
    $actorIds = array_values($ids['actors']);
    $accountIds = array_values($ids['accounts']);
    $remaining = DB::table('panel_audit')->where(function ($q) use ($actorIds, $accountIds): void {
        $q->whereIn('actor_id', $actorIds)->orWhereIn('target_id', $accountIds);
    })->count();
    $remaining += DB::table('support_sessions')->where(function ($q) use ($actorIds, $accountIds): void {
        $q->whereIn('actor_id', $actorIds)->orWhereIn('account_id', $accountIds);
    })->count();
    $remaining += DB::table('panel_grants')->where(function ($q) use ($actorIds, $accountIds): void {
        $q->whereIn('principal_id', $actorIds)->orWhereIn('account_id', $accountIds);
    })->count();
    $remaining += DB::table('login_challenges')->whereIn('principal_id', $actorIds)->count();
    $remaining += DB::table('otp_dispatches')->whereIn('actor_id', $actorIds)->count();
    $remaining += DB::table('otp_settings')->where('owner_id', $ids['actors']['admin'])->where('id', 1)->count();
    $remaining += DB::table('panel_principals')->whereIn('id', $actorIds)->count();
    $remaining += DB::table('accounts')->whereIn('id', $accountIds)->count();
    echo json_encode([
        'status' => $remaining === 0 ? 'cleaned' : 'cleanup_incomplete',
        'remaining_rows' => $remaining,
    ]), PHP_EOL;
    exit(0);
}

if ($payload['action'] !== 'seed') {
    throw new RuntimeException('Unsupported fixture action');
}

if (DB::table('otp_settings')->where('id', 1)->exists()) {
    throw new RuntimeException('An existing local OTP settings row exists; refusing to replace it.');
}

$now = now();
DB::transaction(function () use ($ids, $payload, $now): void {
    cleanupFixture($ids, []);
    foreach ($ids['accounts'] as $account) {
        DB::table('accounts')->insert([
            'id' => $account,
            'disabled_at' => $account === $ids['accounts']['disabled'] ? $now : null,
            'created_at' => $now,
            'updated_at' => $now,
        ]);
    }
    DB::table('panel_principals')->insert([
        'id' => $ids['actors']['admin'],
        'account_id' => null,
        'role' => 'admin',
        'password_hash' => Hash::make('Synthetic-Perf-'.Str::random(32)),
        'session_version' => 1,
    ]);
    $grants = [];
    foreach (['support.open', 'account.read'] as $ability) {
        $grants[] = ['principal_id' => $ids['actors']['admin'], 'account_id' => $ids['accounts']['active'], 'ability' => $ability, 'granted_at' => $now];
        $grants[] = ['principal_id' => $ids['actors']['admin'], 'account_id' => $ids['accounts']['disabled'], 'ability' => $ability, 'granted_at' => $now];
    }
    $grants[] = ['principal_id' => $ids['actors']['admin'], 'account_id' => $ids['accounts']['readonly'], 'ability' => 'account.read', 'granted_at' => $now];
    DB::table('panel_grants')->insert($grants);
    foreach ($payload['support_ids'] as $supportId) {
        DB::table('support_sessions')->insert([
            'id' => $supportId,
            'actor_id' => $ids['actors']['admin'],
            'account_id' => $ids['accounts']['active'],
            'reason' => 'synthetic performance fixture',
            'started_at' => $now,
            'expires_at' => $now->copy()->addMinutes(10),
        ]);
    }
    $configuration = [
        'token' => 'synthetic-'.Str::random(32),
        'from' => '1234',
        'pattern_id' => 12,
        'variable' => 'code',
        'format' => 'string',
    ];
    DB::table('otp_settings')->insert([
        'id' => 1,
        'owner_id' => $ids['actors']['admin'],
        'configuration' => Crypt::encryptString(json_encode($configuration, JSON_THROW_ON_ERROR)),
        'updated_at' => $now,
    ]);
});

$plain = [];
for ($i = 0; $i < (int) $payload['counts']['admin']; $i++) {
    $plain[] = perfSession([
        'actor' => $ids['actors']['admin'], 'role' => 'admin', 'scope' => null, 'version' => 1,
    ]);
}
$support = [];
foreach ($payload['support_ids'] as $supportId) {
    $session = perfSession([
        'actor' => $ids['actors']['admin'], 'role' => 'admin', 'scope' => null, 'version' => 1, 'support' => $supportId,
    ]);
    $session['support_id'] = $supportId;
    $support[] = $session;
}
$anonymous = [perfSession([])];
if (isset($payload['seed_key']) && is_string($payload['seed_key']) && $payload['seed_key'] !== '') {
    $allSids = [];
    foreach (array_merge($plain, $support, $anonymous) as $item) {
        if (is_string($item['sid'] ?? null)) {
            $allSids[] = $item['sid'];
        }
    }
    Cache::put('zn_perf_sessions:'.$payload['seed_key'], $allSids, 3600);
}

echo json_encode([
    'status' => 'seeded',
    'admin' => $plain,
    'support' => $support,
    'anonymous' => $anonymous,
    'account' => $ids['accounts']['active'],
], JSON_UNESCAPED_SLASHES), PHP_EOL;
"""


class PerfError(Exception):
    pass


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def run_cmd(cmd, input_data=None, timeout=60):
    try:
        return subprocess.run(
            cmd,
            input=input_data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise PerfError("required command not found: %s" % cmd[0]) from exc
    except subprocess.TimeoutExpired as exc:
        raise PerfError("command timed out: %s" % cmd[0]) from exc


def repo_root() -> Path:
    root = Path(__file__).resolve().parents[1]
    if not (root / "release" / "perf-budget.json").is_file():
        raise PerfError("release/perf-budget.json is missing")
    return root


def load_json(path: Path, label: str):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PerfError("%s is unreadable" % label) from exc


def load_budget(repo: Path) -> dict:
    budget = load_json(repo / "release" / "perf-budget.json", "performance budget")
    if not isinstance(budget, dict) or budget.get("schema") != BUDGET_SCHEMA:
        raise PerfError("performance budget schema is invalid")
    samples = budget.get("samples")
    if not isinstance(samples, int) or not (10 <= samples <= 200):
        raise PerfError("performance budget samples must be between 10 and 200")
    return budget


def sanitize_revision(value) -> str:
    return value if isinstance(value, str) and re.fullmatch(r"[0-9a-f]{7,64}(?:-modified)?", value) else "unknown"


def source_type(path: str) -> str:
    if re.match(r"^[A-Za-z]:[\\/]", path) or path.startswith("\\\\"):
        return "windows-host"
    if path.startswith("/"):
        return "posix-host"
    return "other-host"


def docker_json(args, timeout=60):
    proc = run_cmd(["docker"] + args, timeout=timeout)
    if proc.returncode != 0:
        raise PerfError("docker inspection failed: %s" % (args[0] if args else "inspect"))
    try:
        return json.loads(proc.stdout.decode("utf-8", "replace"))
    except json.JSONDecodeError as exc:
        raise PerfError("docker inspection returned invalid JSON") from exc


def inspect_container(container: str) -> dict:
    proc = run_cmd(["docker", "inspect", container], timeout=30)
    if proc.returncode != 0:
        raise PerfError("test app container is not available")
    data = docker_json(["inspect", container])
    if not isinstance(data, list) or not data:
        raise PerfError("test app container inspection is unavailable")
    entry = data[0]
    labels = entry.get("Config", {}).get("Labels") or {}
    if labels.get("com.docker.compose.project") != "zeenet-test":
        raise PerfError("refusing to measure a container outside the isolated zeenet-test project")
    if labels.get("com.docker.compose.service") != "app":
        raise PerfError("refusing to measure a container that is not the test app service")
    if labels.get("zeenet.panel.target") != "test":
        raise PerfError("refusing to measure a container that is not the immutable test target")
    state = entry.get("State") or {}
    health = state.get("Health") or {}
    if state.get("Status") != "running" or health.get("Status", "healthy") != "healthy":
        raise PerfError("test app container is not running and healthy")
    env = {}
    for item in entry.get("Config", {}).get("Env") or []:
        if isinstance(item, str) and "=" in item:
            key, value = item.split("=", 1)
            if key in ("SOURCE_REVISION", "APP_ENV"):
                env[key] = value
    host_config = entry.get("HostConfig") or {}
    mounts = []
    for mount in entry.get("Mounts") or []:
        kind = mount.get("Type")
        destination = mount.get("Destination")
        record = {
            "type": kind,
            "destination": destination,
            "read_only": not bool(mount.get("RW", False)),
        }
        if kind == "bind":
            record["source_type"] = source_type(str(mount.get("Source", "")))
        mounts.append(record)
    tmpfs = host_config.get("Tmpfs") or {}
    return {
        "image": entry.get("Config", {}).get("Image") if isinstance(entry.get("Config", {}).get("Image"), str) else None,
        "image_id": entry.get("Image") if isinstance(entry.get("Image"), str) else None,
        "target": labels.get("zeenet.panel.target"),
        "service": labels.get("com.docker.compose.service"),
        "project": labels.get("com.docker.compose.project"),
        "revision": sanitize_revision(env.get("SOURCE_REVISION", "unknown")),
        "env": env.get("APP_ENV") if env.get("APP_ENV") in ("local", "testing", "production") else "unknown",
        "limits": {
            "nano_cpus": int(host_config.get("NanoCpus") or 0),
            "cpus": round(int(host_config.get("NanoCpus") or 0) / 1e9, 4),
            "memory_bytes": int(host_config.get("Memory") or 0),
            "pids_limit": int(host_config.get("PidsLimit") or 0) if isinstance(host_config.get("PidsLimit"), int) else None,
        },
        "tmpfs": {
            key: str(value) for key, value in sorted(tmpfs.items())
            if isinstance(key, str) and key in ("/srv/zeenet/bootstrap/cache", "/tmp")
        },
        "mounts": mounts,
    }


def runtime_services(repo: Path) -> list[dict]:
    del repo
    proc = run_cmd(
        ["docker", "ps", "-a", "--filter", "label=com.docker.compose.project=zeenet-test", "--format", "{{.Names}}"],
        timeout=30,
    )
    if proc.returncode != 0:
        raise PerfError("could not list isolated test containers")
    names = [line.strip() for line in proc.stdout.decode("utf-8", "replace").splitlines() if line.strip()]
    runtime = []
    nginx = []
    runtime_names = {"app", "worker", "scheduler", "collector"}
    for name in sorted(names):
        proc = run_cmd(["docker", "inspect", name], timeout=30)
        if proc.returncode != 0:
            continue
        try:
            entry = json.loads(proc.stdout.decode("utf-8", "replace"))[0]
        except (json.JSONDecodeError, IndexError) as exc:
            raise PerfError("container inspection returned invalid JSON") from exc
        labels = entry.get("Config", {}).get("Labels") or {}
        service = labels.get("com.docker.compose.service")
        state = entry.get("State") or {}
        running = state.get("Status") == "running"
        mounts = entry.get("Mounts") or []
        if service in runtime_names and running:
            normalized = []
            violations = []
            for mount in mounts:
                kind = mount.get("Type")
                destination = str(mount.get("Destination", ""))
                record = {"type": kind, "destination": destination}
                if kind == "bind":
                    record["source_type"] = source_type(str(mount.get("Source", "")))
                    if not destination.startswith("/run/secrets/"):
                        violations.append("%s:%s:%s" % (service, destination, record["source_type"]))
                normalized.append(record)
            runtime.append({"service": service, "mounts": normalized, "violations": violations})
        if service == "nginx" and running:
            mounts_out = []
            violations = []
            dist_bind = False
            for mount in mounts:
                kind = mount.get("Type")
                destination = str(mount.get("Destination", ""))
                record = {"type": kind, "destination": destination}
                if kind == "bind":
                    record["source_type"] = source_type(str(mount.get("Source", "")))
                    if destination == "/srv/zeenet/dist":
                        dist_bind = True
                    elif not destination.startswith("/etc/nginx/"):
                        violations.append("nginx:%s:%s" % (destination, record["source_type"]))
                mounts_out.append(record)
            nginx.append({"service": "nginx", "mounts": mounts_out, "dist_bind": dist_bind, "violations": violations})
    return runtime, nginx


def container_exec(container: str, args, input_data=None, timeout=60):
    return run_cmd(["docker", "exec", "-i", container] + list(args), input_data=input_data, timeout=timeout)


def runtime_runtime_checks(container: str) -> dict:
    php_script = r"""<?php
$c = opcache_get_configuration();
$d = $c['directives'] ?? [];
echo json_encode([
    'php' => PHP_VERSION,
    'opcache' => [
        'enable' => (bool) ($d['opcache.enable'] ?? false),
        'validate_timestamps' => (int) ($d['opcache.validate_timestamps'] ?? -1),
        'memory_consumption' => (int) ($d['opcache.memory_consumption'] ?? 0),
        'interned_strings_buffer' => (int) ($d['opcache.interned_strings_buffer'] ?? 0),
        'max_accelerated_files' => (int) ($d['opcache.max_accelerated_files'] ?? 0),
    ],
    'autoload_classmap_classes' => count(require '/srv/zeenet/vendor/composer/autoload_classmap.php'),
], JSON_UNESCAPED_SLASHES);
"""
    proc = container_exec(container, ["php"], input_data=php_script.encode("utf-8"))
    if proc.returncode != 0:
        raise PerfError("runtime PHP inspection failed")
    try:
        info = json.loads(proc.stdout.decode("utf-8", "replace").strip().splitlines()[-1])
    except (json.JSONDecodeError, IndexError) as exc:
        raise PerfError("runtime PHP inspection returned invalid JSON") from exc

    cache_files = ["config.php", "routes-v7.php", "packages.php", "services.php"]
    cache_dir = "/srv/zeenet/bootstrap/cache"
    stat_targets = [cache_dir] + ["%s/%s" % (cache_dir, name) for name in cache_files]
    proc = container_exec(container, ["stat", "-c", "%a|%U:%G|%n"] + stat_targets)
    cache = {"present": False, "directory": None, "files": {}, "filesystem": None, "tmpfs": False, "violations": []}
    fs_proc = container_exec(container, ["stat", "-f", "-c", "%T", cache_dir])
    if fs_proc.returncode == 0:
        cache["filesystem"] = fs_proc.stdout.decode("utf-8", "replace").strip()
        cache["tmpfs"] = cache["filesystem"] == "tmpfs"
    if not cache["tmpfs"]:
        cache["violations"].append("not_tmpfs")
    if proc.returncode == 0:
        for line in proc.stdout.decode("utf-8", "replace").splitlines():
            parts = line.strip().split("|", 2)
            if len(parts) != 3:
                continue
            mode, owner, name = parts
            if name == cache_dir:
                cache["directory"] = {"mode": mode, "owner": owner}
            else:
                cache["files"][Path(name).name] = {"mode": mode, "owner": owner}
        for name in cache_files:
            item = cache["files"].get(name)
            if item is None:
                cache["violations"].append("missing:%s" % name)
                continue
            try:
                mode_int = int(item["mode"], 8)
            except ValueError:
                cache["violations"].append("bad_mode:%s" % name)
                continue
            if mode_int & 0o077:
                cache["violations"].append("broad_mode:%s" % name)
            if item["owner"] != "www-data:www-data":
                cache["violations"].append("owner:%s" % name)
        directory = cache["directory"]
        if directory is None:
            cache["violations"].append("missing:cache_dir")
        else:
            try:
                if int(directory["mode"], 8) & 0o077:
                    cache["violations"].append("broad_mode:cache_dir")
            except ValueError:
                cache["violations"].append("bad_mode:cache_dir")
            if directory["owner"] != "www-data:www-data":
                cache["violations"].append("owner:cache_dir")
        cache["present"] = all(name in cache["files"] for name in cache_files)
    else:
        cache["violations"].append("cache_stat_failed")

    opcache = info.get("opcache") or {}
    opcache_violations = []
    if not opcache.get("enable"):
        opcache_violations.append("opcache_disabled")
    if opcache.get("validate_timestamps") != 0:
        opcache_violations.append("validate_timestamps_enabled")
    if int(opcache.get("memory_consumption") or 0) < 64 * 1024 * 1024:
        opcache_violations.append("memory_consumption_below_64")
    if int(opcache.get("interned_strings_buffer") or 0) < 16:
        opcache_violations.append("interned_strings_buffer_below_16")
    if int(opcache.get("max_accelerated_files") or 0) < 10000:
        opcache_violations.append("max_accelerated_files_below_10000")
    return {
        "php_version": info.get("php") if isinstance(info.get("php"), str) else "unknown",
        "autoload_classmap_classes": int(info.get("autoload_classmap_classes") or 0),
        "opcache": opcache,
        "opcache_violations": opcache_violations,
        "runtime_cache": cache,
    }


def host_metadata() -> dict:
    docker_version = None
    compose_version = None
    proc = run_cmd(["docker", "version", "--format", "{{.Server.Version}}"], timeout=20)
    if proc.returncode == 0:
        docker_version = proc.stdout.decode("utf-8", "replace").strip() or None
    proc = run_cmd(["docker", "compose", "version", "--short"], timeout=20)
    if proc.returncode == 0:
        compose_version = proc.stdout.decode("utf-8", "replace").strip() or None
    return {
        "platform": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "logical_cpus": os.cpu_count(),
        "python": platform.python_version(),
        "docker_server": docker_version,
        "docker_compose": compose_version,
    }


def fixture_exec(container: str, payload: dict) -> dict:
    script = FIXTURE_PHP.replace("__PAYLOAD__", base64.b64encode(json.dumps(payload).encode("utf-8")).decode("ascii"))
    proc = container_exec(container, ["php"], input_data=script.encode("utf-8"), timeout=120)
    if proc.returncode != 0:
        raise PerfError("synthetic fixture command failed")
    lines = [line for line in proc.stdout.decode("utf-8", "replace").splitlines() if line.strip()]
    if not lines:
        raise PerfError("synthetic fixture returned no output")
    try:
        parsed = json.loads(lines[-1])
    except json.JSONDecodeError as exc:
        raise PerfError("synthetic fixture returned invalid JSON") from exc
    if not isinstance(parsed, dict):
        raise PerfError("synthetic fixture response is invalid")
    return parsed


def new_fixture(sessions: int) -> dict:
    return {
        "seed_key": uuid.uuid4().hex,
        "ids": {
            "actors": {"admin": str(uuid.uuid4())},
            "accounts": {
                "active": str(uuid.uuid4()),
                "disabled": str(uuid.uuid4()),
                "readonly": str(uuid.uuid4()),
            },
        },
        "support_ids": [str(uuid.uuid4()) for _ in range(sessions)],
        "admin": [],
        "support": [],
        "anonymous": None,
        "account": None,
        "sessions": [],
    }


def seed_fixture(container: str, fixture: dict, sessions: int) -> dict:
    payload = {
        "action": "seed",
        "seed_key": fixture["seed_key"],
        "ids": fixture["ids"],
        "support_ids": fixture["support_ids"],
        "counts": {"admin": sessions, "support": sessions},
    }
    seeded = fixture_exec(container, payload)
    if seeded.get("status") != "seeded":
        raise PerfError("synthetic fixture did not seed")
    admin = seeded.get("admin")
    support = seeded.get("support")
    anonymous = seeded.get("anonymous")
    account = seeded.get("account")
    valid_sessions = isinstance(admin, list) and len(admin) == sessions and isinstance(support, list) and len(support) == sessions
    valid_sessions = valid_sessions and all(
        isinstance(item, dict) and isinstance(item.get("sid"), str)
        and isinstance(item.get("cookie_name"), str) and isinstance(item.get("cookie_value"), str)
        for item in admin + support
    )
    valid_sessions = valid_sessions and isinstance(anonymous, list) and len(anonymous) == 1
    valid_sessions = valid_sessions and isinstance(anonymous[0], dict) and isinstance(anonymous[0].get("sid"), str)
    if not (valid_sessions and isinstance(account, str) and re.fullmatch(r"[0-9a-f-]{36}", account)):
        raise PerfError("synthetic fixture response is incomplete")
    sids = [item["sid"] for item in admin + support + anonymous if isinstance(item, dict) and isinstance(item.get("sid"), str)]
    fixture.update({
        "admin": admin,
        "support": support,
        "anonymous": anonymous[0],
        "account": account,
        "sessions": sids,
    })
    return fixture


def cleanup_fixture(container: str, fixture: dict) -> bool:
    if fixture is None:
        return True
    payload = {
        "action": "cleanup",
        "seed_key": fixture.get("seed_key"),
        "ids": fixture["ids"],
        "sessions": fixture.get("sessions", []),
    }
    try:
        result = fixture_exec(container, payload)
        return result.get("status") == "cleaned" and result.get("remaining_rows") == 0
    except PerfError:
        return False


def cookie_header(session: dict) -> str:
    return "%s=%s" % (session["cookie_name"], session["cookie_value"])


def request_headers(kind: str, fixture: dict) -> dict:
    headers = {"Accept": "application/json", "User-Agent": "zeenet-perf/1"}
    if kind == "anonymous":
        headers["Cookie"] = cookie_header(fixture["anonymous"])
    elif kind == "admin":
        headers["Cookie"] = cookie_header(fixture["admin"][0])
    elif kind == "support":
        headers["Cookie"] = cookie_header(fixture["support"][0])
        headers["X-Support-Id"] = fixture["support"][0]["support_id"]
    return headers


def load_headers(kind: str, fixture: dict, worker: int) -> dict:
    headers = {"Accept": "application/json", "User-Agent": "zeenet-perf/1"}
    if kind == "admin":
        headers["Cookie"] = cookie_header(fixture["admin"][worker % len(fixture["admin"])])
    return headers


def http_get(port: int, path: str, headers: dict) -> tuple[int, int, float]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=HTTP_TIMEOUT_S)
    start = time.perf_counter()
    try:
        conn.request("GET", path, headers=headers)
        response = conn.getresponse()
        body = response.read()
        elapsed = (time.perf_counter() - start) * 1000.0
        return response.status, len(body), elapsed
    finally:
        conn.close()


def percentile(values: list[float], p: float) -> float:
    vals = sorted(values)
    if not vals:
        return 0.0
    k = (len(vals) - 1) * p
    f = int(k)
    c = min(f + 1, len(vals) - 1)
    return vals[f] + (vals[c] - vals[f]) * (k - f)


def timing_stats(times: list[float]) -> dict:
    if not times:
        return {"mean_ms": 0.0, "median_ms": 0.0, "p95_ms": 0.0, "p99_ms": 0.0, "min_ms": 0.0, "max_ms": 0.0}
    return {
        "mean_ms": round(statistics.mean(times), 2),
        "median_ms": round(statistics.median(times), 2),
        "p95_ms": round(percentile(times, 0.95), 2),
        "p99_ms": round(percentile(times, 0.99), 2),
        "min_ms": round(min(times), 2),
        "max_ms": round(max(times), 2),
    }


CGROUP_SCRIPT = (
    "cat /sys/fs/cgroup/cpu.stat; echo __MARK__; "
    "cat /sys/fs/cgroup/memory.current; echo __MARK__; "
    "cat /sys/fs/cgroup/memory.peak; echo __MARK__; "
    "cat /sys/fs/cgroup/io.stat; echo __MARK__; "
    "cat /proc/net/dev"
)


def cgroup_snapshot(container: str) -> dict:
    proc = container_exec(container, ["sh", "-c", CGROUP_SCRIPT], timeout=30)
    if proc.returncode != 0:
        raise PerfError("could not read app container cgroup statistics")
    text = proc.stdout.decode("utf-8", "replace").replace("\r", "")
    parts = re.split(r"^__MARK__$", text, flags=re.M)
    if len(parts) < 5:
        raise PerfError("unexpected app container cgroup layout")
    snap = {"cpu": {}, "io": {}, "net": {}}
    for line in parts[0].splitlines():
        fields = line.split()
        if len(fields) >= 2 and fields[1].lstrip("-").isdigit():
            snap["cpu"][fields[0]] = int(fields[1])
    try:
        snap["mem_current"] = int(parts[1].strip() or 0)
        snap["mem_peak"] = int(parts[2].strip() or 0)
    except ValueError as exc:
        raise PerfError("unexpected app container memory statistics") from exc
    for line in parts[3].splitlines():
        fields = line.split()
        if not fields:
            continue
        device = fields[0]
        for field in fields[1:]:
            if "=" in field:
                key, value = field.split("=", 1)
                if value.isdigit():
                    snap["io"]["%s:%s" % (device, key)] = int(value)
    for line in parts[4].splitlines()[2:]:
        if ":" not in line:
            continue
        name, data = line.split(":", 1)
        fields = data.split()
        if len(fields) >= 10 and fields[0].isdigit() and fields[8].isdigit():
            snap["net"][name.strip() + ":rx"] = int(fields[0])
            snap["net"][name.strip() + ":tx"] = int(fields[8])
    return snap


def resource_delta(before: dict, after: dict, requests: int) -> dict:
    count = max(1, requests)
    cpu_before = before["cpu"]
    cpu_after = after["cpu"]

    def cpu_delta(key: str) -> int:
        return int(cpu_after.get(key, 0) - cpu_before.get(key, 0))

    usage_usec = max(0, cpu_delta("usage_usec"))
    user_usec = max(0, cpu_delta("user_usec"))
    system_usec = max(0, cpu_delta("system_usec"))

    def map_delta(key: str) -> dict:
        out = {}
        for device, value in before[key].items():
            delta = after[key].get(device, 0) - value
            if delta:
                out[device] = delta
        return out

    io_delta = map_delta("io")
    net_delta = map_delta("net")
    return {
        "cpu_seconds": round(usage_usec / 1e6, 4),
        "cpu_ms_per_request": round(usage_usec / 1000.0 / count, 2),
        "user_ms_per_request": round(user_usec / 1000.0 / count, 2),
        "system_ms_per_request": round(system_usec / 1000.0 / count, 2),
        "throttled_periods": max(0, cpu_delta("nr_throttled")),
        "throttled_seconds": round(max(0, cpu_delta("throttled_usec")) / 1e6, 4),
        "memory_peak_bytes": int(after.get("mem_peak", 0)),
        "memory_current_delta_bytes": int(after.get("mem_current", 0) - before.get("mem_current", 0)),
        "io_bytes": {
            "read": sum(v for k, v in io_delta.items() if k.endswith(":rbytes")),
            "write": sum(v for k, v in io_delta.items() if k.endswith(":wbytes")),
        },
        "net_bytes": {
            "rx": sum(v for k, v in net_delta.items() if k.endswith(":rx")),
            "tx": sum(v for k, v in net_delta.items() if k.endswith(":tx")),
        },
        "io": io_delta,
        "net": net_delta,
    }


def measure_endpoint(container: str, port: int, name: str, group: str, path_template: str,
                     expected: set[int], auth_kind: str, fixture: dict, samples: int, warmup: int) -> dict:
    path = path_template.replace("{account}", fixture["account"])
    headers = request_headers(auth_kind, fixture)
    for _ in range(warmup):
        status, _, _ = http_get(port, path, headers)
        if status not in expected:
            raise PerfError("warm-up for %s returned unexpected status" % name)
    before = cgroup_snapshot(container)
    times = []
    status_counts = {}
    sizes = []
    for _ in range(samples):
        status, size, elapsed = http_get(port, path, headers)
        times.append(elapsed)
        sizes.append(size)
        status_counts[str(status)] = status_counts.get(str(status), 0) + 1
    after = cgroup_snapshot(container)
    unexpected = sum(count for status, count in status_counts.items() if int(status) not in expected)
    result = {
        "name": name,
        "group": group,
        "path": path_template,
        "expected_status": sorted(expected),
        "n": samples,
        "statuses": status_counts,
        "unexpected_statuses": unexpected,
        "avg_bytes": round(statistics.mean(sizes), 1) if sizes else 0.0,
        "resources": resource_delta(before, after, samples),
    }
    result.update(timing_stats(times))
    return result


LOAD_MIX = [
    "health",
    "ready",
    "session_authenticated",
    "settings_otp",
    "admin_queue",
    "dashboard",
]
LOAD_AUTH = {
    "health": "none",
    "ready": "none",
    "session_authenticated": "admin",
    "settings_otp": "admin",
    "admin_queue": "admin",
    "dashboard": "none",
}


def run_load(container: str, port: int, fixture: dict, budget: dict) -> dict:
    load_cfg = budget.get("load") or {}
    concurrency = int(load_cfg.get("concurrency", 6))
    total = int(load_cfg.get("total_requests", 120))
    warmup_per_worker = int(load_cfg.get("warmup_per_worker", 2))
    weights = load_cfg.get("mix") or {
        "health": 25,
        "ready": 15,
        "session_authenticated": 15,
        "settings_otp": 15,
        "admin_queue": 15,
        "dashboard": 15,
    }
    if not (1 <= concurrency <= 32) or not (concurrency <= total <= 2000):
        raise PerfError("load budget bounds are invalid")
    missing_mix = [name for name in LOAD_MIX if int(weights.get(name, 0)) < 0]
    if missing_mix or sum(int(weights.get(name, 0)) for name in LOAD_MIX) <= 0:
        raise PerfError("load mix weights are invalid")
    if any(int(weights.get(name, 0)) > 0 for name in weights if name not in LOAD_MIX):
        raise PerfError("load mix contains an unknown endpoint")
    total_weight = sum(int(weights.get(name, 0)) for name in LOAD_MIX)
    schedule = []
    for index in range(total):
        target = ((index + 0.5) * total_weight / total)
        cumulative = 0
        chosen = LOAD_MIX[-1]
        for name in LOAD_MIX:
            cumulative += int(weights.get(name, 0))
            if target <= cumulative:
                chosen = name
                break
        schedule.append(chosen)
    per_worker = [schedule[index::concurrency] for index in range(concurrency)]
    paths = {name: SEQUENTIAL_BY_NAME[name][2].replace("{account}", fixture["account"]) for name in LOAD_MIX}
    report_paths = {name: SEQUENTIAL_BY_NAME[name][2] for name in LOAD_MIX}
    expected = {name: SEQUENTIAL_BY_NAME[name][3] for name in LOAD_MIX}

    barrier = threading.Barrier(concurrency + 1)
    go = threading.Event()
    worker_results: list[list[tuple[str, int, float]]] = [[] for _ in range(concurrency)]
    worker_errors: list[BaseException] = []

    def worker(worker_id: int):
        try:
            # Warm-up uses this worker's own session so every worker's measured
            # authenticated requests use a distinct session and never contend
            # on the same session lock.
            try:
                warmup_specs = per_worker[worker_id][:warmup_per_worker] or ["health"]
                for spec in warmup_specs:
                    headers = load_headers(LOAD_AUTH[spec], fixture, worker_id)
                    status, _, _ = http_get(port, paths[spec], headers)
                    if status not in expected[spec]:
                        raise PerfError("load warm-up returned unexpected status")
            except BaseException:
                barrier.abort()
                raise
            barrier.wait(timeout=30)
            go.wait(timeout=30)
            local = []
            for spec in per_worker[worker_id]:
                headers = load_headers(LOAD_AUTH[spec], fixture, worker_id)
                status, _, elapsed = http_get(port, paths[spec], headers)
                local.append((spec, status, elapsed))
            worker_results[worker_id] = local
        except BaseException as exc:  # capture for main thread sanitized reporting
            worker_errors.append(exc)

    threads = [threading.Thread(target=worker, args=(index,), daemon=True) for index in range(concurrency)]
    for thread in threads:
        thread.start()
    try:
        barrier.wait(timeout=60)
    except threading.BrokenBarrierError as exc:
        for thread in threads:
            thread.join(timeout=5)
        raise PerfError("load warm-up failed") from exc
    before = cgroup_snapshot(container)
    started = time.perf_counter()
    go.set()
    for thread in threads:
        thread.join(timeout=120)
    duration = max(0.001, time.perf_counter() - started)
    after = cgroup_snapshot(container)
    if worker_errors or any(thread.is_alive() for thread in threads):
        raise PerfError("load worker failed or timed out")

    by_endpoint: dict[str, dict] = {}
    all_times = []
    statuses = {}
    errors = 0
    for results in worker_results:
        for spec, status, elapsed in results:
            all_times.append(elapsed)
            statuses[str(status)] = statuses.get(str(status), 0) + 1
            if status not in expected[spec]:
                errors += 1
            bucket = by_endpoint.setdefault(spec, {"path": report_paths[spec], "expected_status": sorted(expected[spec]),
                                                   "times": [], "statuses": {}})
            bucket["times"].append(elapsed)
            bucket["statuses"][str(status)] = bucket["statuses"].get(str(status), 0) + 1
    endpoint_out = {}
    for name, bucket in by_endpoint.items():
        item = {
            "path": bucket["path"],
            "expected_status": bucket["expected_status"],
            "n": len(bucket["times"]),
            "statuses": bucket["statuses"],
        }
        item.update(timing_stats(bucket["times"]))
        endpoint_out[name] = item
    completed = len(all_times)
    result = {
        "concurrency": concurrency,
        "total_requests": completed,
        "duration_s": round(duration, 3),
        "rps": round(completed / duration, 1) if completed else 0.0,
        "error_rate": round(errors / completed, 4) if completed else 1.0,
        "statuses": statuses,
        "errors": errors,
        "distinct_authenticated_sessions": concurrency,
        "mix": {name: sum(1 for spec in schedule if spec == name) for name in LOAD_MIX},
        "write_endpoints_used": [],
        "by_endpoint": endpoint_out,
        "resources": resource_delta(before, after, completed),
    }
    result.update(timing_stats(all_times))
    return result


def check_latency_checks(checks: list[dict], subject: str, stats: dict, budget_entry: dict, violations: list[str]):
    if not isinstance(budget_entry, dict) or not budget_entry:
        violations.append("budget_missing:%s" % subject)
        return
    for key in ("max_median_ms", "max_p95_ms"):
        if not isinstance(budget_entry.get(key), (int, float)):
            violations.append("budget_incomplete:%s:%s" % (subject, key))
    for field, key in (("median_ms", "max_median_ms"), ("p95_ms", "max_p95_ms"), ("p99_ms", "max_p99_ms")):
        if key not in budget_entry:
            if key == "max_p99_ms":
                continue
            continue
        limit = budget_entry[key]
        if not isinstance(limit, (int, float)):
            violations.append("budget_invalid:%s:%s" % (subject, key))
            continue
        actual = stats.get(field)
        status = "PASS" if isinstance(actual, (int, float)) and actual <= limit else "FAIL"
        checks.append({"check": "%s.%s" % (subject, key), "actual": actual, "limit": limit, "status": status})
        if status == "FAIL":
            violations.append("%s.%s=%s>%s" % (subject, field, actual, limit))


def evaluate(report: dict, budget: dict) -> dict:
    violations: list[str] = []
    checks: list[dict] = []
    absolute = budget.get("absolute") or {}
    endpoint_budgets = absolute.get("endpoints") or {}
    reported_names = {endpoint["name"] for endpoint in report["endpoints"]}
    for name in endpoint_budgets:
        if name not in reported_names:
            violations.append("budget_endpoint_unreported:%s" % name)
    for endpoint in report["endpoints"]:
        name = endpoint["name"]
        if endpoint["unexpected_statuses"]:
            violations.append("unexpected_status:%s" % name)
        check_latency_checks(checks, "endpoint.%s" % name, endpoint, endpoint_budgets.get(name, {}), violations)
        cpu_budget = (endpoint_budgets.get(name) or {}).get("max_cpu_ms_per_request")
        if isinstance(cpu_budget, (int, float)):
            actual = endpoint["resources"]["cpu_ms_per_request"]
            status = "PASS" if actual <= cpu_budget else "FAIL"
            checks.append({"check": "endpoint.%s.max_cpu_ms_per_request" % name, "actual": actual,
                           "limit": cpu_budget, "status": status})
            if status == "FAIL":
                violations.append("endpoint.%s.cpu_ms_per_request=%s>%s" % (name, actual, cpu_budget))
    load_budget = absolute.get("load") or {}
    load = report.get("load") or {}
    for key, field in (("max_p95_ms", "p95_ms"), ("max_p99_ms", "p99_ms"), ("max_error_rate", "error_rate")):
        if not isinstance(load_budget.get(key), (int, float)):
            violations.append("budget_incomplete:load:%s" % key)
            continue
        limit = load_budget[key]
        actual = load.get(field)
        status = "PASS" if isinstance(actual, (int, float)) and actual <= limit else "FAIL"
        checks.append({"check": "load.%s" % key, "actual": actual, "limit": limit, "status": status})
        if status == "FAIL":
            violations.append("load.%s=%s>%s" % (field, actual, limit))

    invariants = budget.get("invariants")
    if not isinstance(invariants, dict):
        violations.append("budget_incomplete:invariants")
        return {"absolute_checks": checks, "absolute_violations": violations}
    for flag in ("require_no_runtime_bind_mounts", "require_runtime_cache", "require_opcache"):
        if invariants.get(flag) is not True:
            violations.append("budget_incomplete:invariants:%s" % flag)
    runtime_items = (report.get("stack", {}).get("mounts", {}) or {}).get("runtime_services")
    nginx_items = (report.get("stack", {}).get("mounts", {}) or {}).get("nginx")
    if not isinstance(runtime_items, list) or not any(item.get("service") == "app" for item in runtime_items):
        violations.append("runtime_mounts:missing_app")
    if not isinstance(nginx_items, list) or not any(item.get("service") == "nginx" for item in nginx_items):
        violations.append("nginx_mounts:missing_nginx")
    for item in runtime_items if isinstance(runtime_items, list) else []:
        for violation in item.get("violations", []):
            violations.append("runtime_bind_mount:%s" % violation)
    for item in nginx_items if isinstance(nginx_items, list) else []:
        for violation in item.get("violations", []):
            violations.append("nginx_unexpected_bind_mount:%s" % violation)
    cache = (report.get("stack", {}).get("runtime_cache") or {})
    for violation in cache.get("violations", []):
        violations.append("runtime_cache:%s" % violation)
    if not cache.get("present") or cache.get("tmpfs") is not True:
        violations.append("runtime_cache:incomplete")
    for violation in report.get("stack", {}).get("opcache_violations", []):
        violations.append("opcache:%s" % violation)
    min_classes = invariants.get("min_autoload_classmap_classes")
    if not isinstance(min_classes, int) or min_classes < 3000:
        violations.append("budget_incomplete:invariants:min_autoload_classmap_classes")
    else:
        actual = report["stack"]["autoload_classmap_classes"]
        status = "PASS" if isinstance(actual, int) and actual >= min_classes else "FAIL"
        checks.append({"check": "invariant.autoload_classmap_classes", "actual": actual,
                       "limit": min_classes, "status": status})
        if status == "FAIL":
            violations.append("autoload_classmap_classes=%s<%s" % (actual, min_classes))
    minimum = absolute.get("min_checks")
    if not isinstance(minimum, int) or minimum < 28 or len(checks) < minimum:
        violations.append("absolute_checks_incomplete:%s<%s" % (len(checks), minimum))
    return {"absolute_checks": checks, "absolute_violations": violations}


def evaluate_relative(report: dict, baseline: dict, budget: dict) -> tuple[list[dict], list[str]]:
    relative = budget.get("relative") or {}
    ratio = float(relative.get("max_latency_ratio", 1.75))
    delta_ms = float(relative.get("min_delta_ms", 10.0))
    cpu_ratio = float(relative.get("max_cpu_ratio", 2.0))
    cpu_delta = float(relative.get("min_cpu_delta_ms", 5.0))
    checks: list[dict] = []
    violations: list[str] = []
    if not isinstance(baseline, dict) or baseline.get("schema") != REPORT_SCHEMA:
        return checks, ["baseline_schema_invalid"]
    base_endpoints = {e["name"]: e for e in baseline.get("endpoints", []) if isinstance(e, dict) and e.get("name")}
    for endpoint in report["endpoints"]:
        base = base_endpoints.get(endpoint["name"])
        if base is None:
            violations.append("relative_baseline_missing:%s" % endpoint["name"])
            continue
        for field in ("median_ms", "p95_ms"):
            base_value = base.get(field)
            current = endpoint.get(field)
            if not isinstance(base_value, (int, float)) or not isinstance(current, (int, float)):
                violations.append("relative_baseline_incomplete:%s:%s" % (endpoint["name"], field))
                continue
            allowed = round(base_value * ratio + delta_ms, 2)
            status = "PASS" if current <= allowed else "FAIL"
            checks.append({"check": "relative.endpoint.%s.%s" % (endpoint["name"], field),
                           "baseline": base_value, "actual": current, "allowed": allowed, "status": status})
            if status == "FAIL":
                violations.append("relative.%s.%s=%s>%s" % (endpoint["name"], field, current, allowed))
        base_cpu = (base.get("resources") or {}).get("cpu_ms_per_request")
        current_cpu = (endpoint.get("resources") or {}).get("cpu_ms_per_request")
        if not isinstance(base_cpu, (int, float)) or not isinstance(current_cpu, (int, float)):
            violations.append("relative_baseline_incomplete:%s:cpu" % endpoint["name"])
            continue
        allowed = round(base_cpu * cpu_ratio + cpu_delta, 2)
        status = "PASS" if current_cpu <= allowed else "FAIL"
        checks.append({"check": "relative.endpoint.%s.cpu_ms_per_request" % endpoint["name"],
                       "baseline": base_cpu, "actual": current_cpu, "allowed": allowed, "status": status})
        if status == "FAIL":
            violations.append("relative.%s.cpu=%s>%s" % (endpoint["name"], current_cpu, allowed))
    base_load = baseline.get("load") or {}
    current_load = report.get("load") or {}
    for field in ("median_ms", "p95_ms", "p99_ms"):
        base_value = base_load.get(field)
        current = current_load.get(field)
        if not isinstance(base_value, (int, float)) or not isinstance(current, (int, float)):
            violations.append("relative_baseline_incomplete:load:%s" % field)
            continue
        allowed = round(base_value * ratio + delta_ms, 2)
        status = "PASS" if current <= allowed else "FAIL"
        checks.append({"check": "relative.load.%s" % field, "baseline": base_value, "actual": current,
                       "allowed": allowed, "status": status})
        if status == "FAIL":
            violations.append("relative.load.%s=%s>%s" % (field, current, allowed))
    base_cpu = (base_load.get("resources") or {}).get("cpu_ms_per_request")
    current_cpu = (current_load.get("resources") or {}).get("cpu_ms_per_request")
    if not isinstance(base_cpu, (int, float)) or not isinstance(current_cpu, (int, float)):
        violations.append("relative_baseline_incomplete:load:cpu")
    else:
        allowed = round(base_cpu * cpu_ratio + cpu_delta, 2)
        status = "PASS" if current_cpu <= allowed else "FAIL"
        checks.append({"check": "relative.load.cpu_ms_per_request", "baseline": base_cpu, "actual": current_cpu,
                       "allowed": allowed, "status": status})
        if status == "FAIL":
            violations.append("relative.load.cpu=%s>%s" % (current_cpu, allowed))
    minimum = relative.get("min_relative_checks")
    if not isinstance(minimum, int) or minimum < 1 or len(checks) < minimum:
        violations.append("relative_checks_incomplete:%s<%s" % (len(checks), minimum))
    return checks, violations


def ensure_output_path(repo: Path, outdir: str, label: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,80}", label):
        raise PerfError("report label is invalid")
    directory = Path(outdir)
    if not directory.is_absolute():
        directory = (repo / directory).resolve()
    else:
        directory = directory.resolve()
    try:
        directory.relative_to(repo)
        inside_repo = True
    except ValueError:
        inside_repo = False
    if inside_repo:
        proc = run_cmd(["git", "-C", str(repo), "check-ignore", "-q", "--", directory.relative_to(repo).as_posix()], timeout=15)
        if proc.returncode != 0:
            raise PerfError("refusing to write performance reports outside an ignored local directory")
    else:
        raise PerfError("performance reports must stay under ignored repository-local output")
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (label + ".json")
    if path.exists():
        raise PerfError("report already exists; choose a new label")
    return path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Bounded sanitized ZeeNet test-stack performance check")
    parser.add_argument("command", nargs="?", choices=["run", "check"], default="run")
    parser.add_argument("--label", default=None)
    parser.add_argument("--samples", type=int, default=None)
    parser.add_argument("--warmup", type=int, default=None)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--container", default=DEFAULT_CONTAINER)
    parser.add_argument("--baseline", default=None, help="previous sanitized report JSON for relative budget checks")
    parser.add_argument("--outdir", default=DEFAULT_OUTDIR)
    args = parser.parse_args(argv)

    fixture = None
    cleaned = False
    try:
        repo = repo_root()
        if args.port == 8282 or args.port != 18080:
            raise PerfError("refusing any port other than the isolated test port 18080")
        if args.container != DEFAULT_CONTAINER:
            raise PerfError("refusing any container other than zeenet-test-app-1")
        budget = load_budget(repo)
        samples = args.samples if args.samples is not None else int(budget["samples"])
        warmup = args.warmup if args.warmup is not None else int(budget.get("warmup", 3))
        if not (5 <= samples <= 200) or not (0 <= warmup <= 20):
            raise PerfError("sample or warmup count is out of bounds")
        label = args.label or ("run-" + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
        output_path = ensure_output_path(repo, args.outdir, label)
        baseline = None
        baseline_label = None
        if args.baseline:
            baseline_path = Path(args.baseline)
            if not baseline_path.is_absolute():
                baseline_path = (repo / baseline_path).resolve()
            baseline = load_json(baseline_path, "baseline report")
            baseline_label = baseline.get("label") if isinstance(baseline.get("label"), str) else "baseline"

        app = inspect_container(args.container)
        runtime_mounts, nginx_mounts = runtime_services(repo)
        runtime_info = runtime_runtime_checks(args.container)
        host = host_metadata()

        # Confirm the test endpoint is live before seeding synthetic fixtures.
        try:
            probe = http_get(args.port, "/api/v1/ready", {"Accept": "application/json"})
        except (OSError, http.client.HTTPException) as exc:
            raise PerfError("isolated test HTTP endpoint is unreachable") from exc
        if probe[0] != 200:
            raise PerfError("isolated test readiness probe did not return 200")

        load_concurrency = int((budget.get("load") or {}).get("concurrency", 6))
        fixture = new_fixture(sessions=max(8, load_concurrency))
        seed_fixture(args.container, fixture, sessions=len(fixture["support_ids"]))
        endpoints = []
        for group, name, path, expected, auth_kind in SEQUENTIAL_ENDPOINTS:
            endpoints.append(measure_endpoint(
                args.container, args.port, name, group, path, expected, auth_kind, fixture, samples, warmup,
            ))
        load = run_load(args.container, args.port, fixture, budget)

        report = {
            "schema": REPORT_SCHEMA,
            "label": label,
            "generated_at": utc_now(),
            "verdict": "PENDING",
            "host": host,
            "stack": {
                "project": app["project"],
                "service": app["service"],
                "container": args.container,
                "image": app["image"],
                "image_id": app["image_id"],
                "target": app["target"],
                "app_env": app["env"],
                "revision": app["revision"],
                "php_version": runtime_info["php_version"],
                "limits": app["limits"],
                "tmpfs": app["tmpfs"],
                "mounts": {
                    "runtime_services": runtime_mounts,
                    "nginx": nginx_mounts,
                },
                "runtime_cache": runtime_info["runtime_cache"],
                "opcache": runtime_info["opcache"],
                "opcache_violations": runtime_info["opcache_violations"],
                "autoload_classmap_classes": runtime_info["autoload_classmap_classes"],
            },
            "fixture": {
                "synthetic": True,
                "seeded": True,
                "cleaned": False,
                "sessions": len(fixture.get("sessions", [])),
            },
            "endpoints": endpoints,
            "load": load,
        }
        absolute = evaluate(report, budget)
        relative_checks = []
        relative_violations = []
        if baseline is not None:
            relative_checks, relative_violations = evaluate_relative(report, baseline, budget)
        violations = absolute["absolute_violations"] + relative_violations
        budget_result = {
            "budget_file": "release/perf-budget.json",
            "absolute_checks": absolute["absolute_checks"],
            "absolute_violations": absolute["absolute_violations"],
            "relative_baseline": baseline_label,
            "relative_checks": relative_checks,
            "relative_violations": relative_violations,
            "violations": violations,
            "verdict": "PASS" if not violations else "FAIL",
        }
        report["budget"] = budget_result
    finally:
        if fixture is not None:
            cleaned = cleanup_fixture(args.container, fixture)
        elif args.container == DEFAULT_CONTAINER:
            cleaned = True

    if not cleaned:
        report["fixture"]["cleaned"] = False
        report["budget"]["violations"].append("fixture_cleanup_failed")
        report["budget"]["verdict"] = "FAIL"
    else:
        report["fixture"]["cleaned"] = True
    report["verdict"] = report["budget"]["verdict"]
    output_path.write_text(json.dumps(report, ensure_ascii=True, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    violations = report["budget"]["violations"]
    print("perf_preflight=%s target=%s image=%s revision=%s cache=%s mounts=%s opcache=%s classes=%s" % (
        "PASS" if not violations else "FAIL",
        report["stack"]["target"],
        report["stack"]["image"],
        report["stack"]["revision"],
        "PASS" if not report["stack"]["runtime_cache"]["violations"] else "FAIL",
        "PASS" if not any(v.get("violations") for v in report["stack"]["mounts"]["runtime_services"]) else "FAIL",
        "PASS" if not report["stack"]["opcache_violations"] else "FAIL",
        report["stack"]["autoload_classmap_classes"],
    ))
    for endpoint in report["endpoints"]:
        print("endpoint name=%s group=%s n=%s statuses=%s median_ms=%s p95_ms=%s p99_ms=%s cpu_ms_per_request=%s" % (
            endpoint["name"], endpoint["group"], endpoint["n"],
            ",".join("%s:%s" % (k, v) for k, v in sorted(endpoint["statuses"].items())),
            endpoint["median_ms"], endpoint["p95_ms"], endpoint["p99_ms"],
            endpoint["resources"]["cpu_ms_per_request"],
        ))
    print("load concurrency=%s requests=%s rps=%s error_rate=%s median_ms=%s p95_ms=%s p99_ms=%s cpu_ms_per_request=%s sessions=%s" % (
        report["load"]["concurrency"], report["load"]["total_requests"], report["load"]["rps"],
        report["load"]["error_rate"], report["load"]["median_ms"], report["load"]["p95_ms"],
        report["load"]["p99_ms"], report["load"]["resources"]["cpu_ms_per_request"],
        report["load"]["distinct_authenticated_sessions"],
    ))
    print("budget=%s violations=%s fixture_cleaned=%s report=%s" % (
        report["verdict"], len(violations), report["fixture"]["cleaned"], output_path.as_posix(),
    ))
    if violations:
        for violation in violations[:20]:
            print("violation=%s" % violation)
    return EXIT_OK if report["verdict"] == "PASS" else EXIT_FAILED


if __name__ == "__main__":
    try:
        sys.exit(main())
    except PerfError as exc:
        print("perf_error=%s" % exc, file=sys.stderr)
        sys.exit(EXIT_ERROR)
    except Exception as exc:  # never leak raw payloads or container output
        print("perf_error=unexpected_%s" % type(exc).__name__, file=sys.stderr)
        sys.exit(EXIT_ERROR)
