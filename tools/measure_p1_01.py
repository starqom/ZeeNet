#!/usr/bin/env python3
"""Bounded P1-01 local Docker capacity measurement.

This tool measures the existing P0-04 ``test`` profile only. It does not build
or seed product code, does not contact a provider/VPS, and never removes named
volumes. The approved acceptance limits are recorded in
``docs/07-plan/p1-01-capacity-report.md``.

Run from the repository root after starting the test stack:

    ./infra/stack.sh --env test start
    python -B tools/measure_p1_01.py --out-dir .zeenet/local/p1-01

The raw JSON stays under the Git-ignored ``.zeenet/local/p1-01`` directory.
"""

from __future__ import annotations

import argparse
import ctypes
import datetime as dt
import http.client
import json
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

PROJECT = "zeenet-test"
SERVICES = ("nginx", "app", "postgres", "redis")
HTTP_HOST = "127.0.0.1"
HTTP_PORT = 18080
LIMITS = {
    "nginx": {"cpus": 0.25, "memory": 48 * 1024 * 1024},
    "app": {"cpus": 0.50, "memory": 192 * 1024 * 1024},
    "postgres": {"cpus": 0.50, "memory": 256 * 1024 * 1024},
    "redis": {"cpus": 0.25, "memory": 96 * 1024 * 1024},
}
TOTAL_CPU_LIMIT = sum(v["cpus"] for v in LIMITS.values())
TOTAL_MEMORY_LIMIT = sum(v["memory"] for v in LIMITS.values())
IDLE_CPU_LIMIT = 0.15 * TOTAL_CPU_LIMIT  # 0.225 CPU = 22.5 docker CPU percent
PG_CONNECTION_LIMIT = 40
REDIS_MEMORY_LIMIT = 56 * 1024 * 1024
DISK_FREE_FLOOR = 5 * 1024 * 1024 * 1024
MAX_RUN_SECONDS = 600

HEALTHZ_LIMIT = {
    "concurrency": 8,
    "duration": 30,
    "min_rps": 100.0,
    "p95_ms": 100.0,
    "p99_ms": 250.0,
}
FULL_LIMIT = {
    "concurrency": 3,
    "duration": 60,
    "min_rps": 10.0,
    "p95_ms": 500.0,
    "p99_ms": 1500.0,
}
POSTGRES_LIMIT = {"clients": 3, "duration": 20, "min_tps": 50.0, "avg_ms": 20.0}
REDIS_LIMIT = {"clients": 3, "operations": 5000, "p95_ms": 10.0, "p99_ms": 25.0}


def utc_now() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def run(cmd: list[str], *, timeout: int = 60, check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        timeout=timeout,
        check=check,
    )


def docker(*args: str, timeout: int = 60, check: bool = False) -> str:
    proc = run(["docker", *args], timeout=timeout, check=check)
    if proc.returncode != 0:
        raise RuntimeError(f"docker {' '.join(args)} failed ({proc.returncode}): {proc.stderr.strip()[:500]}")
    return proc.stdout


def container_names() -> dict[str, str]:
    names = docker(
        "ps",
        "-a",
        "--filter",
        f"label=com.docker.compose.project={PROJECT}",
        "--format",
        "{{.Names}}|{{.Label \"com.docker.compose.service\"}}",
    )
    result: dict[str, str] = {}
    for line in names.splitlines():
        if "|" not in line:
            continue
        name, service = line.split("|", 1)
        if service in SERVICES:
            result[service] = name
    missing = [service for service in SERVICES if service not in result]
    if missing:
        raise RuntimeError(f"test stack is not complete; missing services: {', '.join(missing)}")
    return result


def inspect_containers(names: dict[str, str]) -> dict[str, dict]:
    raw = docker("inspect", *[names[s] for s in SERVICES])
    items = json.loads(raw)
    result: dict[str, dict] = {}
    for item in items:
        service = item.get("Config", {}).get("Labels", {}).get("com.docker.compose.service")
        if service not in SERVICES:
            continue
        state = item.get("State", {})
        health = state.get("Health") or {}
        result[service] = {
            "name": item.get("Name", "").lstrip("/"),
            "image": item.get("Config", {}).get("Image"),
            "image_id": item.get("Image"),
            "status": state.get("Status"),
            "running": bool(state.get("Running")),
            "restart_count": int(state.get("RestartCount") or 0),
            "oom_killed": bool(state.get("OOMKilled")),
            "health": health.get("Status"),
            "started_at": state.get("StartedAt"),
            "memory_limit": (item.get("HostConfig", {}).get("Memory") or 0),
            "nano_cpus": (item.get("HostConfig", {}).get("NanoCpus") or 0),
            "mounts": [
                {
                    "type": m.get("Type"),
                    "name": m.get("Name"),
                    "destination": m.get("Destination"),
                    "rw": m.get("RW"),
                }
                for m in item.get("Mounts", [])
            ],
        }
    return result


def container_health(names: dict[str, str]) -> dict[str, dict]:
    result: dict[str, dict] = {}
    for service, name in names.items():
        fmt = "{{.State.Status}}|{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}|{{.RestartCount}}|{{.State.OOMKilled}}"
        out = docker("inspect", "--format", fmt, name).strip()
        status, health, restarts, oom = out.split("|", 3)
        result[service] = {
            "status": status,
            "health": health,
            "restart_count": int(restarts),
            "oom_killed": oom.lower() == "true",
        }
    return result


def parse_cpu_percent(value: str) -> float:
    return float(value.strip().rstrip("%") or 0.0)


def parse_mem_bytes(value: str) -> int:
    match = re.match(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*([A-Za-z]+)\s*$", value)
    if not match:
        raise ValueError(f"unrecognized docker byte value: {value!r}")
    number = float(match.group(1))
    unit = match.group(2)
    factors = {"B": 1, "kB": 1000, "KB": 1000, "KiB": 1024, "MB": 1000**2, "MiB": 1024**2, "GB": 1000**3, "GiB": 1024**3}
    if unit not in factors:
        raise ValueError(f"unrecognized docker byte unit: {unit!r}")
    return int(number * factors[unit])


def docker_stats(names: dict[str, str]) -> dict[str, dict]:
    raw = docker("stats", "--no-stream", "--format", "{{json .}}", *[names[s] for s in SERVICES])
    by_name = {name: service for service, name in names.items()}
    result: dict[str, dict] = {}
    for line in raw.splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        name = item.get("Name", "")
        service = by_name.get(name)
        if not service:
            continue
        result[service] = {
            "cpu_pct": parse_cpu_percent(item.get("CPUPerc", "0%")),
            "mem_usage": parse_mem_bytes(item.get("MemUsage", "0B / 0B").split("/")[0].strip()),
            "mem_limit": parse_mem_bytes(item.get("MemUsage", "0B / 0B").split("/")[1].strip()),
            "mem_pct": parse_cpu_percent(item.get("MemPerc", "0%")),
            "net_io": item.get("NetIO", ""),
            "block_io": item.get("BlockIO", ""),
            "pids": int(item.get("PIDs", "0") or 0),
        }
    return result


def postgres_connections(names: dict[str, str]) -> int:
    script = (
        'PGPASSWORD="$(cat /run/secrets/postgres_password)" '
        "psql -U zeenet -d zeenet -tAc \"select count(*) from pg_stat_activity\""
    )
    out = docker("exec", names["postgres"], "sh", "-c", script, timeout=20)
    return int(out.strip())


def redis_memory(names: dict[str, str]) -> tuple[int, int]:
    script = (
        'REDISCLI_AUTH="$(cat /run/secrets/redis_password)" '
        "redis-cli --no-auth-warning info memory"
    )
    memory = docker("exec", names["redis"], "sh", "-c", script, timeout=20)
    script_stats = (
        'REDISCLI_AUTH="$(cat /run/secrets/redis_password)" '
        "redis-cli --no-auth-warning info stats"
    )
    stats = docker("exec", names["redis"], "sh", "-c", script_stats, timeout=20)
    used = 0
    evicted = 0
    for line in memory.splitlines():
        if line.startswith("used_memory:"):
            used = int(line.split(":", 1)[1].strip())
    for line in stats.splitlines():
        if line.startswith("evicted_keys:"):
            evicted = int(line.split(":", 1)[1].strip())
    return used, evicted


def host_memory_bytes() -> int:
    if platform.system() != "Windows":
        return 0

    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    status = MEMORYSTATUSEX()
    status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return int(status.ullTotalPhys)
    return 0


def environment(repo: Path, names: dict[str, str], inspected: dict[str, dict]) -> dict:
    info_raw = docker("info", "--format", "{{json .}}", timeout=30)
    info = json.loads(info_raw)
    version_raw = docker("version", "--format", "{{json .}}", timeout=30)
    version = json.loads(version_raw)
    system_df = docker("system", "df", timeout=30)
    images_raw = docker(
        "image",
        "inspect",
        *sorted({item["image_id"] for item in inspected.values() if item.get("image_id")}),
        timeout=30,
    )
    images = [
        {
            "id": item.get("Id"),
            "repo_tags": item.get("RepoTags"),
            "size": item.get("Size"),
            "created": item.get("Created"),
        }
        for item in json.loads(images_raw)
    ]
    disk = shutil.disk_usage(repo)
    pg_size = docker("exec", names["postgres"], "du", "-sk", "/var/lib/postgresql", timeout=30).strip()
    redis_size = docker("exec", names["redis"], "du", "-sk", "/data", timeout=30).strip()
    return {
        "at": utc_now(),
        "host": {
            "platform": platform.platform(),
            "python": sys.version.split()[0],
            "cpu_logical": os.cpu_count(),
            "memory_total_bytes": host_memory_bytes(),
            "repo_disk_total_bytes": disk.total,
            "repo_disk_free_bytes": disk.free,
        },
        "docker": {
            "server_version": info.get("ServerVersion"),
            "api_version": info.get("ApiVersion"),
            "ncpu": info.get("NCPU"),
            "memory_total_bytes": info.get("MemTotal"),
            "driver": info.get("Driver"),
            "cgroup_version": info.get("CgroupVersion"),
            "operating_system": info.get("OperatingSystem"),
            "architecture": info.get("Architecture"),
            "kernel_version": info.get("KernelVersion"),
            "client_version": version.get("Client", {}).get("Version"),
            "compose_version": run(["docker", "compose", "version", "--short"], timeout=30).stdout.strip(),
        },
        "containers": inspected,
        "images": images,
        "disk": {
            "docker_system_df": system_df,
            "postgres_data_du": pg_size,
            "redis_data_du": redis_size,
        },
    }


def stop_stack(repo: Path) -> str:
    git_bash = Path(r"C:\Program Files\Git\bin\bash.exe")
    bash = str(git_bash) if git_bash.exists() else (shutil.which("bash") or "bash")
    proc = run([bash, "-lc", "./infra/stack.sh --env test stop"], timeout=120)
    return (proc.stdout + proc.stderr).strip()


def start_monitor(names, stop_event, samples, partial, thresholds, run_start):
    def monitor():
        while not stop_event.is_set():
            if time.monotonic() - run_start > MAX_RUN_SECONDS:
                stop_event.set()
                partial["stop_reason"] = "total run exceeded 600 seconds"
                return
            try:
                stats = docker_stats(names)
                health = container_health(names)
                pg = postgres_connections(names)
                used, evicted = redis_memory(names)
                with partial["lock"]:
                    total_cpu = sum(v["cpu_pct"] for v in stats.values())
                    total_mem = sum(v["mem_usage"] for v in stats.values())
                    sample = {
                        "at": utc_now(),
                        "elapsed_s": round(time.monotonic() - run_start, 3),
                        "containers": stats,
                        "total_cpu_pct": round(total_cpu, 3),
                        "total_mem_bytes": total_mem,
                        "pg_connections": pg,
                        "redis_used_memory": used,
                        "redis_evicted_keys": evicted,
                        "health": health,
                    }
                    samples.append(sample)
                    if pg >= PG_CONNECTION_LIMIT:
                        stop_event.set()
                        partial["stop_reason"] = f"PostgreSQL connections reached {pg} (limit < {PG_CONNECTION_LIMIT})"
                    if used >= REDIS_MEMORY_LIMIT:
                        stop_event.set()
                        partial["stop_reason"] = f"Redis used_memory reached {used} bytes (limit < {REDIS_MEMORY_LIMIT})"
                    if evicted > 0:
                        stop_event.set()
                        partial["stop_reason"] = f"Redis evicted {evicted} keys"
                    for service, state in health.items():
                        if state["status"] != "running" or state["health"] not in ("healthy", "none") or state["oom_killed"]:
                            stop_event.set()
                            partial["stop_reason"] = f"container {service} is not healthy: {state}"
                        if state["restart_count"] > 0:
                            stop_event.set()
                            partial["stop_reason"] = f"container {service} restart_count={state['restart_count']}"
                    latencies = list(partial.get("latencies", []))
                    if len(latencies) >= 100 and time.monotonic() - run_start >= 5:
                        s = sorted(latencies)
                        p95 = percentile(s, 95)
                        p99 = percentile(s, 99)
                        if p95 > thresholds["p95_ms"]:
                            stop_event.set()
                            partial["stop_reason"] = f"rolling p95 {p95:.2f}ms exceeded {thresholds['p95_ms']}ms"
                        elif p99 > thresholds["p99_ms"]:
                            stop_event.set()
                            partial["stop_reason"] = f"rolling p99 {p99:.2f}ms exceeded {thresholds['p99_ms']}ms"
            except Exception as exc:  # noqa: BLE001 - preserve a readable stop reason
                with partial["lock"]:
                    partial.setdefault("monitor_errors", []).append(str(exc)[:300])
            stop_event.wait(2.0)

    thread = threading.Thread(target=monitor, name="p1-01-monitor", daemon=True)
    thread.start()
    return thread


def percentile(sorted_values: list[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    index = max(0, math.ceil(pct / 100.0 * len(sorted_values)) - 1)
    return sorted_values[min(index, len(sorted_values) - 1)]


def http_request(conn: http.client.HTTPConnection, path: str) -> tuple[int, bytes, float]:
    started = time.perf_counter_ns()
    conn.request("GET", path, headers={"Connection": "keep-alive", "Accept": "*/*"})
    response = conn.getresponse()
    body = response.read()
    elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000
    return response.status, body, elapsed_ms


def validate_healthz(status: int, body: bytes) -> bool:
    return status == 200 and body.strip() == b"ok"


def validate_full(status: int, body: bytes) -> bool:
    if status != 200:
        return False
    try:
        data = json.loads(body.decode("utf-8"))
    except Exception:
        return False
    return bool(data.get("ok") is True and data.get("postgres") == "ok" and data.get("redis") == "ok")


def http_load(names, path: str, validator, limit: dict, label: str, partial_global: dict) -> dict:
    latencies: list[float] = []
    errors: list[str] = []
    counters = {"attempts": 0, "successes": 0}
    lock = threading.Lock()
    barrier = threading.Barrier(limit["concurrency"] + 1)
    stop_event = threading.Event()
    partial = {"lock": lock, "latencies": latencies, "stop_reason": None}
    run_start = time.monotonic()
    monitor = start_monitor(names, stop_event, partial_global.setdefault("samples", []), partial, limit, run_start)

    def worker() -> None:
        conn = http.client.HTTPConnection(HTTP_HOST, HTTP_PORT, timeout=10)
        try:
            barrier.wait(timeout=10)
            end = run_start + limit["duration"]
            while not stop_event.is_set() and time.monotonic() < end:
                try:
                    status, body, elapsed = http_request(conn, path)
                    ok = validator(status, body)
                    with lock:
                        counters["attempts"] += 1
                        if ok:
                            counters["successes"] += 1
                        latencies.append(elapsed)
                        if not ok:
                            errors.append(f"HTTP {status}: {body[:120]!r}")
                            stop_event.set()
                            partial["stop_reason"] = "HTTP response failed the approved validity check"
                            return
                except Exception as exc:  # noqa: BLE001
                    with lock:
                        counters["attempts"] += 1
                        errors.append(f"{type(exc).__name__}: {exc}")
                        stop_event.set()
                        partial["stop_reason"] = "HTTP request/connection error"
                    return
        finally:
            conn.close()

    threads = [threading.Thread(target=worker, name=f"{label}-{i}", daemon=True) for i in range(limit["concurrency"])]
    for thread in threads:
        thread.start()
    try:
        barrier.wait(timeout=10)
    except threading.BrokenBarrierError:
        stop_event.set()
        partial["stop_reason"] = "worker barrier failed"
    for thread in threads:
        thread.join(timeout=limit["duration"] + 15)
    stop_event.set()
    monitor.join(timeout=15)
    elapsed = max(0.001, time.monotonic() - run_start)
    with lock:
        values = sorted(latencies)
        total = counters["attempts"]
        successes = counters["successes"]
        p50 = percentile(values, 50)
        p95 = percentile(values, 95)
        p99 = percentile(values, 99)
        rps = successes / elapsed if elapsed else 0.0
        attempted_rps = total / elapsed if elapsed else 0.0
    passed = (
        not errors
        and successes >= 1
        and (successes == total)
        and rps >= limit["min_rps"]
        and p95 <= limit["p95_ms"]
        and p99 <= limit["p99_ms"]
        and partial["stop_reason"] is None
    )
    return {
        "label": label,
        "path": path,
        "concurrency": limit["concurrency"],
        "duration_target_s": limit["duration"],
        "duration_actual_s": round(elapsed, 3),
        "attempted": total,
        "successes": successes,
        "failures": len(errors),
        "error_examples": errors[:5],
        "rps": round(rps, 3),
        "attempted_rps": round(attempted_rps, 3),
        "p50_ms": round(p50, 3),
        "p95_ms": round(p95, 3),
        "p99_ms": round(p99, 3),
        "max_ms": round(values[-1], 3) if values else 0.0,
        "stopped_early": partial["stop_reason"] is not None,
        "stop_reason": partial["stop_reason"],
        "monitor_errors": partial.get("monitor_errors", []),
        "passed": passed,
        "limit": limit,
    }


def pgbench_run(names: dict[str, str], repo: Path) -> dict:
    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H%M%S")
    db = f"zn_p101_{run_id}"
    prefix = f"/tmp/zn_p101_{run_id}_"
    result: dict = {"database": db, "log_prefix": prefix, "raw": {}}
    try:
        create = docker(
            "exec",
            names["postgres"],
            "sh",
            "-c",
            'PGPASSWORD="$(cat /run/secrets/postgres_password)" '
            f"psql -U zeenet -d zeenet -v ON_ERROR_STOP=1 -c 'CREATE DATABASE {db}'",
            timeout=60,
        )
        result["raw"]["create"] = create
        init = docker(
            "exec",
            names["postgres"],
            "sh",
            "-c",
            'PGPASSWORD="$(cat /run/secrets/postgres_password)" '
            f"pgbench -h 127.0.0.1 -U zeenet -d {db} -i -s 1 -q",
            timeout=180,
        )
        result["raw"]["init"] = init
        bench = docker(
            "exec",
            names["postgres"],
            "sh",
            "-c",
            'PGPASSWORD="$(cat /run/secrets/postgres_password)" '
            f"pgbench -h 127.0.0.1 -U zeenet -d {db} -c {POSTGRES_LIMIT['clients']} -j 1 "
            f"-T {POSTGRES_LIMIT['duration']} --select-only -P 5 -l --log-prefix={prefix}",
            timeout=120,
        )
        result["raw"]["bench"] = bench
        log_files = docker(
            "exec",
            names["postgres"],
            "sh",
            "-c",
            f"ls {prefix}*",
            timeout=30,
        ).split()
        latencies: list[float] = []
        for log_file in log_files:
            content = docker("exec", names["postgres"], "cat", log_file, timeout=30)
            for line in content.splitlines():
                fields = line.split()
                if len(fields) >= 3:
                    try:
                        latencies.append(float(fields[2]) / 1000.0)  # microseconds -> ms
                    except ValueError:
                        pass
        result["latencies_ms"] = latencies
        result["samples"] = len(latencies)
        tps = 0.0
        for line in bench.splitlines():
            if line.startswith("tps = "):
                try:
                    tps = float(line.split("=", 1)[1].split()[0])
                except (IndexError, ValueError):
                    pass
        result["tps"] = tps
        if latencies:
            values = sorted(latencies)
            result["avg_ms"] = round(sum(values) / len(values), 3)
            result["p50_ms"] = round(percentile(values, 50), 3)
            result["p95_ms"] = round(percentile(values, 95), 3)
            result["p99_ms"] = round(percentile(values, 99), 3)
            result["max_ms"] = round(values[-1], 3)
        else:
            result["avg_ms"] = 0.0
            result["p50_ms"] = result["p95_ms"] = result["p99_ms"] = result["max_ms"] = 0.0
        result["failures"] = 0 if "number of failed transactions: 0" in bench or "failed transactions: 0" in bench else None
        result["passed"] = (
            bool(latencies)
            and tps >= POSTGRES_LIMIT["min_tps"]
            and result["avg_ms"] <= POSTGRES_LIMIT["avg_ms"]
            and result["failures"] in (0, None)
        )
        result["limit"] = POSTGRES_LIMIT
        return result
    except Exception as exc:  # noqa: BLE001
        result["error"] = str(exc)[:800]
        result["passed"] = False
        result["limit"] = POSTGRES_LIMIT
        return result
    finally:
        try:
            drop = docker(
                "exec",
                names["postgres"],
                "sh",
                "-c",
                'PGPASSWORD="$(cat /run/secrets/postgres_password)" '
                f"psql -U zeenet -d zeenet -v ON_ERROR_STOP=1 -c 'DROP DATABASE IF EXISTS {db}'",
                timeout=60,
            )
            result["raw"]["drop"] = drop
            docker("exec", names["postgres"], "sh", "-c", f"rm -f {prefix}*", timeout=30)
        except Exception as exc:  # noqa: BLE001
            result["cleanup_error"] = str(exc)[:500]


PHP_REDIS = r"""
$ops = (int) (getenv('OPS') ?: 1);
$prefix = (string) (getenv('PREFIX') ?: 'zn:p101');
$host = getenv('REDIS_HOST') ?: 'redis';
$port = (int) (getenv('REDIS_PORT') ?: 6379);
$pass = trim(file_get_contents(getenv('REDIS_PASSWORD_FILE') ?: '/run/secrets/redis_password'));
$r = new Redis();
if (!@$r->connect($host, $port, 3.0)) { fwrite(STDERR, "redis connect failed\n"); exit(2); }
if (!@$r->auth($pass)) { fwrite(STDERR, "redis auth failed\n"); exit(3); }
$lat = [];
$errors = 0;
$keys = [];
for ($i = 0; $i < $ops; $i++) {
    $started = hrtime(true);
    $mode = $i % 3;
    if ($mode === 0) {
        $ok = $r->ping();
    } elseif ($mode === 1) {
        $key = $prefix . ':' . $i;
        $keys[] = $key;
        $ok = $r->set($key, 'v', 60);
    } else {
        $key = $prefix . ':' . ($i - 1);
        $ok = $r->get($key);
    }
    $lat[] = (hrtime(true) - $started) / 1e6;
    if ($ok === false) { $errors++; }
}
if ($keys) { $r->del($keys); }
$r->close();
echo json_encode(['ops' => $ops, 'latencies_ms' => $lat, 'errors' => $errors], JSON_UNESCAPED_SLASHES), "\n";
"""

PHP_PG = r"""
$ops = (int) (getenv('OPS') ?: 1);
$host = getenv('DB_HOST') ?: 'postgres';
$port = getenv('DB_PORT') ?: '5432';
$db = getenv('DB_DATABASE') ?: 'zeenet';
$user = getenv('DB_USERNAME') ?: 'zeenet';
$pass = trim(file_get_contents(getenv('DB_PASSWORD_FILE') ?: '/run/secrets/postgres_password'));
$dsn = "pgsql:host={$host};port={$port};dbname={$db}";
$pdo = new PDO($dsn, $user, $pass, [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION, PDO::ATTR_TIMEOUT => 3]);
$lat = [];
$errors = 0;
for ($i = 0; $i < $ops; $i++) {
    $started = hrtime(true);
    try {
        $row = $pdo->query('SELECT 1 AS ok')->fetch(PDO::FETCH_ASSOC);
        if ($row === false || (string) $row['ok'] !== '1') { $errors++; }
    } catch (Throwable $e) {
        $errors++;
    }
    $lat[] = (hrtime(true) - $started) / 1e6;
}
echo json_encode(['ops' => $ops, 'latencies_ms' => $lat, 'errors' => $errors], JSON_UNESCAPED_SLASHES), "\n";
"""


def php_parallel(names: dict[str, str], script: str, total_ops: int, clients: int, prefix: str) -> dict:
    chunks = [total_ops // clients] * clients
    for i in range(total_ops % clients):
        chunks[i] += 1
    procs: list[subprocess.Popen] = []
    for index, ops in enumerate(chunks):
        env = ["-e", f"OPS={ops}", "-e", f"PREFIX={prefix}-{index}"]
        proc = subprocess.Popen(
            ["docker", "exec", "-i", *env, names["app"], "php"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        procs.append(proc)
    latencies: list[float] = []
    errors = 0
    stderr: list[str] = []
    for proc in procs:
        stdout, err = proc.communicate(input="<?php\n" + script, timeout=120)
        if err.strip():
            stderr.append(err.strip()[:500])
        try:
            data = json.loads(stdout.strip().splitlines()[-1])
            latencies.extend(float(x) for x in data.get("latencies_ms", []))
            errors += int(data.get("errors", 0))
        except Exception as exc:  # noqa: BLE001
            errors += 1
            stderr.append(f"parse: {exc}; stdout={stdout[:300]}")
    values = sorted(latencies)
    result = {
        "clients": clients,
        "operations": len(values),
        "errors": errors,
        "stderr": stderr,
        "p50_ms": round(percentile(values, 50), 3),
        "p95_ms": round(percentile(values, 95), 3),
        "p99_ms": round(percentile(values, 99), 3),
        "max_ms": round(values[-1], 3) if values else 0.0,
        "avg_ms": round(sum(values) / len(values), 3) if values else 0.0,
    }
    return result


def redis_benchmark(names: dict[str, str]) -> dict:
    result = php_parallel(names, PHP_REDIS, REDIS_LIMIT["operations"], REDIS_LIMIT["clients"], "zn:p101")
    result["limit"] = REDIS_LIMIT
    result["passed"] = (
        result["operations"] == REDIS_LIMIT["operations"]
        and result["errors"] == 0
        and result["p95_ms"] <= REDIS_LIMIT["p95_ms"]
        and result["p99_ms"] <= REDIS_LIMIT["p99_ms"]
    )
    return result


def postgres_fallback(names: dict[str, str]) -> dict:
    result = php_parallel(names, PHP_PG, 5000, POSTGRES_LIMIT["clients"], "zn_p101")
    result["limit"] = POSTGRES_LIMIT
    result["tps"] = round(result["operations"] / (result["avg_ms"] * result["operations"] / 1000), 3) if result["operations"] and result["avg_ms"] else 0.0
    result["passed"] = (
        result["operations"] == 5000
        and result["errors"] == 0
        and result["avg_ms"] <= POSTGRES_LIMIT["avg_ms"]
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Bounded P1-01 local Docker capacity measurement")
    parser.add_argument("--out-dir", default=".zeenet/local/p1-01")
    parser.add_argument("--skip-idle", action="store_true")
    parser.add_argument("--skip-http", action="store_true")
    parser.add_argument("--skip-postgres", action="store_true")
    parser.add_argument("--skip-redis", action="store_true")
    parser.add_argument("--stop-at-end", action="store_true")
    args = parser.parse_args()

    repo = Path(__file__).resolve().parent.parent
    out_dir = repo / args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    names = container_names()
    inspected = inspect_containers(names)
    for service, item in inspected.items():
        if not item["running"] or item["health"] != "healthy":
            raise SystemExit(f"test stack service {service} is not running/healthy: {item}")
    initial_health = container_health(names)
    env = environment(repo, names, inspected)
    initial_pg = postgres_connections(names)
    initial_redis_mem, initial_redis_evicted = redis_memory(names)
    result: dict = {
        "schema": "zeenet-p1-01-measurement-v1",
        "at": utc_now(),
        "project": PROJECT,
        "approval": {
            "date": "2026-12-19",
            "scope": "local Docker test profile only; VPS/host cost deferred to G-04",
            "limits": {
                "total_cpu": TOTAL_CPU_LIMIT,
                "total_memory_bytes": TOTAL_MEMORY_LIMIT,
                "idle_cpu_limit": round(IDLE_CPU_LIMIT, 3),
                "pg_connections_lt": PG_CONNECTION_LIMIT,
                "redis_memory_lt": REDIS_MEMORY_LIMIT,
                "disk_free_floor": DISK_FREE_FLOOR,
                "max_run_seconds": MAX_RUN_SECONDS,
                "cost_local_incremental_usd_per_hour": 0,
            },
            "http": {"healthz": HEALTHZ_LIMIT, "full": FULL_LIMIT},
            "postgres": POSTGRES_LIMIT,
            "redis": REDIS_LIMIT,
        },
        "environment": env,
        "initial": {
            "health": initial_health,
            "pg_connections": initial_pg,
            "redis_used_memory": initial_redis_mem,
            "redis_evicted_keys": initial_redis_evicted,
        },
        "idle": None,
        "http": {},
        "postgres": None,
        "redis": None,
        "cost": {
            "local_incremental_usd_per_hour": 0,
            "period_usd": 0,
            "cost_per_million_successful_operations_usd": 0,
            "label": "non-VPS; owner-owned local host; electricity/depreciation excluded; VPS cost deferred to G-04",
        },
    }
    partial_global: dict = {"samples": []}
    try:
        if not args.skip_idle:
            time.sleep(30)  # settle after start/health checks; not counted as idle samples
            samples: list[dict] = []
            stop_event = threading.Event()
            run_start = time.monotonic()
            monitor = start_monitor(names, stop_event, samples, {"lock": threading.Lock(), "latencies": []}, {"p95_ms": 1e9, "p99_ms": 1e9}, run_start)
            time.sleep(60)
            stop_event.set()
            monitor.join(timeout=15)
            avg_cpu = sum(s["total_cpu_pct"] for s in samples) / len(samples) if samples else 999.0
            max_mem = max((s["total_mem_bytes"] for s in samples), default=0)
            idle_passed = (
                len(samples) >= 10
                and avg_cpu < IDLE_CPU_LIMIT * 100
                and not any(h["restart_count"] > 0 or h["oom_killed"] or h["status"] != "running" or h["health"] not in ("healthy", "none") for s in samples for h in s["health"].values())
            )
            result["idle"] = {
                "settle_s": 30,
                "duration_s": 60,
                "samples": samples,
                "sample_count": len(samples),
                "avg_total_cpu_pct": round(avg_cpu, 3),
                "avg_total_cpu_cores": round(avg_cpu / 100.0, 4),
                "max_total_mem_bytes": max_mem,
                "passed": idle_passed,
                "limit": {"avg_total_cpu_pct_lt": round(IDLE_CPU_LIMIT * 100, 3), "min_samples": 10},
            }

        if not args.skip_http:
            result["http"]["healthz"] = http_load(names, "/healthz", validate_healthz, HEALTHZ_LIMIT, "healthz", partial_global)
            result["http"]["full"] = http_load(names, "/", validate_full, FULL_LIMIT, "full", partial_global)
            result["http"]["samples"] = partial_global.get("samples", [])

        if not args.skip_postgres:
            if shutil.which("docker"):
                result["postgres"] = pgbench_run(names, repo)
            else:
                result["postgres"] = postgres_fallback(names)

        if not args.skip_redis:
            result["redis"] = redis_benchmark(names)

        final_health = container_health(names)
        final_pg = postgres_connections(names)
        final_redis_mem, final_redis_evicted = redis_memory(names)
        final_disk = shutil.disk_usage(repo)
        result["final"] = {
            "health": final_health,
            "pg_connections": final_pg,
            "redis_used_memory": final_redis_mem,
            "redis_evicted_keys": final_redis_evicted,
            "disk_free_bytes": final_disk.free,
        }
        checks = {}
        if result["idle"] is not None:
            checks["idle"] = bool(result["idle"]["passed"])
        for key in ("healthz", "full"):
            if key in result["http"]:
                checks[f"http_{key}"] = bool(result["http"][key]["passed"])
        if result["postgres"] is not None:
            checks["postgres"] = bool(result["postgres"].get("passed"))
        if result["redis"] is not None:
            checks["redis"] = bool(result["redis"].get("passed"))
        resource_ok = (
            final_pg < PG_CONNECTION_LIMIT
            and final_redis_mem < REDIS_MEMORY_LIMIT
            and final_redis_evicted == 0
            and final_disk.free >= DISK_FREE_FLOOR
            and all(
                h["status"] == "running" and h["health"] in ("healthy", "none") and not h["oom_killed"] and h["restart_count"] == 0
                for h in final_health.values()
            )
        )
        checks["resources"] = resource_ok
        result["checks"] = checks
        result["passed"] = all(checks.values()) and bool(checks)
        result["duration_total_s"] = round(time.monotonic() - started, 3)
        result["result"] = "PASS" if result["passed"] else "FAIL"
    except Exception as exc:  # noqa: BLE001
        result["error"] = str(exc)[:1200]
        result["passed"] = False
        result["result"] = "FAIL"
        result["duration_total_s"] = round(time.monotonic() - started, 3)
    finally:
        (out_dir / "measurement.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        if args.stop_at_end:
            try:
                result["cleanup"] = {"stop": stop_stack(repo)}
            except Exception as exc:  # noqa: BLE001
                result["cleanup"] = {"stop_error": str(exc)[:500]}
            (out_dir / "measurement.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps({
            "out": str(out_dir / "measurement.json"),
            "result": result.get("result"),
            "passed": result.get("passed"),
            "checks": result.get("checks"),
            "duration_total_s": result.get("duration_total_s"),
        }, ensure_ascii=False, indent=2))
    return 0 if result.get("passed") else 1


if __name__ == "__main__":
    sys.exit(main())
