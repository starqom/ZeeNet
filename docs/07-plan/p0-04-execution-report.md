# P0-04 Execution Report — Minimal Docker Compose Infrastructure Baseline

## Status

**Accepted — independent review PASS recorded 2026-12-18.** This report records the accepted P0-04 infrastructure baseline for the real ZeeNet product and its deterministic local verification evidence. Acceptance covers only this minimal infrastructure baseline and authorizes no P0-05, product, Laravel, or P1 work.

| Field | Value |
|---|---|
| Plan row | `P0-04` (`zn-devops`) — build minimal Docker Compose and private network; define dev/test/staging profiles, pinned versions and digests, health checks, and persistent volumes |
| Plan generation | `laravel-docker-vps-01` (`zeenet-plan-v5`) |
| Synced baseline before work | `main` at `6a6974b2657612305f7ee90de5683a94d687b6e0` (`origin/main` equal; clean worktree) |
| Report date | 2026-12-18 (+03:30) |
| Plan counts at validation | `118` total / `3` accepted / `115` pending (P0-04 pending independent review) |
| Plan counts after acceptance | `118` total / `4` accepted / `114` pending (P0-01, P0-02, P0-03, and P0-04 accepted) |
| Repository visibility | **Public** by owner decision; refined public-safe material only; ADR-0003 later superseded the earlier private-before-P4 deadline (public across phases) |
| Scope | Minimal Docker Compose infrastructure baseline only; no Laravel install, product code, P0-05, staging deployment, provider calls, or real data |

**Implementation entry points:** [`infra/compose.yaml`](../../infra/compose.yaml), [`infra/README.md`](../../infra/README.md), `infra/env/`, `infra/nginx/`, `infra/php/`, `infra/redis/`, `infra/smoke/`, [`infra/stack.sh`](../../infra/stack.sh), and [`infra/verify.sh`](../../infra/verify.sh).

## Required-evidence record

| Required evidence | Result |
|---|---|
| Compose config for dev/test/staging | **Verified.** One `infra/compose.yaml` plus three small non-secret profiles under `infra/env/`; all three render successfully with `./infra/stack.sh --env <profile> config --quiet` and pass the deterministic config matrix (`4` services, `3` pinned external images, `3` separate secret directories). |
| Pinned versions and digests | **Verified.** Nginx `1.30.9`, PostgreSQL `18.7`, and Redis `8.12.2` images are referenced by tag plus SHA-256 digest. PHP-FPM `8.5.14` is built locally from a digest-pinned `php:8.5.14-fpm-alpine` base with `pdo_pgsql` and pinned PECL `redis-6.3.0`. |
| Private network and no public database port | **Verified by config and runtime inspection.** Only Nginx publishes a host port (`127.0.0.1:18080` in `test`). PostgreSQL and Redis publish no host port, attach only to the internal `backend` network, and have no external route. |
| Health checks and dependency order | **Verified.** All four services have health checks. Compose starts PostgreSQL and Redis first, waits for health, then starts `app` after PostgreSQL/Redis are healthy, then starts Nginx after `app` is healthy. |
| Persistent volumes | **Verified.** Named volumes `postgres_data` (`/var/lib/postgresql`, `PGDATA=/var/lib/postgresql/18/docker`) and `redis_data` (`/data`). Verification markers survived `stop`/`start` and `restart`; named volumes remain after final stop. |
| Real connectivity check of Nginx, PHP, PostgreSQL, Redis | **Verified.** `./infra/verify.sh` passed: Nginx → PHP-FPM → PostgreSQL + Redis over HTTP, direct database/Redis checks, Redis authentication enforcement, non-root secret read access, and persistence across stop/start and restart. |
| Secrets outside Git | **Verified.** Secrets are generated into ignored `infra/secrets/<profile>/` files (`0700` directory, `0444` files), mounted as files, readable by non-root container workers, and absent from Compose configs, source files, and container environments. Verification checks report zero leaks; no secret value is recorded in this report. |
| Resource limits, log rotation, tuning | **Verified by config and runtime inspection.** Each service has CPU/memory limits and `json-file` log rotation (`max-size: 10m`, `max-file: 3`); PostgreSQL uses `shared_buffers=64MB`/`max_connections=50`; Redis uses AOF (`appendfsync everysec`), `maxmemory 64mb`, `noeviction`. |
| Actual CPU/RAM/disk usage | **Captured below** from a live local verification-profile stack; point-in-time baseline only, not a capacity or production claim. |
| Cleanup without deleting persistent volumes | **Verified.** Temporary verification table/key removed and verified absent; temporary config/secret artifacts for unstarted profiles removed; build cache pruned. Stack stopped cleanly. Named volumes preserved; ignored verification-profile secrets retained to match the retained PostgreSQL cluster. |

## Implemented layout

| Path | Purpose |
|---|---|
| `.gitattributes` | Normalizes LF line endings for shell, PHP, config, YAML, env profiles, and Dockerfile across Windows/Linux checkouts. |
| `.gitignore` | Keeps `.env`/secrets/volumes ignored while explicitly unignoring only the three reviewed non-secret profiles `infra/env/dev.env`, `infra/env/test.env`, and `infra/env/staging.env`. |
| `infra/compose.yaml` | Single Compose definition for `nginx`, `app`, `postgres`, and `redis` with networks, named volumes, secrets, limits, logging, health checks, and dependencies. |
| `infra/env/dev.env`, `test.env`, `staging.env` | Non-secret environment profiles: project name, bind address, port, database metadata, and secret directory. |
| `infra/nginx/default.conf` | Nginx ingress on port 8080: `/healthz` health response, `/` and `/index.php` to PHP-FPM, `server_tokens off`, unknown paths return 404. |
| `infra/php/Dockerfile` | Minimal derived PHP-FPM image based on digest-pinned PHP `8.5.14`, adding `libpq`/`pdo_pgsql` and PECL `redis-6.3.0`, then removing build dependencies. |
| `infra/php/conf/zz-zn.ini`, `zz-zn-fpm.conf` | PHP hardening (`expose_php=Off`, error display off, OPcache) and bounded FPM pool (`pm.max_children=3`, timeout 30s). |
| `infra/php/healthcheck.php` | App health check: PHP-FPM socket, authenticated PostgreSQL query, authenticated Redis `PING`; prints only safe error categories. |
| `infra/smoke/public/index.php` | Internal connectivity-probe fixture (not product UI); returns JSON status and environment name, no secrets. |
| `infra/redis/redis.conf` | Base Redis config with bind, protected mode, AOF persistence, memory policy, and no embedded password; runtime `requirepass` is appended into the ignored generated config. |
| `infra/stack.sh` | Portable Bash lifecycle commands: `init`, `config`, `start`, `stop`, `restart`, `status`. |
| `infra/verify.sh` | Deterministic config/runtime/connectivity/persistence verification with temporary local markers only. |

## Services, images, networks, and limits

| Service | Pinned image | Networks | Published host port | CPU / memory limit | Health check |
|---|---|---|---|---|---|
| `nginx` | `nginx:1.30.9-alpine@sha256:83cc137be6094da4a311e2882a048eb15d463ff06250f4c05dd611d27468bdce` | `edge` | `dev` `127.0.0.1:8080`, `test` `127.0.0.1:18080`, `staging` `0.0.0.0:8080` → container `8080/tcp` | `0.25` / `48 MiB` | `wget` `/healthz` equals `ok` |
| `app` | `zeenet/php-fpm:8.5.14-p0.4`, built from `php:8.5.14-fpm-alpine@sha256:4507451ecf88b13d3b00819654ed6e76e296253f618a8d84404761dcf8385a63` | `edge`, `backend` | none | `0.50` / `192 MiB` | PHP CLI verifies FPM, PostgreSQL, Redis |
| `postgres` | `postgres:18.7-alpine@sha256:8b91ad9fee480dd9c050dd82285299bd6922db2a7cf19afb00fdb936ec561ce5` | `backend` (internal) | none | `0.50` / `256 MiB` | `pg_isready` against user/database |
| `redis` | `redis:8.12.2-alpine@sha256:7c001f908c1ff6b7cb87fabf75dce17abea4de0f4a4a1e26d94a43a7c2a4ddb2` | `backend` (internal) | none | `0.25` / `96 MiB` | authenticated `redis-cli PING` equals `PONG` |

- `backend` is an internal bridge network; `edge` is a non-internal bridge network. Only Nginx is on `edge`; `app` joins both; `postgres` and `redis` join only `backend`.
- PostgreSQL runs as the official image's `postgres` server process after its entrypoint drops privileges. Redis is explicitly configured to run directly as the image's non-root `redis` user without bundled modules, avoiding the official entrypoint's module loading. The PHP-FPM master runs as root and serves workers as `www-data`.
- All four services use `restart: unless-stopped` and `json-file` logging with `max-size: 10m`, `max-file: 3`.
- Volume mapping: `postgres_data` mounts `/var/lib/postgresql` with `PGDATA=/var/lib/postgresql/18/docker`; `redis_data` mounts `/data`. Both are named Docker volumes, never host bind mounts.

## Environment profiles

| Profile | Compose project | Host bind | Secret directory | P0-04 use |
|---|---|---|---|---|
| `dev` | `zeenet-dev` | `127.0.0.1:8080` | `infra/secrets/dev/` (ignored) | Config validated only; not started |
| `test` | `zeenet-test` | `127.0.0.1:18080` | `infra/secrets/test/` (ignored) | Started for deterministic connectivity and persistence verification |
| `staging` | `zeenet-staging` | `0.0.0.0:8080` | `infra/secrets/staging/` (ignored) | Config definition only; not deployed; TLS/host provisioning later |

Only `test` was run. `config`, `status`, and `stop` do not create or modify secret files; `init`, `start`, and `restart` do. `staging` is a Compose definition for later host/VPS gates, not a deployment claim.

## Verified runtime versions and image facts

| Component | Observed value | Evidence |
|---|---|---|
| Nginx | `nginx/1.30.9` | `nginx -v` inside `zeenet-test-nginx-1` |
| PHP | `PHP 8.5.14` CLI/FPM, `pdo_pgsql` loaded, OPcache loaded, `redis` extension `6.3.0` | `php -v`, `php -m`, `php --ri redis`; HTTP probe reports `sapi=fpm-fcgi` |
| PostgreSQL | `PostgreSQL 18.7` server; `psql` database/user `zeenet`; `server_version` `18.7`; `shared_buffers` `64MB`; `max_connections` `50` | `postgres --version`, direct `psql` check |
| Redis | `redis-server v=8.12.2`; `maxmemory` `67108864`; `appendonly` `yes`; unauthenticated `PING` rejected `NOAUTH` | `redis-server --version`, authenticated CLI checks |
| Derived PHP image | ID `sha256:c5e0a59a2278c601e5913caf91194e5660d60d6acfbfb5d5e022eeb1873397dd`; created `2026-12-18T16:24:18.761858523Z` | `docker image inspect zeenet/php-fpm:8.5.14-p0.4` |
| Docker measurement environment | Engine/client `29.6.1`, Compose `v5.3.0`, Docker VM `linux/x86_64`, 12 CPUs, ~15.54 GiB memory (time-sensitive), overlayfs | `docker version`, `docker compose version`, `docker info` |

The local `app` tag is a build output, not a registry publication. Its base image is digest-pinned and its extension source is version-pinned (`redis-6.3.0`); immutable CI/registry image publication belongs to later P0-11 work. The official PHP image does not include `pdo_pgsql`/`redis`, so the minimal local derived image is required for real connectivity tests.

## Deterministic verification run

Command (from repository root, Git Bash 5.3.15 on Windows; Linux Bash supported by the script):

```bash
./infra/verify.sh
```

The script exited `0`. Key assertion output (timestamps and Docker wait progress omitted):

```text
config_profiles=PASS services=4 pinned_images=3 separate_secret_dirs=3
runtime_invariants=PASS networks=edge+internal-backend limits=PASS log_rotation=json-file/10m/3 ports=loopback-only secrets_in_env=0 secret_leaks=0
secret_read_access=PASS redis_user_nonroot=yes app_worker_www-data=yes
http_smoke={"env":"test","php":"8.5.14","sapi":"fpm-fcgi","postgres":"ok","redis":"ok"} headers=hardened missing_path=404
postgres_direct=zeenet|zeenet|18.7 tuning=shared_buffers:64MB,max_connections:50 redis_direct=PONG redis_maxmemory=67108864 redis_appendonly=yes redis_unauthenticated=NOAUTH
stopped_endpoint=unreachable
markers_after_stop_start=PASS
markers_after_restart=PASS
synthetic_markers_removed=PASS
volumes_preserved=zeenet-test_postgres_data,zeenet-test_redis_data
P0-04 deterministic verification: PASS
```

What the steps prove:

1. **Config matrix:** all three profiles resolve with four services, pinned external images, internal backend network, named volumes, separate project names/directories, health-dependent startup order, limits, and log rotation. `dev`/`staging` config validation did not create their secret files.
2. **Runtime invariants:** live containers match configured CPU/memory limits, log settings, restart policy, networks, loopback-only Nginx port mapping, and no port bindings on app/PostgreSQL/Redis; Redis runs as non-root user `redis`; named volumes attach at expected destinations. Secret values are absent from rendered configs, source files, container environments, and inspect/network JSON. The non-root Redis user and PHP-FPM `www-data` worker can read their mounted secret files.
3. **HTTP connectivity:** `/healthz` returns `200 ok`; `/` returns `200` JSON with `ok=true`, `env=test`, `php=8.5.14`, `sapi=fpm-fcgi`, PostgreSQL and Redis both `ok`; response headers have bare `Server: nginx`, no `X-Powered-By`; `/missing` returns 404.
4. **Direct checks:** PostgreSQL reports database/user `zeenet` and version `18.7`; tuned values match; authenticated Redis returns `PONG`; unauthenticated Redis returns `NOAUTH`.
5. **Stop/start persistence:** a temporary PostgreSQL row and Redis key survive `stack.sh --env test stop` (endpoint becomes unreachable only on connection failure; HTTP errors fail the check), then `start` and marker checks.
6. **Restart persistence:** markers survive `stack.sh --env test restart` and health checks.
7. **Cleanup:** temporary table dropped and marker deleted, both verified absent.
8. **Preservation:** final `stop` leaves all containers stopped while both named volumes remain; no `compose down -v` or volume deletion was run.

## Actual resource usage (local verification-profile snapshot)

Measured with `docker stats --no-stream` while the plan-defined `test` profile stack was running and healthy after connectivity verification, using the Docker environment in the table above. Two samples were taken 8 seconds apart; values are point-in-time OS/Docker accounting and vary with periodic health checks. They are not load-test, capacity, or production claims.

| Service | CPU sample 1 | CPU sample 2 | Memory sample 2 | Memory / limit | PIDs |
|---|---:|---:|---:|---:|---:|
| `nginx` | 2.58% | 0.00% | 11.52 MiB | 11.52 / 48 MiB (24.00%) | 13 |
| `app` | 4.42% | 3.96% | 22.04 MiB | 22.04 / 192 MiB (11.48%) | 2 |
| `postgres` | 2.78% | 0.49% | 33.84 MiB | 33.84 / 256 MiB (13.22%) | 9 |
| `redis` | 1.93% | 0.15% | 7.012 MiB | 7.012 / 96 MiB (7.30%) | 6 |

- **RAM:** sample 2 total ≈ `74.4 MiB` across four containers against configured limits totaling `592 MiB` (sample 1 memory: `11.54`, `21.97`, `33.81`, `6.699 MiB`).
- **CPU:** sample 2 total ≈ `4.60%` of a CPU; sample 1 shows health-check/build-related activity. Limits total `1.50` CPUs.
- **Disk:** `docker system df` before cleanup reported `Images` 5 local records / 4 active, `877.7 MB` total (`341.4 kB` reclaimable); `Local Volumes` 2 active, `65.7 MB`; `Build Cache` `44.86 MB`. The derived build cache was pruned (`Build Cache` `0 B` afterward; images and volumes unchanged). Inside the running stack, PostgreSQL data was `62.8 MiB` (`du -sh /var/lib/postgresql/18/docker`) and Redis data was `20.0 KiB` (`du -sh /data`) after verification-marker cleanup. Stopped stack containers remain as stack state (`docker system df` after stop: containers 4, `131.1 kB`; volumes 2, `66 MB`). Image layer records: Nginx `102 MB`, PostgreSQL `449 MB`, Redis `183 MB`, PHP base `151 MB`, derived PHP `156 MB`.

## Secrets and security notes

- `stack.sh init/start/restart` generates 48-character hex secrets using `openssl rand` or `/dev/urandom`, refuses to write before validating that every target secret path is Git-ignored, creates the secret directory as `0700`, writes each generated file as `0444`, and only prints paths, never values. `redis.conf` is generated from the reviewed `infra/redis/redis.conf` plus `requirepass` in the ignored directory. The `0700` directory protects host access; `0444` file modes keep Compose file-secret bind mounts readable by the non-root Redis user and PHP-FPM workers on native Linux.
- PostgreSQL gets `POSTGRES_PASSWORD_FILE`; the app reads password files at runtime; Redis runs with `requirepass`. No secret value is placed in Compose environment variables, health-check commands, image layers, or tracked files. The verification scan checks secret values against configs, source files, inspect/network JSON, and container environments.
- Nginx disables server tokens; PHP disables `expose_php`; unauthenticated Redis is rejected; PostgreSQL/Redis have no host port and no route outside the internal backend network; Redis runs as non-root user `redis`.
- **Caveats:** local secrets, volumes, and `infra/secrets/test` are ignored local runtime state, not committed. Verification on this Windows Docker Desktop host confirms files are `0444` and readable inside Linux containers by the non-root Redis user and `www-data`; Docker Desktop reports an emulated directory mode `755` rather than Linux `0700`. The script includes a Linux-only host-mode assertion (`0700` directory, `0444` files), but native Linux execution was not available in this environment. The derived PHP image build fetches Alpine packages and PECL source at build time; base digests are pinned but immutable reproducible image publication remains P0-11. No production security certification is claimed.

## Cleanup and current local state

- Verification stack containers are **stopped** (`Exited (0)`), not removed; the two named volumes `zeenet-test_postgres_data` and `zeenet-test_redis_data` are retained.
- Temporary verification table/key removed and verified absent; temporary `/tmp` verification directories and local config/log temp artifacts removed.
- `dev` and `staging` generated secret directories (from earlier local validation) were removed; only `infra/secrets/test` (ignored, required for retained verification-profile PostgreSQL authentication) remains. It contains generated local secrets and is not tracked.
- Docker build cache was pruned (`0 B`); the four runtime images plus shared digest-pinned PHP base layer remain available for reruns. No persistent volume was deleted and no `docker compose down -v` was run.
- Other profile images/containers/volumes: none created; `dev` and `staging` remain config-only definitions.

## P0-04 verification checklist

| Step | Check | Result | Evidence |
|---:|---|---|---|
| 1 | Single minimal Compose stack for Nginx, PHP-FPM, PostgreSQL, Redis | **Verified** | `infra/compose.yaml`; config matrix services=4 |
| 2 | Dev/test/staging profile design with minimal duplication | **Verified** | `infra/env/*.env`; `config_profiles=PASS ... separate_secret_dirs=3`; only `test` started |
| 3 | Compatible pinned versions/digests | **Verified** | Three external images tag+digest; PHP base digest and PECL `redis-6.3.0`; runtime versions above |
| 4 | Private network and no public PostgreSQL/Redis port | **Verified** | `backend` internal; runtime inspect no port bindings for app/postgres/redis; Nginx loopback-only in test |
| 5 | Health checks and startup order | **Verified** | All four health checks; `depends_on` service_healthy chain; wait logs show PostgreSQL/Redis → app → Nginx healthy |
| 6 | Persistent named volumes | **Verified** | `postgres_data` and `redis_data`; markers survive stop/start and restart; volumes retained after final stop |
| 7 | Secrets outside Git | **Verified** | Ignored `infra/secrets/`; file-based secrets in `0700` directory / `0444` files; non-root Redis and PHP worker reads pass; scan reports `secrets_in_env=0 secret_leaks=0`; no values in report |
| 8 | RAM/CPU limits and log rotation | **Verified** | Runtime inspect limits and `json-file 10m x3`; resource snapshot recorded |
| 9 | Portable start/stop/status/restart commands | **Verified** | `./infra/stack.sh` commands exercised by `verify.sh` and manual stop/status; LF/executable attributes committed |
| 10 | Actual CPU/RAM/disk usage recorded | **Verified** | Resource snapshot table and disk measurements above |
| 11 | Cleanup without deleting persistent volumes | **Verified** | Verification markers removed; temp artifacts/build cache cleaned; stopped stack; named verification-profile volumes preserved |
| 12 | Public-safe repository | **Verified** | Refined docs only; no secrets, personal paths, raw archive copies, commercial values, or real data; secret scan PASS |
| 13 | Independent review and acceptance | **Passed** | Round 1 FAIL on native Linux secret-file readability plus non-blocking observations; fixes applied; round 2 PASS with no blocking defects; receipt in [`plan-status.json`](plan-status.json) |
| 14 | Commit and push on `main` | **Done at close** | Scoped P0-04 commit/push on `main` with this report after acceptance; post-push checks verify `HEAD = origin/main` and a clean worktree; no P0-05/product changes |

## Explicitly not done and non-claims

- No Laravel installation, Composer project, application code, migrations, Horizon/worker, scheduler, SMS engine, UI template seeding, or product feature.
- No P0-05 work (repository access policy, MFA, writer lease, second-member/viewer test) or later P0 rows.
- No staging, VPS, TLS, DNS/firewall provisioning, or real multi-device deployment. `staging` is only a Compose config definition; `0.0.0.0:8080` is a placeholder ingress binding for later host gates.
- No immutable registry publication/CI pipeline, image signing, vulnerability scanning, backup/restore rehearsal, observability stack, or production runbook; these remain P0-09/P0-11/P10/P11 gates.
- No load/capacity benchmark or RPO/RTO claim; resource numbers are one local Docker Desktop snapshot only. No production/security certification claim.
- No real data, provider/SMS/payment call, commercial values, raw archive content, secrets, or personal paths in Git. D6, D7 Graphify, UI-BASE-01, host/VPS, and second-device gates remain open; the earlier private-before-P4 transition is superseded by ADR-0003.

## Independent review and acceptance evidence

- **Current status:** **Accepted** on 2026-12-18 after independent review PASS. Acceptance covers P0-04 minimal Docker Compose infrastructure only and authorizes no P0-05, product code, or P1 work. P0-04 is recorded as `accepted` with its receipt in [`plan-status.json`](plan-status.json); current plan counts in `plan-status.json` are `118` total / `8` accepted / `110` pending after the later P0-10/P0-11/P0-17/P1-01 acceptances (at P0-04 acceptance they were `4` accepted / `114` pending).
- **Independent review — round 1:** verdict **FAIL**. Blocking defect: generated secret files were `0600` under a `0700` directory; because Compose file secrets are read-only host bind mounts preserving host UID/mode on native Linux, non-root Redis and PHP-FPM `www-data` processes could not read them (masked by Windows Docker Desktop emulation). Non-blocking observations: checklist commit row pre-marked done, exact time-sensitive Docker VM memory bytes, ignore-path validation after directory mode change, broad stopped-endpoint exception, and `.gitignore` unignoring all `infra/env/*.env`.
- **Fixes applied:** secret directory is validated as ignored before creation/changes, created `0700`, and generated files are `0444` so non-root Linux container users can read them while the host directory protects access; added container-side non-root read checks and a Linux-only `0700`/`0444` mode assertion; ambient `ZN_*` shell values are cleared when invoking Compose; `.gitignore` now unignores only the three reviewed profiles; stopped-endpoint check distinguishes connection failure from HTTP responses; report memory value is a time-sensitive range and commit row reflected pending status; verification script renamed `infra/verify.sh` and documentation wording clarified for the real product infrastructure. Full verification rerun passed and the stack was stopped with volumes preserved.
- **Independent review — round 2:** verdict **PASS**, no blocking defects. The reviewer confirmed the Linux secret-readability fix, ignore-before-chmod ordering, container-side non-root read checks and Linux-only mode assertions, ambient `ZN_*` isolation, narrowed `.gitignore`, accurate report wording/counts/links, staged modes and CRLF checks, config matrix, stopped-container/volume/build-cache state, public-safety scan, and no P0-05/product/agent/Graphify/template work. Non-blocking observations noted: ambient `COMPOSE_PROJECT_NAME` retains standard Compose precedence, config step does not explicitly assert absent `dev`/`staging` secret directories (reviewer independently confirmed they remain absent), and README wording could mirror the report caveat more closely. None blocks acceptance.
- **Acceptance record and caveats:** P0-04 receipt is recorded in [`plan-status.json`](plan-status.json), including both review rounds, the defect, and fixes; report/count updates were validated after acceptance (`4` accepted / `114` pending). Native Linux host execution was not available; Linux portability is addressed by `0700`/`0444` generation, Linux-only mode assertions in `verify.sh`, and Docker Desktop container-side non-root read verification. The reviewer did not mutate runtime state under its read-only constraint; stopped containers, volumes, images, and build-cache state were independently inspected. D6, D7 Graphify, UI-BASE-01, host/VPS, and second-device gates remain open; the earlier private-before-P4 transition is superseded by ADR-0003.
