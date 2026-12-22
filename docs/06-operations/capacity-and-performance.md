# Capacity and Performance

## Purpose, status, and non-claims

This document is the canonical capacity, load-testing, queue admission, recovery, and cost-measurement framework for ZeeNet V5. It is a target/test design, not a production capacity claim. A bounded local warm-path performance investigation was run on 2026-12-22 (recorded below); no full load test, VPS measurement, or cost result has been produced.

**Primary sources:** `owner-decisions/docs_addendum/Capacity_FA.md`, `v5-kit/REBUILD_FA.md`, `rc11-final/01_ZeeNet_Infrastructure_and_VibeCoding_FA.md` (generic engineering/quality inputs; Django/Passenger runtime is historical).

**Key limits:**

- `2,000,000` input requests/second is a distributed **design-lab target** from `Capacity_FA.md` until the real load mix and an independent test confirm it. It is not a promise for a single VPS, a production SLO, or an SMS sending rate.
- One campaign with `30,000` recipients is one API request plus up to `30,000` potential delivery tasks. HTTP request rate, SMS/s, and DLR/s are separate metrics and must be reported separately.
- No fabricated numbers or capacity promises. Any figure in a report must be reproducible in an environment with identical hardware, dataset, workload, version, and duration.
- Synthetic data only until separate written authorization. No live provider sends/payment or real customer data in capacity tests.
- VPS/host-dependent tests (LB-A01..A06 at real topology) are deferred to pre-official-release until a real host is available (G-04); they do not block local development or `P0-LDG-01`, and no simulation result may be presented as host evidence.

## Legacy shared-host section: retained constraints only

The early Passenger/shared-host section of `Capacity_FA.md` is **legacy** and superseded by the V5 Docker/VPS target (C-01). Only these constraints survive:

- Process-count math: allocatable memory after reserve divided by p95 RSS, rounded down, is an input to sizing, not a capacity guarantee.
- Total web/worker/admin/backup database connections must stay below the real account cap with an emergency reserve. Check actual host permissions/limits; never publish a database port or assume unlimited connections.
- Heavy load tests on shared hosting are forbidden. A small synthetic test requires host permission. Do not run shared-host capacity tests.
- Do not infer commercial capacity from the number of logged-in users, health-endpoint speed, or a single synthetic flow.

## V5 resource and quality budgets

Derive CPU, RAM, I/O, network, and disk budgets from the real host. Before running heavy tests, record the topology, resource limits, versions, dataset, and workload; do not change them mid-comparison.

- Bound container/worker counts, database connections, request size, timeouts, connection pools, retries with jitter, batch sizes, and export/report job sizes.
- Use cursor pagination for large lists and bounded batches for bulk work. No unbounded query/export/notification fan-out.
- Create PostgreSQL indexes from real queries, `EXPLAIN`, and query counts. Partition only after measured growth. Avoid N+1 queries and long-held locks. Never hold a DB transaction/lock open during network I/O.
- Cache entries have TTL, size/eviction policy, and scope-aware keys. Durable queue/work survives cache failure. Use separate or isolated Redis profiles/instances for cache and queue so eviction cannot delete queued jobs.
- Scale stateless app/worker processes first; then separate data services; add read replicas or partitions only after observing a real bottleneck. Delayed reports may read replicas only with visible lag; money/accepted-work decisions use authoritative PostgreSQL.
- k6/load-generator tooling and metrics run in a separate profile or environment, not as mandatory overhead on small dev/VPS targets. Minimal multi-stage images; bounded log rotation/retention; no PII in logs.
- Baseline every phase path (idle and load) and report: CPU-seconds per 1,000 successful operations, peak RSS MB, I/O bytes per operation, DB growth/transactions, p95/p99, queue lag, RPS, SMS/s, DLR/s, error rate, and cost. Compare only under identical conditions.

## Production capacity path (staged)

Apply these rules in order; each stage waits on an observed bottleneck from the previous stage.

### 1. Ingress boundary

- Validate TLS, request size/format, authentication, and ACL at the boundary before distributing to ready instances.
- The collective admission budget across all instances must never exceed the measured cap. Public rate limiting returns `429`; saturation occurring before money reservation/debit returns `503` with `Retry-After` where possible.
- The recovery threshold is below the stress-onset threshold. Readiness reflects real dependencies with bounded retry; do not route to saturated/unready instances.
- Public static assets are served/cached at the edge. Authentication and wallet checks run on the synchronous path where required for correctness.

### 2. Service layer

- First make the processor independent; then separate DB/web roles; then add stateless replicas with load balancing and connection draining.
- Sessions/files must tolerate instance replacement; no sticky in-memory state is required for correctness.
- Under partial failure, respond only on paths whose correctness and permission are provable. Degrade or reject safely rather than guessing.
- Every service exposes bounded health/readiness and protected metrics without leaking secrets/PII.

### 3. Durable data and transactions

- For each sensitive request, use an idempotency key bound to account/scope, operation, and canonical input hash. Same key + same input returns the committed result; same key + different input is rejected.
- Persist the idempotency record, business result, ledger/reservation effect, and outbox entry in one short PostgreSQL transaction. Return acceptance only after commit. No transaction/lock is open during an external network call.
- Delayed reports may read a replica, but lag must be visible to the reader/operator. Financial/accepted-work paths use the authoritative database.
- If sharding is ever proven necessary, keep a billing account and its related financial records in the same shard; stop old writes and reconcile balances before moving data.

### 4. Queue and delivery admission

- **Urgent lane:** OTP, API/inquiry, and financial operations must not wait for a one-minute cron or bulk backlog; reserve a guaranteed capacity share.
- **Deadline lane:** scheduled/time-sensitive work.
- **Bounded lane:** reports, archives, imports, low-priority exports. Bound it so it cannot starve urgent or deadline work.
- Normal queue follows approved registration/approval order and recipient snapshot order. Readiness/eligibility is not proof of sequential start. Do not start the next batch in the same group while an ordering conflict is unresolved; prove sequential start. `SKIP LOCKED` alone does not guarantee order.
- Queue leases/rate limits are per provider/account/line as contracted; no auto failover. Accepted work is never silently dropped under saturation/backpressure.

### 5. Failure and recovery

- Leases are short, validated using the DB server clock, with a monotonic ownership/fencing number and valid renewal. Only the current valid owner may change result state.
- Persist the attempt before the external provider call. An ambiguous timeout after call start is `UNKNOWN`; reconcile/inquire before retry. Lease expiry is **not** permission to resend.
- Provider failure pauses the route. Probe without sending to assess recovery. Automatic provider failover is forbidden.
- After DB recovery: first stop egress, invalidate prior processor generations, reconcile records/outbox/ledger, and quarantine unknown items before resuming sends.

## Test assumptions and planning math

These are planning calculations from `Capacity_FA.md`, not measured results:

- At `2,000,000` input req/s with average 1,000 bytes/decimal unit per request input: ~`2 GB/s` = `16 Gbit/s` = ~`7.2 TB/hour`, excluding responses and protocol overhead.
- At 50 ms mean HTTP residency: ~`100,000` concurrent requests.
- At 90% reads/10% writes with 80% cache hit: origin load ≈ `360,000` reads/s + `200,000` writes/s. Initial sample/capacity count is derived with `Q_capacity = ceil(origin_rate / (Q × U))`, then tested with one-zone loss and data limits. Replace assumptions with measured values before drawing conclusions.
- Profiling stages: synthetic 200, 1,000, 10,000, 30,000 recipients and 100,000 occurrences (metrics/planning only; campaign cap remains 30,000 deduped recipients; any occurrence test must respect C-04 or be treated as a capacity fixture, not campaign behavior). Inspect query plans, account-aware indexes/order, cursor pagination, N+1, table growth, autovacuum, lock waits, write volume, and replica lag.
- Distributed generator calibration must compare scheduled vs actually sent per 1-second interval so generator error is not reported as system capacity.
- Initial graded steps: 1%, 10%, 25%, 50%, 75%, 100% of the target, each with 5 minutes stabilization + 30 minutes steady state. Continue only if capacity, cost, deadline, and stop conditions are confirmed.
- Test scenarios include simulated dependencies, burst load, single-node/zone failure, queue drain, and recovery. Each run records version/revision, topology, load mix, data-size distribution, duration, resource/cost prices, and reconciliation of unique pending/succeeded/failed jobs.

## Stop conditions and safety

Stop the run immediately on the first:

- duplicate financial effect;
- cross-account/tenant data leak;
- lost accepted work or ambiguous duplicate send;
- resource limit/latency/error threshold rejection established before the run;
- budget/cost overrun;
- any rejected hard limit or correctness invariant.

Record the cause, affected scope, evidence, and corrective version before resuming. Stop conditions are not waived by averages, retries, or a lower score.

## Evidence requirements LB-A01..LB-A06

Each load/reliability experiment produces a reproducible report in the same environment and records version ID, topology, load mix, data-size distribution, duration, resource price inputs, and reconciliation of unique pending/succeeded/failed jobs:

| ID | Required experiment and evidence |
|---|---|
| LB-A01 | Simultaneous synthetic load from 30,000 recipients across OTP/API/poll/refund/export paths: report input/accepted/completed/rejected/error rates, p95/p99 per path, CPU, RSS, I/O, DB connections, lock waits |
| LB-A02 | Cron overlap + crashes before/after a simulated provider call: zero duplicate financial effects, zero ambiguous resend; prove attempt/UNKNOWN handling |
| LB-A03 | Saturation, low-priority reduction, and recovery: preserve IDs of all accepted work and order, report per-queue share, oldest job age, recovery time |
| LB-A04 | Line revocation + emergency stop under load: stop unsent work, record in-flight status, preserve lawful inquiry/settlement and history |
| LB-A05 | Multiple processors + instance exit: prove shared capacity cap, safe ownership handoff/fencing, no automatic provider change |
| LB-A06 | Concurrent connection cap with backup running: preserve emergency reserve, controlled exit, independent recovery, reconcile results |

Success requires a reproducible report in the same environment, not a single screenshot or unverified chart. Host unavailable → record as deferred to pre-official-release (G-04), not passed; it does not block local development or `P0-LDG-01`.

## Cost model and reporting

- **Cost per period** = sum of actual-rate costs for load samples/generators, load balancers, databases, read replicas, storage/backups, data transfer, monitoring, and any other hosting/ops components used during the period.
- **Cost per million successful operations** = period cost × `1,000,000` / completed successful operations in the group; no unit cost is reported when completed operations = 0.
- Report reject rate, admission cost, and cost per recipient separately so rejected/aborted work is not hidden in an average.
- Costs are derived from actual provider/hosting prices at test time; public docs do not publish archive-only commercial rates. Keep exact price inputs in secured config/evidence, and publish only public-safe aggregate results if approved.

## 2026-12-22 ZN-R1 local warm-path performance investigation

**Status:** bounded single-request local investigation only; not a VPS measurement, concurrent load test, cost result, P2-05 completion, performance acceptance of a plan row, or deployment. This is the owner-authorized pre-P2-05 performance documentation round continuing the ZN-R1 owner authorization; it is separate from the prior published ZN-R1 panel/test round at `11cf6a6`. The live stack was not modified. Temporary probe containers and Nginx/PHP probe files were removed and the isolated test stack runtime was restored before publication. The plan ledger was not changed.

### Environment and method

- **Host:** Windows 11 Pro build 26200, Intel i5-12400F (6 cores / 12 threads), 32 GiB RAM, Docker Desktop 29.6.1 Linux containers. Unrelated host processes (`sp26-cod.exe`, `MsMpEng`) kept host CPU load roughly 65-83% during the runs. Absolute timings were noisy and sometimes bimodal; comparisons are same-host evidence for the root cause and candidate direction, not a production SLO.
- **Stack:** isolated test stack on `127.0.0.1:18080` with PHP 8.5.14, Laravel 13.48.0, PostgreSQL 18.7, Redis 8.12.2, Nginx 1.30.9, and app limits `0.5` CPU / `192 MiB`. The baseline app mounted `app`, `config`, `routes`, `vendor`, `bootstrap`, `database`, `public`, `tests`, `artisan`, `composer.json`, and `phpunit.xml` from the Windows host; `bootstrap/cache` was tmpfs and `storage` a named volume.
- **Candidate isolation:** the same application source was copied into a temporary Linux container writable layer (an approximation, not a built overlay image) and connected to the existing isolated test PostgreSQL and Redis; it was exposed through a temporary test-only Nginx container on `127.0.0.1:18081`. No host `vendor/` or live container files were edited.
- **Measurement:** separate HTTP connections, one warm-up request, and `n` sequential samples per endpoint. Baseline API rows used `n=12` (`/healthz` used `n=30`); OPcache/config-cache intervention rows used `n=20`; intermediate container-FS rows used `n=30`; the final candidate used `n=50`. Results are mean / median / P95 in milliseconds. CPU, memory, and block-I/O are collected from the app container cgroup v2 (`cpu.stat`, `memory.peak`, `io.stat`) per endpoint batch. `/healthz` is served directly by Nginx, so its app-container CPU figure (~0.7-1.4 ms/request) is near-idle sampling/`docker exec` noise, not PHP/Nginx serving cost; only API endpoint CPU rows represent app-container request work. Scripts and JSON evidence remain ignored under `.zeenet/local/perf/results/` (not committed), including `baseline.json`, `optcache_no_timestamp.json`, `laravel_config_route_cache.json`, `container_fs_baseline.json`, `container_fs_production_optimized_autoload_prod_opcache_50.json`, `breakdown_and_opcache.json`, `io_probe_bind_mount.txt`, `io_probe_container_fs.txt`, and `component_bench_candidate.txt`. Because those artifacts are ignored, the exact harness is not rerunnable from the repository alone; PERF-04 tracks promoting a sanitized harness for reproducible regression checks.
- **Target:** the owner requested a warm `/api/v1/health` target below `200 ms`. Timeouts were not increased. Requirements/secret values were not read or recorded; only synthetic local test data and public-safe counters/timings were collected.

### Baseline versus candidate

Final candidate = container filesystem (no Windows bind mount), Laravel config and route caches, optimized Composer autoloader (6,106-class classmap), and production OPcache settings (`validate_timestamps=0`, `memory_consumption=64`, `interned_strings_buffer=16`, `max_accelerated_files=10000`).

| Endpoint | Baseline mean / median / P95 (ms) | Baseline CPU ms/req | Candidate mean / median / P95 (ms) | Candidate CPU ms/req |
|---|---:|---:|---:|---:|
| `/healthz` (Nginx static) | 2.28 / 1.57 / 3.72 | 1.39 | 3.21 / 2.06 / 9.99 | 0.69 |
| `/api/v1/health` | 1821.43 / 2009.14 / 2529.10 | 206.43 | 7.17 / 6.12 / 16.08 | 4.57 |
| `/api/v1/version` | 2271.70 / 2190.41 / 4096.39 | 228.75 | 7.21 / 5.82 / 21.24 | 4.07 |
| `/api/v1/ready` | 2225.64 / 2438.92 / 2937.51 | 235.88 | 20.42 / 17.11 / 36.16 | 11.10 |
| `/api/v1/csrf` | 1745.69 / 1518.79 / 2885.15 | 198.77 | 9.54 / 8.40 / 21.49 | 5.72 |
| `/api/v1/session` | 2074.33 / 2319.07 / 2951.97 | 223.70 | 9.57 / 7.92 / 23.08 | 5.44 |

- **Target result:** baseline **FAIL** (warm health median ~2.01 s, P95 ~2.53 s); experimental candidate **PASS** in this local measurement (health median 6.12 ms, P95 16.08 ms; every tested endpoint P95 <= 36.16 ms). Because the baseline API rows used `n=12` and the candidate used `n=50` on a host under 65-83% unrelated CPU load, P95 values are approximate/directional rather than precise SLO measurements. The candidate is not deployed and does not accept any plan row; P2-05 was not started.
- **Resource use:** baseline health consumed 54.38 ms user + 152.05 ms system CPU per request; candidate health consumed 3.78 ms user + 0.79 ms system CPU, showing that syscall/filesystem overhead dominated. Observed app cgroup peak memory was 54.22-55.05 MiB for baseline batches and 34.01-35.98 MiB for the final candidate container (container peak includes PHP-FPM processes; the candidate container was fresh, so this is not a per-request allocation claim). Cgroup `io.stat` block-I/O deltas were `0` bytes for every batch because Windows bind-mount metadata latency is not accounted as container block I/O; liveness/readiness/version payloads were tiny (3-79 bytes), while CSRF/session responses additionally carry cookies/JSON. Zero cgroup block-I/O therefore does **not** mean no filesystem I/O occurred and is not a valid I/O-per-operation metric; host filesystem latency showed up as CPU system time and wall time instead. CPU-quota throttling events were observed under the `0.5` CPU limit (0-2 per baseline batch, 0-9 per candidate batch) but did not prevent the candidate median/P95 target; this was single-request concurrency, not a concurrent-load capacity test.

### Component disaggregation

- **Nginx / PHP-FPM floor:** `/healthz` median 1.57-2.06 ms; minimal FPM probe median 1.9-2.2 ms (mean 4.4-4.6 ms with host noise). Nginx and PHP-FPM are not the ~1.8-2.5 s cause.
- **Laravel bootstrap stages (baseline bind mount, last of five runs; broad internal total 2016.51 ms):** autoload 79.44 ms, app require 199.24 ms, kernel make 156.93 ms, `LoadEnvironmentVariables` 73.34 ms, `LoadConfiguration` 245.77 ms, `HandleExceptions` 2.84 ms, `RegisterFacades` 17.78 ms, `RegisterProviders` 372.38 ms, `BootProviders` 513.97 ms, bootstrap total 1226.15 ms (kernel bootstrappers), request handle 354.75 ms. Broad `internal total` = autoload/require/kernel-make (435.61 ms) + bootstrap total (1226.15 ms) + handle (354.75 ms). These stage-profile runs (2016.51-5676.72 ms) were separate from the endpoint baseline table row and scaled with host filesystem contention. The per-request `glob(app/Modules/*/Migrations, GLOB_ONLYDIR)` in `AppServiceProvider::boot()` alone measured ~10.96 ms on the bind mount; it is small beside BootProviders (~514 ms) but avoidable (for example console-only registration).
- **Same breakdown on candidate container filesystem:** internal total 2.18-6.32 ms across five runs (last run: autoload 0.21, app require 0.17, kernel make 0.13, providers register 0.38, providers boot 0.74, bootstrap total 1.38, handle 1.10, internal total 2.98 ms; wall time 6.03 ms including Nginx/FPM/network).
- **Filesystem primitive probe:** same probe in bind-mount versus container-filesystem containers: `is_file`/`file_exists` mean ~0.99-1.05 ms vs ~0.001 ms; `realpath` 1.51 ms vs 0.003 ms; `glob(app/Modules/*/Migrations, GLOB_ONLYDIR)` 10.96 ms vs 0.02 ms; `file_get_contents(Application.php)` 12.39 ms vs 0.025 ms; loading 100 classes took ~1.7-2.0 s vs 0.44-0.47 ms. This is a penalty of up to several thousand-fold (for example ~3,800x on the 100-class probe; the probe script retained its original label strings when run in the container-FS copy) and explains the high system CPU and inflated every Laravel bootstrap stage.
- **OPcache:** baseline FPM statistics showed OPcache enabled with 483 cached scripts / 922 keys (max 7,963), ~97% hit rate, and ~23.1 of 32 MiB used; it was neither full nor key-starved. Disabling `validate_timestamps` alone (`n=20`) still measured `/api/v1/health` 1484.21 / 1372.20 / 1877.53 ms. OPcache revalidation was not the root cause. With `validate_timestamps=0`, code changes require recreating the container (a new PHP-FPM master); a graceful FPM reload/SIGUSR2 can retain stale shared memory.
- **Laravel config/route cache on the bind mount:** `n=20` health measured 2093.62 / 2247.15 / 3000.89 ms with no reproducible improvement, because PHP still had to access/bootstrap files through the Windows bind mount. On container filesystem (`n=30`, before optimized autoloader/prod OPcache), health improved from 16.32 / 13.62 / 31.46 ms to 10.16 / 7.77 / 28.82 ms, so caching is complementary rather than a substitute for removing the bind mount.
- **PostgreSQL:** direct fresh connect ~10.4-11.2 ms; `select 1` ~0.68-0.77 ms; 30 repeated queries ~6.6-8.4 ms total (~0.2-0.3 ms each). On the candidate, readiness adds ~13.25 ms mean / ~10.99 ms median (P95 delta ~20 ms) over health, matching PostgreSQL plus Redis connection/check cost; the baseline ready-versus-health difference was dominated by host/bind-mount noise and is not evidence of a ~400 ms dependency cost. PostgreSQL is not the ~2 s cause.
- **Redis:** connect + auth ~2.5-3.4 ms; ping ~0.05-0.14 ms; 30 pings ~2-2.8 ms total. Redis is not the ~2 s cause.
- **Session / cookie / CSRF (final candidate, `n=50`):** the candidate table above is the canonical endpoint run; a separate `session_bench.py` run (health median 6.0 ms) measured `/api/v1/csrf` new session median 8.08 ms / P95 24.49 ms; existing session median 8.08 ms / P95 29.68 ms; unauthenticated `/api/v1/session` median 7.82 ms / P95 23.74 ms. Small differences from the table's csrf/session rows are separate-run/host noise. Against the canonical health row, CSRF/session add ~2.4 ms mean (~2 ms median) in this profile; `/api/v1/csrf` calls `QmSms::owner()` only when `ZN_SETUP_FILE` is set, and the test profile short-circuits that settings lookup, so this is middleware/session overhead rather than a production settings-query measurement. Session storage is Redis DB 0 (shared with the `RedisWakeup` ID-only list; cache is DB 1) with `encrypt=true`, `block=true`, and path `/api/v1`; these sequential unauthenticated probes do not exercise same-session blocking contention, session-store load, or authenticated panel requests with per-request DB reads. The "not a bottleneck" attribution therefore applies to the tested warm health/version/ready/csrf/session path, not all concurrent or authenticated workloads.
- **Summary:** ~1.3-2.0 s of the baseline latency is Laravel bootstrap/handle work over the Windows bind mount; PostgreSQL, Redis, and session handling add roughly 2-13 ms mean after the filesystem defect is removed (readiness opens fresh dependency checks per probe, P95 delta ~20 ms); Nginx/PHP-FPM add ~2 ms. A warm health target below 200 ms is achievable with standard PHP-FPM and no timeout change. Image build time, cold-start/startup CPU, per-container cache duplication, and redeploy/recreate cost were not measured; container-FS without config cache already met the local target (median 13.62 ms), so runtime config caching is a startup-cost/security tradeoff for a smaller increment, not a prerequisite for the 200 ms target.

### Sustainable remedies and rejected options

| Option | Measured/expected effect | Decision and reason |
|---|---|---|
| Bake application code and `vendor` into the immutable Linux app image (or copy to a Linux named volume for local dev); do not use Windows host bind mounts for runtime code | Equivalent container-FS candidate met the local target (health median 6.12 ms, P95 16.08 ms) | **Recommended production-suitable remedy.** Removes the hundreds-to-~1,000-fold per-metadata-op and up-to-several-thousand-fold class-loading filesystem penalty, matches P0-11 immutable-image direction, and requires rebuilding for code changes. Implementation in Compose/images is a separate authorized change. |
| Pre-generate Laravel config and route caches at container entrypoint/runtime after environment and secrets are available | Reduced container-FS health median from 13.62 ms to 7.77 ms in this test | **Recommended complementary action.** Route cache is environment-independent and could be built without secrets after verifying no closure route actions; config cache serializes runtime secrets and must be per-container, restricted, excluded from backups/core dumps, and regenerated on environment/secret/revision change; never bake secret values into an image layer. |
| Use optimized Composer autoloader (`composer install --no-dev --optimize-autoloader` / optimized classmap) | 6,106-class classmap; complementary reduction in container FS; no meaningful fix on the bind mount | **Recommended in production image.** Not a substitute for removing bind-mount access. For Linux named-volume local dev, rerun `composer dump-autoload -o` after dependency changes and consider bounded `realpath_cache_size`/`realpath_cache_ttl`. |
| Production OPcache settings (`validate_timestamps=0`, larger buffers/file cache) with immutable image and container recreation on deploy | Final candidate with production settings met target; disabling validation alone on the bind mount still measured median 1372.20 ms | **Recommended as part of immutable-image deployment.** Alone it is insufficient; recreate the container/new FPM master (not only a graceful FPM reload) so timestamp validation changes clear shared memory. |
| Keep Windows bind mount and add config/route cache | Bind-mount health median 2247.15 ms (`n=20`) | **Rejected as a fix.** The filesystem metadata/read cost remains. |
| Keep Windows bind mount and disable OPcache timestamp validation only | Bind-mount health median 1372.20 ms (`n=20`) | **Rejected as a fix.** Still far above the 200 ms target and does not address file access. |
| Increase timeouts, FPM workers, OPcache memory, or cache health responses in Nginx | No evidence of worker starvation or timeout cause; single-request CPU/system cost is filesystem-bound | **Rejected.** Do not hide latency by increasing timeouts or caching dynamic health/readiness state. |
| Antivirus exclusion or host tuning only | Non-portable, environment-specific, and unreproducible across hosts | **Rejected as the production remedy.** May be a local diagnostic workaround only; it does not fix the architecture defect. |
| Laravel Octane/RoadRunner or a new serving runtime | Larger runtime/state/security surface; standard PHP-FPM already met the target once filesystem access was fixed | **Rejected for this defect.** Keep Octane as a separately evaluated option only after CPU/RAM/latency comparison and worker-state safety, per NFR. |
| Direct Linux VPS host bind mount (ext4) | Not measured; Linux bind-mount behavior may differ from Windows Docker Desktop | **NOT RUN / deferred.** Do not assume; immutable image is still preferred, and VPS evidence remains deferred under G-04. |

Architecture guardrails for the recommended remedy:

- Generate config/route caches per container at entrypoint/runtime into a writable runtime layer or tmpfs, fail-closed and readable by `www-data`; never bake secret-bearing config caches into an image layer or share them across containers. Current `routes/api.php` has no closure route actions (group callbacks are fine) and is route-cache compatible; route cache is environment-independent, unlike config cache. Verify on implementation.
- Apply the no-Windows-bind-mount change to all runtime roles (`app`, `worker`, `scheduler`, `collector`), not only the HTTP app; assess the Nginx `../web/dist` static asset bind mount separately.
- Keep `opcache.validate_timestamps=1` for local-dev Linux named volumes; they need an explicit sync/rebuild path. Use `validate_timestamps=0` only with immutable images and container recreation/new FPM master on deploy (verify reset, not just graceful reload).
- **Config-cache secret and `env()` caveat:** `config/app.php` and `config/database.php` resolve `APP_KEY` and DB/Redis password files during config build, so `bootstrap/cache/config.php` contains plaintext secrets. Per-container cache storage therefore needs restrictive permissions/owner (current compose tmpfs mode `01777` is too broad), exclusion from backups/core dumps, and regeneration on secret rotation. `config:cache` also skips `LoadEnvironmentVariables`, so request-time `env()` calls (for example `PanelController::csrf` reading `ZN_SETUP_FILE`/`ZN_DEFAULTS_FILE`) must move to `config()` or real process environment before config caching is enabled.
- **Readiness semantics and current timeout gap:** health/readiness responses use `Cache-Control: no-store`; readiness checks PostgreSQL and Redis and returns 503 when unavailable. Use readiness to gate traffic, not as container restart policy. Each readiness probe opens fresh dependency connections (~11-13 ms mean/median locally); `pgsql` has no persistent PDO option and no pooler/PgBouncer is configured, so probe frequency × replicas causes connection churn/`max_connections` pressure and must be included in later load/connection-capacity checks (with a pooler considered only if evidence requires it). Compose sets `PGCONNECT_TIMEOUT=2` for the app roles, which bounds libpq connection establishment (~2 s); however `config/database.php` defines no PostgreSQL statement/read timeout, Redis has 2.0 s timeout/read_timeout with `max_retries=0`, and `Readiness::check()` has no retry. A post-connect PostgreSQL statement stall (or combined connect+query time) could therefore hold the probe past the 2 s Redis bound; this is tracked as PERF-06 (implementation change separately authorized).
- Third-party reproduction requires promoting a sanitized benchmark harness outside `.zeenet/local/` (PERF-04); the ignored evidence files are public-safe but not committed.

### Defects, corrective actions, and checklist

| ID | Defect / gap and evidence | Corrective action | Status |
|---|---|---|---|
| PERF-01 | Runtime PHP code and `vendor` were accessed through Windows host bind mounts; primitive probes and Laravel stage timings show hundreds-to-~1,000-fold per-metadata-op and up-to-several-thousand-fold class-loading penalty and ~1.3-2.0 s bootstrap. | Run production from immutable image (or Linux named volume for local dev); remove runtime Windows bind mounts. | **OPEN — corrective change not applied in this investigation.** |
| PERF-02 | OPcache revalidation was suspected, but `validate_timestamps=0` alone left median health at 1372.20 ms. | Keep production OPcache settings only together with immutable-image code and container recreation/new FPM master on deploy (not only graceful FPM reload); do not present this setting alone as the fix. | **Documented; product setting change OPEN with PERF-01.** |
| PERF-03 | Deployment path lacks prebuilt config/route caches and optimized Composer autoloader; adding config/route cache alone on the bind mount was insufficient. `config:cache` also serializes secrets and skips `env()` loading, while `PanelController::csrf` uses request-time `env()`. | Build vendor with optimized autoloader/no-dev in the production image. If config/route caches are enabled, generate them per container at entrypoint/runtime with real environment/secrets; route cache may be build-time after verifying no closure route actions; store config cache per-container with restrictive permissions/exclusions/rotation; move request-time `env()` to `config()` or real process env before enabling config caching. | **OPEN — not applied to product infra.** |
| PERF-04 | No reproducible warm-path performance baseline or regression check existed before this investigation; the current harness is ignored and not rerunnable from the repository alone. | Add a bounded local benchmark/checklist item with the `<200 ms` warm health target, component budgets, sample counts, and recorded host conditions; promote a sanitized reproducible harness; keep target thresholds separate from timeouts. | **Partially addressed: evidence recorded here; reproducible harness/automated gate OPEN.** |
| PERF-05 | Host contention, Windows-specific bind-mount behavior, and sequential unauthenticated probes make absolute timings noisy/non-transferable and leave session blocking contention, authenticated panel DB reads, and concurrent load unmeasured. | Record host load; repeat on a real Linux VPS and under concurrent/authenticated load before making capacity claims; keep VPS/load work deferred under G-04/P1-01 scope. | **OPEN / deferred.** |
| PERF-06 | Readiness opens fresh PG/Redis connections per probe; compose `PGCONNECT_TIMEOUT=2` bounds libpq connection establishment, but `config/database.php` sets no PostgreSQL statement/read timeout and `Readiness::check()` has no retry. Redis is bounded at 2.0 s with no retries, but a post-connect PG statement stall or combined connect+query time could hold readiness past that bound, and probe frequency × replicas can pressure `max_connections` without a pooler. | Add an explicit bounded PostgreSQL statement/read timeout and a deliberate retry policy to readiness probes (keeping the existing `PGCONNECT_TIMEOUT` connect bound); assess connection churn/`max_connections` under probe frequency and replicas before scaling; consider a pooler only if measurements require it. | **OPEN — implementation change separately authorized.** |

Investigation checklist:

- [x] Baseline endpoints and cgroup resource consumption measured on isolated test stack.
- [x] Root cause isolated to Windows bind-mount filesystem access during Laravel bootstrap; Nginx/FPM floor and DB/Redis/session increments disaggregated.
- [x] Experimental container-FS candidate measured below 200 ms warm health target with mean/median/P95 and CPU/memory/I/O captured.
- [x] Rejected options and reasons recorded; no timeout increase or live/main/production setting change.
- [x] Temporary test probes/containers removed; isolated test stack runtime restored; plan ledger unchanged.
- [ ] Apply immutable-image/no-bind-mount runtime, optimized autoloader, and (if enabled) guarded entrypoint caches in product infrastructure (requires a separately authorized implementation change).
- [ ] Add bounded PostgreSQL statement/read timeout and retry policy to readiness (keeping the existing `PGCONNECT_TIMEOUT=2`); assess connection churn/`max_connections` under probe frequency and replicas (PERF-06).
- [ ] Add automated warm-path performance regression check.
- [ ] Reproduce on Linux VPS and concurrent/authenticated load (deferred external gates; not claimed).

### Independent read-only specialist review

All seven requested roles were launched and completed sequentially as read-only static reviews; none ran commands/tests or could read the permission-restricted ignored JSON evidence, so numeric re-derivation was not performed by them. The main session ran the measurements, cleanup, and repository checks and retained the public-safe evidence under `.zeenet/local/perf/results/`. Two roles returned HOLD on documentation defects; both defects were fixed and the same session re-reviewed to PASS. No blocking findings remain open.

| Role | Session ID | Verdict | Recorded findings / limitations | Evidence paths read |
|---|---|---|---|---|
| `zn-architect` | `ses_d62254908ffeMwkWtAzBJhwc73` | **PASS** (initial HOLD resolved) | Initial HOLD: NFR wording conflated build-time autoloader with runtime secret-bearing caches; stale `6bc3711` snapshot; numeric presentation gaps. Fixed and re-reviewed to PASS. Non-blocking alignment of ratio wording applied later. Raw evidence and `infra/php/*` reads permission-denied; no shell/tests. | Reviewed docs, `infra/compose*.yaml`, Nginx config, `composer.json`, `bootstrap/app.php`, `routes/api.php`, `SystemController`, `Readiness`, `config/session.php`. |
| `zn-devops` | `ses_d62216bffffewlL8HAbM5bIos1` | **PASS** | No blocking findings. Confirmed Compose mount/limit/version inventory and boundary-sound immutable-image/runtime-cache/OPcache guidance. Shell and `infra/php/*`/raw-evidence reads permission-denied; runtime cleanup not independently verified. | Reviewed docs, `infra/compose*.yaml`, `infra/README.md`, `infra/panel.sh`, Nginx configs, `routes/api.php`. |
| `zn-backend` | `ses_d62201914ffeNp2pb8o0h8wMJc` | **PASS** | No blocking findings. Flagged config-cache secret/`env()` caveat, closure route-action wording, `/healthz` app-cgroup scope, CSRF test-profile scope, session mean precision, bootstrap definition, OPcache new-master requirement; all incorporated. Shell/raw evidence/infra/php reads permission-denied. | Reviewed docs, `bootstrap/app.php`, `composer.json`, `config/*`, `routes/api.php`, `AppServiceProvider`, `Readiness`, `SecretFile`, `SystemController`, `PanelController`, `PanelCsrf`, selected modules, Compose/Nginx config. |
| `zn-database` | `ses_d621b24edffeX3fGOAK985F3qd` | **PASS** | No blocking findings. Flagged readiness PostgreSQL timeout/retry gap (added PERF-06), fresh-connection churn/no pooler, Redis session-store/blocking/authenticated scope, and readiness delta precision; all incorporated. Shell/raw-evidence/infra reads permission-denied. | Reviewed docs, `Readiness`, `config/database.php`, `config/session.php`, `config/cache.php`, `config/queue.php`, `config/app.php`, `AppServiceProvider`, `SystemController`, `PanelController`, `SecretFile`, account/outbox/session code and migrations. |
| `zn-efficiency` | `ses_d6217827cffeGjSMIV6iTQ3xUO` | **PASS** (initial HOLD resolved) | Initial HOLD: stale `PERF-01..PERF-05` summaries omitted PERF-06; aligned path/unconditional-cache/cost caveats. Fixed (including conditional cache rule and unmeasured build/startup/cache cost statement) and re-reviewed to PASS. Shell/raw-evidence/check-wrapper reads permission-denied. | Reviewed docs, `tools/zn_ops.py`, `tools/zn_lease.py` (partial). |
| `zn-qa` | `ses_d62145526ffeU6V1hJu4WlWG7u` | **PASS** | No blocking findings. Verified table arithmetic, labels, defect/checklist consistency, no secret/raw-log exposure, and non-claims. Non-blocking provenance/P95 sample-size/metadata-ratio wording clarified after review. Shell/raw-evidence reads permission-denied. | Reviewed docs, `config/database.php`, `config/session.php`, `routes/api.php`, `AppServiceProvider`, `SystemController`, `Readiness`, `PanelController`. |
| `zn-reviewer` | `ses_d620f75f6ffeWfUXH7LK98lzYy` | **PASS** | No blocking findings. Corroborated Compose/code claims; flagged compose `PGCONNECT_TIMEOUT=2` nuance for PERF-06 (incorporated) and stale `AGENTS.md`/ledger note (recorded in memory). Shell/raw-evidence/`infra/php`/lockfile reads permission-denied. | Reviewed docs, ledger ranges, Compose/Nginx config, `infra/panel.sh`/`stack.sh` (partial), `routes/api.php`, `bootstrap/app.php`, controllers/support/providers/Redis wake-up/config, `composer.json`. |

## Open items

- G-04: VPS/host-dependent LB-A01..A06, P0-12..P0-16, and P10-05..P10-07 are deferred to pre-official-release until a real host is available; they are not local `P0-LDG-01` blockers.
- G-02/G-06: provider throughput/limits/idempotency/callback behavior and D6 contracts.
- G-11: SLO/SLA, alert thresholds, approved RPO/RTO (5 min data / 2 h technical is only a proposal), resource limits, and test pass thresholds.
- G-13: backup/restore and fault-injection evidence.
- C-04: align occurrence-based load-test fixtures with dedupe-once campaign behavior or label them capacity-only.
