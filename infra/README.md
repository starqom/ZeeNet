# ZeeNet V5 — P0-04 Infrastructure Baseline

This directory is the minimal Docker Compose baseline for the P0-04 environment row. It runs Nginx, PHP-FPM, PostgreSQL, and Redis on one private data network. It is the primary local Docker development baseline under the owner's 2026-12-19 sequencing decision ([ADR-0002](../docs/02-architecture/adr-0002-local-docker-development-first.md)); real VPS deployment testing is deferred to pre-official-release. The panel overlays below add the Laravel application.

## What is pinned

| Service | Image | Role |
|---|---|---|
| `nginx` | `nginx:1.30.9-alpine@sha256:83cc137be6094da4a311e2882a048eb15d463ff06250f4c05dd611d27468bdce` | Public HTTP ingress; serves the `/healthz` liveness response and proxies the smoke page to PHP-FPM |
| `app` | Built from `php:8.5.14-fpm-alpine@sha256:4507451ecf88b13d3b00819654ed6e76e296253f618a8d84404761dcf8385a63` | PHP-FPM 8.5.14 with pinned `pdo_pgsql` and PECL `redis-6.3.0` extensions; local tag `zeenet/php-fpm:8.5.14-p0.4` |
| `postgres` | `postgres:18.7-alpine@sha256:8b91ad9fee480dd9c050dd82285299bd6922db2a7cf19afb00fdb936ec561ce5` | Authoritative data service; PostgreSQL 18.7 |
| `redis` | `redis:8.12.2-alpine@sha256:7c001f908c1ff6b7cb87fabf75dce17abea4de0f4a4a1e26d94a43a7c2a4ddb2` | Non-authoritative cache/queue baseline; runs directly as the non-root `redis` user without bundled modules |

The PHP runtime is built locally because the official PHP image does not include the PostgreSQL and Redis extensions. Its base image is digest-pinned; immutable registry publication and CI image digests belong to the later P0-11 release pipeline. No floating tags are used for the three external service images.

## Environments and ports

There is one `compose.yaml` and three small non-secret profiles under `env/`:

| Profile | Project | Host bind | Purpose |
|---|---|---|---|
| `dev` | `zeenet-dev` | `127.0.0.1:8282` | Local development |
| `test` | `zeenet-test` | `127.0.0.1:18080` | Deterministic verification |
| `staging` | `zeenet-staging` | `0.0.0.0:18282` | Staging definition only; not deployed in P0-04 |

Only Nginx publishes a host port. PostgreSQL and Redis have no `ports` entries and are attached only to the internal `backend` network. The app is on `edge` and `backend`; Nginx is only on `edge`. Named volumes are project-scoped, so each environment keeps independent PostgreSQL and Redis data. Staging TLS termination and real host provisioning are deferred to the pre-official-release VPS stage and do not block local development or `P0-LDG-01`.

## Secrets

Secrets are generated outside Git by the lifecycle script and stored in `infra/secrets/<profile>/` (ignored by `.gitignore`). They are not committed, printed, or placed in environment variables:

- `postgres_password` is mounted into PostgreSQL and the app at `/run/secrets/postgres_password`.
- `redis_password` is mounted into Redis and the app at `/run/secrets/redis_password`.
- `redis.conf` is generated from the reviewed `redis/redis.conf` plus `requirepass` and mounted read-only at `/run/secrets/redis.conf`.

`stack.sh init` refuses to write secrets if any target path is not Git-ignored, checking before it creates or changes the directory. The secret directory is `0700` and generated files are `0444`: the directory protects them on the host, while read-only file modes keep Compose file-secret bind mounts readable by the non-root Redis user and PHP-FPM workers on native Linux. Do not commit, copy, or print these files. Each environment profile has its own secret directory. Only `init`, `start`, and `restart` create or refresh secret files; `config`, `status`, and `stop` do not modify them. Keep a profile's secret directory while keeping its named volumes: PostgreSQL initializes its password from the secret on first volume creation, so later regeneration would not match the retained database.

Generated local secrets and named volumes for the plan-defined verification profile belong to `test`; no `dev` or `staging` stack is started in P0-04, and profile validation does not generate their secret files.

## Commands

Use Git Bash on Windows (not the WSL `bash.exe` unless Docker Desktop WSL integration is enabled) or Bash on Linux. Run from anywhere:

```bash
./infra/stack.sh --env test init
./infra/stack.sh --env test config --quiet
./infra/stack.sh --env test start
./infra/stack.sh --env test status
./infra/stack.sh --env test restart
./infra/stack.sh --env test stop
```

`start` builds the PHP image if it is absent, starts the stack detached, and waits for all health checks. `stop` stops containers without removing containers, networks, images, or named volumes. `restart` is a deterministic stop followed by start with health checks. The default environment is `dev`.

## Resource and log controls

| Service | CPU limit | Memory limit |
|---|---:|---:|
| `nginx` | 0.25 | 48 MiB |
| `app` | 0.50 | 192 MiB |
| `postgres` | 0.50 | 256 MiB |
| `redis` | 0.25 | 96 MiB |

Each service uses Docker's `json-file` log driver with `max-size: 10m` and `max-file: 3`. PostgreSQL is tuned for this small baseline with `shared_buffers=64MB` and `max_connections=50`; Redis uses AOF persistence (`appendfsync everysec`) and `maxmemory 64mb` with `noeviction`.

## Health and startup order

- PostgreSQL: `pg_isready`.
- Redis: authenticated `PING`.
- App: PHP CLI health check verifies PHP-FPM is listening, authenticates to PostgreSQL with the mounted secret, and authenticates to Redis with its mounted secret.
- Nginx: fetches `/healthz`.

Compose starts PostgreSQL and Redis first, waits for their health checks, then starts the app, and finally starts Nginx after the app is healthy.

## Deterministic verification

`./infra/verify.sh` checks all three resolved profiles without generating `dev`/`staging` secrets, starts only the `test` profile, and verifies:

1. Runtime networks, limits, log rotation, loopback-only port binding, no secret values in rendered configs, source files, or container environments, and secret readability as the non-root Redis user and the PHP-FPM `www-data` worker.
2. Nginx → PHP-FPM → PostgreSQL + Redis over HTTP, hardened response headers, and a 404 fallback.
3. Direct PostgreSQL and authenticated Redis queries, tuning values, and rejection of unauthenticated Redis `PING`.
4. Data survives `stop`/`start`.
5. Data survives `restart`.
6. Temporary verification marker rows are removed and verified absent.
7. Named volumes remain after the final stop.

It does not remove named volumes or use `docker compose down -v`. It requires Bash, Docker Compose, and Python 3 (already part of the P0 tooling baseline). On native Linux it also asserts `0700` on the secret directory and `0444` on each generated secret file. The ignored `infra/secrets/test` files are retained with the named volumes so a later verification run can still authenticate to the retained PostgreSQL cluster.

## Local backup, Redis protection, and version/rollback helpers (P0-14/P0-16 local subset)

The `test` profile has a separate local helper for synthetic-data checks. It accepts only the local `test` profile, never contacts GitHub/registry/VPS, never removes named volumes, and never prints secret values:

```bash
./infra/stack.sh --env test start
./tools/zn_recovery.sh status
./tools/zn_recovery.sh redis-check
./tools/zn_recovery.sh redis-backup --output .zeenet/local/recovery/redis-snapshot.rdb
./tools/zn_recovery.sh pg-backup --database zn_p014_synthetic --output .zeenet/local/recovery/postgres-synthetic.dump
./tools/zn_recovery.sh pg-restore --database zn_p014_synthetic --confirm-database zn_p014_synthetic --input .zeenet/local/recovery/postgres-synthetic.dump
./tools/zn_recovery.sh deploy --image zeenet/php-fpm:8.5.14-p0.11-40eb10b9d67d
./tools/zn_recovery.sh rollback --image zeenet/php-fpm:8.5.14-p0.4
./tools/verify_p0_14_16.sh
```

`pg-backup` writes a custom-format archive and `pg-restore` requires an explicit matching `--confirm-database`, validates the archive header/digest, and refuses to drop existing objects automatically. `redis-check` verifies AOF (`appendonly yes`, `appendfsync everysec`), `noeviction`, disabled automatic RDB save, authentication, and the reviewed memory limit; `redis-backup` requests a manual snapshot and copies it to an ignored private local file. The verifier additionally restores the snapshot into an isolated temporary Redis container and proves PostgreSQL/Redis synthetic data survive a stack restart.

`deploy` and `rollback` switch only the local `app` image through a temporary Compose override, require the test stack to be healthy, record state under ignored `.zeenet/local/recovery/`, and poll real container health plus the loopback health page. A failed deploy automatically restores the previous healthy image; rollback refuses missing/unhealthy targets and restores the current healthy image on failure. Synthetic database/Redis data are checked before and after each version change, and the verification removes its temporary database/keys/state and stops the stack while preserving named volumes.

## Non-claims

This is a P0-04 infrastructure baseline, not a Laravel installation, deployment, production stack, capacity result, or security certification. The P0-14/P0-16 helper exercises local test-profile synthetic backup/restore, Redis protection, restart persistence, and image rollback only; it is not a real VPS restore, off-host encrypted backup, failed-install test, or production rollback. Staging/VPS deployment, TLS, CI image publication, off-host backup/restore, observability, and the full Laravel application remain later rows and gates; VPS/second-device work is deferred by the owner sequencing decision and does not block local development or `P0-LDG-01`.

## Local diagnostics

After running `./infra/stack.sh --env dev start`, open [service status](http://localhost:8282/status) or [versioned health](http://localhost:8282/api/v1/health). Both perform live dependency checks and return 503 on failure. The revision identifies HEAD when the stack was started. A modified suffix marks tracked infrastructure edits at startup. Restart after changing the revision. These are P0 diagnostics only.
## Local Laravel panel

Use Git Bash from the repository root with Docker Desktop running. Panel profiles build and validate `vendor` inside Docker from the committed `composer.json`/`composer.lock` via `infra/panel/Dockerfile` (pinned Composer image, plugins and scripts disabled); `infra/install-php.sh` remains the separate legacy local helper for non-panel P0 workflows. The panel image's PHP-FPM launcher checks the Redis and PostgreSQL extensions. The committed lock excludes optional package author email fields.

For development only, run `bash infra/panel.sh dev start` on http://localhost:8282. The P0 stack and panel share the dev project. Use the panel launcher to keep Laravel enabled. Panel profiles use the versioned immutable image built from `infra/panel/Dockerfile` and pinned by `release/panel.lock.json`; `bash infra/panel.sh <profile> build|verify-image|update|recreate|rollback|status|stop` manages it while preserving data services and named volumes (live mutations require `--allow-live` and owner approval). Use `bash infra/panel.sh dev stop` to stop without dropping volumes. Secrets are created under the ignored profile directory; never commit that directory. The development launcher runs outstanding migrations.

Run `bash infra/panel.sh test start` before `bash infra/panel.sh test test`. The latter runs PHPUnit. Run `python -B tools/verify_p1_api.py` against this isolated instance to exercise real service interruptions. This temporarily stops each test dependency, restores it, restarts PHP and Nginx and verifies readiness and the startup revision. Keep test data synthetic. Run `bash infra/panel.sh test stop` when done.

Laravel provides GET /api/v1/health for liveness, /api/v1/ready for PostgreSQL and Redis and /api/v1/version for the startup revision. The P0 status page remains at /status. A dirty checkout appends -modified at startup.

## Single-host application

Run the locked web build with `pnpm build` inside web, then `bash infra/panel.sh live start` from the repository root. Only one of live and dev can own the loopback port 8282 at a time. Stop the previous profile first. Live runs the built web bundle directly through Nginx with APP_ENV=production and separate volumes. Use http://localhost:8282 on the host. This deployment is restricted to loopback. External deployment still requires TLS and a reviewed host configuration.

On first use, copy the one-time key from the private file infra/secrets/live/setup_key into the local setup page. Supply the owner's mobile and a unique password. Enter the provider token, sender, numeric pattern ID and exact variable name. The optional ignored otp_defaults file may prefill only non-secret fields. Secure the secrets directory and retain a protected backup of the application key. Never put the key or provider token in a ticket, chat, source file or screenshot.

The owner logs in with mobile, password and the SMS code. Open the login SMS settings from the owner dashboard to change the configuration. An empty replacement token preserves the current token. The credit probe validates access, but successful pattern delivery requires a real login. Do not retry an uncertain provider submission automatically.

## P2-04 outbox worker and scheduler

`infra/compose.panel.yaml` adds two `outbox`-profile services using the same versioned immutable panel image `${ZN_PANEL_IMAGE}` built from `infra/panel/Dockerfile` (production `app` target, pinned by `release/panel.lock.json`; distinct from the P0-11 release-lock version `8.5.14-p0.11` in `release/runtime.lock.json`; see [the P2-04 review](../docs/07-plan/p2-04-outbox-review.md)):

- `worker`: `php artisan outbox:work --max-jobs=100 --lease=60`, limit 0.25 CPU / 128 MiB.
- `scheduler`: `php artisan outbox:schedule --loop --lease=30`, limit 0.10 CPU / 64 MiB.

Both run as non-root `www-data` after the entrypoint's per-container runtime cache bootstrap, with read-only rootfs, `cap_drop: [ALL]` plus the ownership/identity capabilities needed by the entrypoint, `no-new-privileges`, backend network only, tmpfs cache/storage, 30s stop grace period and rotated JSON logs; they wait for healthy PostgreSQL and Redis. `infra/panel.sh dev start` and `infra/panel.sh live start` add `--profile outbox` and start worker/scheduler after migrations; `status` and `stop` include the profile. The isolated `test` profile stays the four base services so `infra/verify.sh` and `panel.sh test test` remain isolated; `infra/verify.sh` is unchanged.

Configuration was validated with `docker compose ... --profile outbox config` for `test` and `dev`; `worker`/`scheduler`/`collector` containers were not started in the running dev/live/test stacks during this round (Compose config only). Artisan commands and queues were exercised by the isolated PHPUnit suite, and the performance candidate validated the test stack's `app` container. The runtime lacks `ext-pcntl`, so no Horizon supervisor or signal-driven shutdown exists; graceful degradation is bounded `--max-jobs`, the `outbox:stop` cache flag, Compose `stop_grace_period`, lease expiry and scheduler recovery. Horizon is not installed (`composer.lock` references `laravel/horizon` only as a `laravel/framework` conflict constraint) and `config/horizon.php` is not present; adding it later requires an approved image with `ext-pcntl`, dependency/lock review and new outage tests.

Rollback: for the panel image lifecycle use `bash infra/panel.sh <profile> rollback` (add `--allow-live` for live after owner approval), which verifies the recorded previous image/tag ID, force-recreates `app` and `nginx` from the same Compose spec, keeps PostgreSQL/Redis containers and named volumes untouched, and restores the active image if the rollback health checks fail. For the earlier P2-04 outbox change specifically, stop the profile services (`infra/panel.sh dev|live stop` or stop worker/scheduler), keep the `outbox` profile from starting on an older image if reverting to pre-P2-04 files, preserve named volumes, and leave additive tables inert; never `docker compose down -v`. Explicit schema rollback requires drained/backed-up state: take a backup, verify there are no pending/leased rows, explicitly acknowledge/handle terminal `reconciling` (durable UNKNOWN) and `quarantined` rows, then run migration `down()` in reverse order (000008, 000007, 000006, 000005) or restore from the pre-change backup; dropping tables destroys queued events and durable UNKNOWN/quarantined records. Full details (including the Horizon prerequisite gap, quarantine state, PostgreSQL clock and Contracts ports) are in [the P2-04 review](../docs/07-plan/p2-04-outbox-review.md).
