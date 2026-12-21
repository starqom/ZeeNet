#!/usr/bin/env bash
# Deterministic P0-04 infrastructure verification for the real ZeeNet stack.
# It uses the verification profile, leaves named volumes intact, and removes only its temporary marker rows.
set -euo pipefail

INFRA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$INFRA_DIR/.." && pwd)"
STACK="$INFRA_DIR/stack.sh"
BASE_URL="http://127.0.0.1:18080"
MARKER="p0-04-$(date -u +%Y%m%dT%H%M%SZ)-$$"
TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/zn-p004.XXXXXX")"
trap 'rm -rf "$TMP_DIR"' EXIT

fail() {
    echo "FAIL: $*" >&2
    exit 1
}

PYTHON_CMD=()
find_python() {
    local candidate
    if [[ -n "${PYTHON_BIN:-}" ]]; then
        if "$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
            PYTHON_CMD=("$PYTHON_BIN")
            return 0
        fi
        return 1
    fi
    for candidate in python3 python; do
        if command -v "$candidate" >/dev/null 2>&1 && \
            "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
            PYTHON_CMD=("$candidate")
            return 0
        fi
    done
    if command -v py >/dev/null 2>&1 && \
        py -3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
        PYTHON_CMD=(py -3)
        return 0
    fi
    return 1
}

run_python() {
    "${PYTHON_CMD[@]}" -X utf8 -B "$@"
}

find_python || fail "Python 3.8+ is required for deterministic config/HTTP assertions (set PYTHON_BIN if needed)"
command -v docker >/dev/null 2>&1 || fail "docker CLI is not available"

compose_test() {
    (
        unset ZN_ENV ZN_PROJECT_NAME ZN_HTTP_BIND ZN_HTTP_PORT ZN_SECRETS_DIR ZN_DB_NAME ZN_DB_USER
        cd "$INFRA_DIR" && docker compose --env-file env/test.env -f compose.yaml "$@"
    )
}

echo "[1/8] config matrix (dev/test/staging)"
for env_name in dev test staging; do
    bash "$STACK" --env "$env_name" config --format json > "$TMP_DIR/config-$env_name.json"
done

run_python - "$INFRA_DIR" "$TMP_DIR" <<'PY'
import json
import sys
from pathlib import Path

infra = Path(sys.argv[1])
tmp = Path(sys.argv[2])
envs = ("dev", "test", "staging")
configs = {
    env: json.loads((tmp / f"config-{env}.json").read_text(encoding="utf-8"))
    for env in envs
}
expected_names = {
    "dev": "zeenet-dev",
    "test": "zeenet-test",
    "staging": "zeenet-staging",
}
expected_ports = {
    "dev": ("127.0.0.1", "8282"),
    "test": ("127.0.0.1", "18080"),
    "staging": ("0.0.0.0", "18282"),
}
expected_images = {
    "nginx": "nginx:1.30.9-alpine@sha256:83cc137be6094da4a311e2882a048eb15d463ff06250f4c05dd611d27468bdce",
    "postgres": "postgres:18.7-alpine@sha256:8b91ad9fee480dd9c050dd82285299bd6922db2a7cf19afb00fdb936ec561ce5",
    "redis": "redis:8.12.2-alpine@sha256:7c001f908c1ff6b7cb87fabf75dce17abea4de0f4a4a1e26d94a43a7c2a4ddb2",
}
expected_limits = {
    "nginx": (0.25, 50331648),
    "app": (0.5, 201326592),
    "postgres": (0.5, 268435456),
    "redis": (0.25, 100663296),
}
expected_services = {"nginx", "app", "postgres", "redis"}
expected_secret_files = {
    "postgres_password": "postgres_password",
    "redis_password": "redis_password",
    "redis_config": "redis.conf",
}

for env in envs:
    cfg = configs[env]
    assert cfg["name"] == expected_names[env], (env, cfg["name"])
    assert set(cfg["services"]) == expected_services, (env, sorted(cfg["services"]))
    assert set(cfg["networks"]) == {"edge", "backend"}
    assert cfg["networks"]["backend"]["internal"] is True
    assert not cfg["networks"]["edge"].get("internal")
    assert set(cfg["volumes"]) == {"postgres_data", "redis_data"}

    services = cfg["services"]
    for name in expected_services:
        service = services[name]
        assert service.get("logging", {}).get("driver") == "json-file", (env, name)
        options = service["logging"].get("options", {})
        assert options.get("max-size") == "10m" and options.get("max-file") == "3", (env, name)
        assert service.get("healthcheck", {}).get("test"), (env, name)
        limits = service.get("deploy", {}).get("resources", {}).get("limits", {})
        cpus, memory = expected_limits[name]
        assert float(limits.get("cpus")) == cpus, (env, name, limits)
        assert int(limits.get("memory")) == memory, (env, name, limits)
        assert service.get("restart") == "unless-stopped", (env, name)

    assert "ports" not in services["app"]
    assert "ports" not in services["postgres"]
    assert "ports" not in services["redis"]
    ports = services["nginx"].get("ports", [])
    assert len(ports) == 1, (env, ports)
    port = ports[0]
    assert port.get("host_ip") == expected_ports[env][0], (env, port)
    assert port.get("published") == expected_ports[env][1], (env, port)
    assert port.get("target") == 8282 and port.get("protocol") == "tcp", (env, port)
    assert {port.get("published") for port in ports}.isdisjoint({"5432", "6379"})

    assert set(services["nginx"].get("networks", {})) == {"edge"}
    assert set(services["app"].get("networks", {})) == {"edge", "backend"}
    assert set(services["postgres"].get("networks", {})) == {"backend"}
    assert set(services["redis"].get("networks", {})) == {"backend"}

    for name, expected_image in expected_images.items():
        assert services[name]["image"] == expected_image, (env, name, services[name]["image"])
        assert "@sha256:" in services[name]["image"], (env, name)
    assert services["app"]["image"] == "zeenet/php-fpm:8.5.14-p0.4"
    assert services["app"]["environment"]["APP_ENV"] == env

    pg_volumes = [v for v in services["postgres"]["volumes"] if v.get("target") == "/var/lib/postgresql"]
    assert len(pg_volumes) == 1 and pg_volumes[0]["type"] == "volume", (env, pg_volumes)
    assert pg_volumes[0]["source"] == "postgres_data"
    redis_volumes = [v for v in services["redis"]["volumes"] if v.get("target") == "/data"]
    assert len(redis_volumes) == 1 and redis_volumes[0]["type"] == "volume", (env, redis_volumes)
    assert redis_volumes[0]["source"] == "redis_data"

    assert services["app"]["depends_on"]["postgres"]["condition"] == "service_healthy"
    assert services["app"]["depends_on"]["redis"]["condition"] == "service_healthy"
    assert services["nginx"]["depends_on"]["app"]["condition"] == "service_healthy"

    pg_secrets = {s["source"] for s in services["postgres"].get("secrets", [])}
    app_secrets = {s["source"] for s in services["app"].get("secrets", [])}
    redis_secrets = {s["source"] for s in services["redis"].get("secrets", [])}
    assert pg_secrets == {"postgres_password"}
    assert app_secrets == {"postgres_password", "redis_password"}
    assert redis_secrets == {"redis_password", "redis_config"}
    redis_targets = {s["source"]: s.get("target") for s in services["redis"]["secrets"]}
    assert redis_targets["redis_config"] == "redis.conf"

    assert set(cfg.get("secrets", {})) == set(expected_secret_files), (env, cfg.get("secrets"))
    for key, filename in expected_secret_files.items():
        path = Path(cfg["secrets"][key]["file"])
        assert path.name == filename, (env, key, path)
        assert path.parent.name == env, (env, key, path)
        assert path.parent.parent.name == "secrets", (env, key, path)

config_names = {cfg["name"] for cfg in configs.values()}
assert len(config_names) == 3
secret_dirs = {
    Path(cfg["secrets"]["postgres_password"]["file"]).parent
    for cfg in configs.values()
}
assert len(secret_dirs) == 3

dockerfile = (infra / "php" / "Dockerfile").read_text(encoding="utf-8")
assert "FROM php:8.5.14-fpm-alpine@sha256:4507451ecf88b13d3b00819654ed6e76e296253f618a8d84404761dcf8385a63" in dockerfile
assert "redis-6.3.0" in dockerfile
print("config_profiles=PASS services=4 pinned_images=3 separate_secret_dirs=3")
PY

echo "[2/8] start test profile"
bash "$STACK" --env test start
bash "$STACK" --env test status | tee "$TMP_DIR/status-running.txt"
for service in nginx app postgres redis; do
    grep -q "$service" "$TMP_DIR/status-running.txt" || fail "status does not list $service"
done
running_services="$(compose_test ps --status running --services | tr -d '\r')"
[[ "$(printf '%s\n' "$running_services" | grep -c .)" -eq 4 ]] || fail "expected four running services"

container_ids=()
while IFS= read -r container_id; do
    [[ -n "$container_id" ]] && container_ids+=("$container_id")
done < <(compose_test ps -q | tr -d '\r')
[[ "${#container_ids[@]}" -eq 4 ]] || fail "expected four running container IDs"
docker inspect "${container_ids[@]}" > "$TMP_DIR/containers.json"
docker network inspect zeenet-test_edge zeenet-test_backend > "$TMP_DIR/networks.json"
run_python - "$INFRA_DIR" "$TMP_DIR" <<'PY'
import json
import sys
from pathlib import Path

infra = Path(sys.argv[1])
tmp = Path(sys.argv[2])
containers = json.loads((tmp / "containers.json").read_text(encoding="utf-8"))
assert len(containers) == 4, len(containers)
by_service = {
    item["Config"]["Labels"]["com.docker.compose.service"]: item
    for item in containers
}
assert set(by_service) == {"nginx", "app", "postgres", "redis"}, sorted(by_service)
expected_cpus = {
    "nginx": 250_000_000,
    "app": 500_000_000,
    "postgres": 500_000_000,
    "redis": 250_000_000,
}
expected_memory = {
    "nginx": 50_331_648,
    "app": 201_326_592,
    "postgres": 268_435_456,
    "redis": 100_663_296,
}
expected_networks = {
    "nginx": {"zeenet-test_edge"},
    "app": {"zeenet-test_edge", "zeenet-test_backend"},
    "postgres": {"zeenet-test_backend"},
    "redis": {"zeenet-test_backend"},
}
expected_volumes = {
    "postgres": ("/var/lib/postgresql", "postgres_data"),
    "redis": ("/data", "redis_data"),
}

for service, item in by_service.items():
    host = item["HostConfig"]
    state = item["State"]
    assert state["Running"] is True and state["Health"]["Status"] == "healthy", (service, state)
    assert host["NanoCpus"] == expected_cpus[service], (service, host["NanoCpus"])
    assert host["Memory"] == expected_memory[service], (service, host["Memory"])
    assert host["LogConfig"]["Type"] == "json-file", (service, host["LogConfig"])
    assert host["LogConfig"]["Config"] == {"max-file": "3", "max-size": "10m"}, (service, host["LogConfig"])
    assert host["RestartPolicy"]["Name"] == "unless-stopped", (service, host["RestartPolicy"])
    assert set(item["NetworkSettings"]["Networks"]) == expected_networks[service], (service, item["NetworkSettings"]["Networks"])
    bindings = host.get("PortBindings") or {}
    if service == "nginx":
        assert bindings == {
            "8282/tcp": [{"HostIp": "127.0.0.1", "HostPort": "18080"}]
        }, bindings
    else:
        assert not bindings, (service, bindings)

assert by_service["redis"]["Config"]["User"] == "redis", by_service["redis"]["Config"]["User"]

for service, (destination, suffix) in expected_volumes.items():
    matches = [
        mount for mount in by_service[service]["Mounts"]
        if mount["Type"] == "volume" and mount["Destination"] == destination
    ]
    assert len(matches) == 1, (service, matches)
    assert matches[0]["Name"] == f"zeenet-test_{suffix}", (service, matches[0]["Name"])

networks = {item["Name"]: item for item in json.loads((tmp / "networks.json").read_text(encoding="utf-8"))}
assert networks["zeenet-test_backend"]["Internal"] is True
assert networks["zeenet-test_edge"]["Internal"] is False

secret_values = []
for name in ("postgres_password", "redis_password"):
    value = (infra / "secrets" / "test" / name).read_text(encoding="utf-8").strip()
    assert len(value) == 48, (name, len(value))
    secret_values.append(value)

redis_conf = (infra / "secrets" / "test" / "redis.conf").read_text(encoding="utf-8")
assert f"requirepass {secret_values[1]}" in redis_conf

scan_paths = list(tmp.glob("config-*.json")) + [tmp / "containers.json", tmp / "networks.json"]
scan_paths += [
    path for path in infra.rglob("*")
    if path.is_file() and "secrets" not in path.parts and path not in scan_paths
]
for secret in secret_values:
    for path in scan_paths:
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert secret not in text, f"secret value found in {path}"

for item in containers:
    env_blob = "\n".join(item["Config"].get("Env") or [])
    for secret in secret_values:
        assert secret not in env_blob, "secret value present in container environment"

print(
    "runtime_invariants=PASS networks=edge+internal-backend limits=PASS "
    "log_rotation=json-file/10m/3 ports=loopback-only secrets_in_env=0 secret_leaks=0"
)
PY

if [[ "$(uname -s)" == "Linux" ]]; then
    secret_dir_mode="$(stat -c '%a' "$INFRA_DIR/secrets/test")"
    [[ "$secret_dir_mode" == "700" ]] || fail "secret directory mode is $secret_dir_mode, expected 700"
    for secret_name in postgres_password redis_password redis.conf; do
        secret_mode="$(stat -c '%a' "$INFRA_DIR/secrets/test/$secret_name")"
        [[ "$secret_mode" == "444" ]] || fail "$secret_name mode is $secret_mode, expected 444"
    done
fi
compose_test exec -T redis sh -c 'test "$(id -u)" != "0" && test -r /run/secrets/redis.conf && test -r /run/secrets/redis_password' \
    || fail "Redis user cannot read its secret files"
compose_test exec -T -u www-data app php -r 'foreach (["/run/secrets/postgres_password", "/run/secrets/redis_password"] as $f) { $v = @file_get_contents($f); if ($v === false || trim($v) === "") { exit(1); } }' \
    || fail "PHP-FPM worker user cannot read app secret files"
echo "secret_read_access=PASS redis_user_nonroot=yes app_worker_www-data=yes"

echo "[3/8] HTTP smoke (Nginx -> PHP-FPM -> PostgreSQL + Redis)"
run_python - "$BASE_URL" <<'PY'
import json
import sys
import urllib.error
import urllib.request

base = sys.argv[1].rstrip("/")
with urllib.request.urlopen(base + "/healthz", timeout=5) as response:
    body = response.read().decode("utf-8")
    assert response.status == 200 and body.strip() == "ok", (response.status, body)
    assert response.headers.get("Server") == "nginx", response.headers.get("Server")
    assert "X-Powered-By" not in response.headers, dict(response.headers)
with urllib.request.urlopen(base + "/", timeout=10) as response:
    body = response.read().decode("utf-8")
    data = json.loads(body)
    assert response.status == 200, (response.status, body)
    assert response.headers.get("Server") == "nginx", response.headers.get("Server")
    assert "X-Powered-By" not in response.headers, dict(response.headers)
    assert data["ok"] is True, data
    assert data["env"] == "test", data
    assert data["php"] == "8.5.14", data
    assert data["sapi"] == "fpm-fcgi", data
    assert data["postgres"] == "ok", data
    assert data["redis"] == "ok", data
    assert data["postgres_database"] == "zeenet", data
with urllib.request.urlopen(base + "/api/v1/health", timeout=10) as response:
    assert response.status == 200 and response.headers.get_content_type() == "application/json"
    assert response.headers.get("Cache-Control") == "no-store"
    health = json.load(response)
    revision = health.pop("revision_at_start")
    assert revision and health == {"version": 1, "ok": True, "postgres": "ok", "redis": "ok"}
with urllib.request.urlopen(base + "/status", timeout=10) as response:
    assert response.status == 200 and response.headers.get_content_type() == "text/html"
    assert response.headers.get("Cache-Control") == "no-store"
    page = response.read().decode("utf-8")
    assert all(s in page for s in (revision, 'dir="rtl"', 'PostgreSQL', 'Redis', '/api/v1/health'))
    assert all(s not in page for s in ("postgres_database", "password", "/run/secrets", "fpm-fcgi"))
try:
    urllib.request.urlopen(base + "/missing", timeout=5)
except urllib.error.HTTPError as error:
    assert error.code == 404, error.code
else:
    raise AssertionError("unknown path did not return 404")
print("http_smoke=" + json.dumps({
    "env": data["env"],
    "php": data["php"],
    "sapi": data["sapi"],
    "postgres": data["postgres"],
    "redis": data["redis"],
}, separators=(",", ":")) + " headers=hardened missing_path=404")
PY

echo "[4/8] direct PostgreSQL/Redis checks"
pg_result="$(compose_test exec -T postgres psql -U zeenet -d zeenet -Atc "SELECT current_database(), current_user, current_setting('server_version')" | tr -d '\r')"
[[ "$pg_result" == "zeenet|zeenet|18.7" ]] || fail "unexpected PostgreSQL result: $pg_result"
redis_result="$(compose_test exec -T redis sh -c 'REDISCLI_AUTH="$(cat /run/secrets/redis_password)" redis-cli --no-auth-warning ping' | tr -d '\r')"
[[ "$redis_result" == "PONG" ]] || fail "unexpected Redis result: $redis_result"
set +e
unauth_result="$(compose_test exec -T redis redis-cli ping 2>&1)"
set -e
[[ "$unauth_result" == *"NOAUTH"* ]] || fail "Redis accepted an unauthenticated PING"
pg_shared_buffers="$(compose_test exec -T postgres psql -U zeenet -d zeenet -Atc 'SHOW shared_buffers' | tr -d '\r')"
[[ "$pg_shared_buffers" == "64MB" ]] || fail "unexpected PostgreSQL shared_buffers: $pg_shared_buffers"
pg_max_connections="$(compose_test exec -T postgres psql -U zeenet -d zeenet -Atc 'SHOW max_connections' | tr -d '\r')"
[[ "$pg_max_connections" == "50" ]] || fail "unexpected PostgreSQL max_connections: $pg_max_connections"
redis_maxmemory="$(compose_test exec -T redis sh -c 'REDISCLI_AUTH="$(cat /run/secrets/redis_password)" redis-cli --no-auth-warning CONFIG GET maxmemory' | tail -n 1 | tr -d '\r')"
[[ "$redis_maxmemory" == "67108864" ]] || fail "unexpected Redis maxmemory: $redis_maxmemory"
redis_appendonly="$(compose_test exec -T redis sh -c 'REDISCLI_AUTH="$(cat /run/secrets/redis_password)" redis-cli --no-auth-warning CONFIG GET appendonly' | tail -n 1 | tr -d '\r')"
[[ "$redis_appendonly" == "yes" ]] || fail "unexpected Redis appendonly: $redis_appendonly"
echo "postgres_direct=$pg_result tuning=shared_buffers:${pg_shared_buffers},max_connections:${pg_max_connections} redis_direct=$redis_result redis_maxmemory=$redis_maxmemory redis_appendonly=$redis_appendonly redis_unauthenticated=NOAUTH"

echo "[5/8] stop/start persistence"
compose_test exec -T postgres psql -U zeenet -d zeenet -v ON_ERROR_STOP=1 -c \
    "CREATE TABLE IF NOT EXISTS zn_p0_04_smoke (id integer PRIMARY KEY, marker text NOT NULL); INSERT INTO zn_p0_04_smoke (id, marker) VALUES (1, '$MARKER') ON CONFLICT (id) DO UPDATE SET marker = EXCLUDED.marker;" >/dev/null
compose_test exec -T redis sh -c 'REDISCLI_AUTH="$(cat /run/secrets/redis_password)" redis-cli --no-auth-warning SET zn:p0_04:marker "$1"' sh "$MARKER" >/dev/null

check_markers() {
    local pg_marker redis_marker
    pg_marker="$(compose_test exec -T postgres psql -U zeenet -d zeenet -Atc "SELECT marker FROM zn_p0_04_smoke WHERE id = 1" | tr -d '\r')"
    redis_marker="$(compose_test exec -T redis sh -c 'REDISCLI_AUTH="$(cat /run/secrets/redis_password)" redis-cli --no-auth-warning GET zn:p0_04:marker' | tr -d '\r')"
    [[ "$pg_marker" == "$MARKER" ]] || fail "PostgreSQL marker did not survive"
    [[ "$redis_marker" == "$MARKER" ]] || fail "Redis marker did not survive"
}

bash "$STACK" --env test stop
running_after_stop="$(compose_test ps --status running --services | tr -d '\r' || true)"
[[ -z "$running_after_stop" ]] || fail "services still running after stop: $running_after_stop"
run_python - "$BASE_URL" <<'PY'
import sys
import urllib.error
import urllib.request

try:
    urllib.request.urlopen(sys.argv[1].rstrip("/") + "/healthz", timeout=2)
except urllib.error.HTTPError as error:
    raise SystemExit(f"endpoint still served HTTP after stop: {error.code}")
except (urllib.error.URLError, TimeoutError, ConnectionError):
    print("stopped_endpoint=unreachable")
else:
    raise SystemExit("endpoint is still reachable after stop")
PY

bash "$STACK" --env test start
check_markers
echo "markers_after_stop_start=PASS"

echo "[6/8] restart persistence"
bash "$STACK" --env test restart
check_markers
echo "markers_after_restart=PASS"

echo "[7/8] clean synthetic markers"
compose_test exec -T postgres psql -U zeenet -d zeenet -v ON_ERROR_STOP=1 -c "DROP TABLE IF EXISTS zn_p0_04_smoke;" >/dev/null
compose_test exec -T redis sh -c 'REDISCLI_AUTH="$(cat /run/secrets/redis_password)" redis-cli --no-auth-warning DEL zn:p0_04:marker' >/dev/null
remaining_pg="$(compose_test exec -T postgres psql -U zeenet -d zeenet -Atc "SELECT to_regclass('public.zn_p0_04_smoke') IS NULL" | tr -d '\r')"
[[ "$remaining_pg" == "t" ]] || fail "synthetic PostgreSQL table still exists"
remaining_redis="$(compose_test exec -T redis sh -c 'REDISCLI_AUTH="$(cat /run/secrets/redis_password)" redis-cli --no-auth-warning EXISTS zn:p0_04:marker' | tr -d '\r')"
[[ "$remaining_redis" == "0" ]] || fail "synthetic Redis marker still exists"
echo "synthetic_markers_removed=PASS"

echo "[8/8] preserve named volumes, stop test stack"
bash "$STACK" --env test stop
docker volume inspect zeenet-test_postgres_data >/dev/null
docker volume inspect zeenet-test_redis_data >/dev/null
running_after_final_stop="$(compose_test ps --status running --services | tr -d '\r' || true)"
[[ -z "$running_after_final_stop" ]] || fail "services still running after final stop"
echo "volumes_preserved=zeenet-test_postgres_data,zeenet-test_redis_data"
echo "P0-04 deterministic verification: PASS"
