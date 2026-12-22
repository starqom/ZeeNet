# ZeeNet V5 — Phase Handoff

Prepared 2026-12-22 UTC (Tehran round 2026-12-22) against published base `11cf6a6130499edd9363547ee0a5546c9b3378af` plus the current pre-P2-05 performance-investigation documentation changes pending official watcher publication. The ZN-R1 panel/test/tooling/docs round was published at `11cf6a6`; no new plan row was accepted in that round or in this performance investigation, and P2-05 has not been started. This is a working handoff, not a status ledger: read [`plan-status.json`](07-plan/plan-status.json) as the sole authority for rows, counts, receipts, and percentages.

## State at handoff

- **Repository:** published base `HEAD` = `origin/main` = `11cf6a6130499edd9363547ee0a5546c9b3378af` (`watcher: publish 42 files`). The current tracked changes are documentation/checklist updates for the performance investigation; publish only through `python -B tools/zn_ops.py watch --once` after final validation. Re-check `git status -sb`, `git rev-parse HEAD origin/main`, and `.zeenet/local/watch/last.json`.
- **Lease:** preparation-time active `lease_id=388fc6cd-3e91-42c2-b80f-d2a5b95629f8`, owner `starqom`, base SHA `11cf6a6130499edd9363547ee0a5546c9b3378af`, expires `2026-12-22T16:31:50.470521Z`. Re-check with `python -B tools/zn_lease.py status`; an absent, expired, or non-held lease is a hard stop for publication. After verified publication, run `python -B tools/zn_shift.sh end-shift`.
- **Phase/ledger:** P2 active. Dated snapshot: 118 total / 21 accepted / 97 pending / 17.8%; P0 7/18, P1 10/14, P2 4/10, P3 0/9. P2-01 through P2-04 are accepted for their existing local scopes; P2-05 through P2-10 and all P3 rows remain pending. `docs/07-plan/plan-status.json` was not modified by the performance investigation; P3 requires an explicit owner command and P4 a new command.
- **Services:** Docker containers for live (`127.0.0.1:8282`), isolated test (`127.0.0.1:18080`), and dev report healthy. The live stack was not modified. Temporary performance probe containers/files were removed and the isolated test stack runtime/config restored; test `/api/v1/health` and `/api/v1/ready` returned HTTP 200 after cleanup. Running images still report older revision `39616605d60d76cab1e964d52e3c0910ed27fad4` because images were not rebuilt/redeployed; Git publication is not deployment. Outbox `worker`/`scheduler` containers were not started.
- **Owner-facing report:** Persian, with real execution evidence, explicit NOT RUN/BLOCKED/HOLD items, published SHA, and next action; never claim unrun tests, reviews, or deployment.

## Current pre-P2-05 performance investigation (2026-12-22)

Owner instruction: investigate ~1.63s+ warm `/api/v1/health` latency before P2-05; disaggregate Docker bind mount, Composer, Laravel bootstrap, PHP-FPM, OPcache, PostgreSQL, Redis, and Session; compare sustainable production-suitable remedies and rejected options; report before/after mean/median/P95 and CPU/memory/I/O/resource use without hiding latency via increased timeouts; do not change main/live settings; update docs/checklist with defects/corrective actions; do not change the ZN-R1 roadmap or `plan-status.json`; do not start or accept P2-05; use seven read-only specialists.

| Item | Result | Evidence |
|---|---|---|
| Baseline warm `/api/v1/health` (isolated test stack, Windows bind-mount code) | mean 1821.43 / median 2009.14 / P95 2529.10 ms; 206.43 CPU ms/request (**FAIL** `<200 ms` target) | `.zeenet/local/perf/results/baseline.json` (n=12 API rows; `/healthz` n=30) |
| Experimental container-FS candidate (no Windows bind mount, config/route cache, optimized autoloader, production OPcache) | mean 7.17 / median 6.12 / P95 16.08 ms; 4.57 CPU ms/request (**PASS** local target); all endpoints P95 <= 36.16 ms | `.zeenet/local/perf/results/container_fs_production_optimized_autoload_prod_opcache_50.json` (n=50) |
| Root cause | Windows host bind-mount metadata/read access during Laravel bootstrap (~1.3-2.0s; primitives hundreds-to-~1,000-fold slower per metadata op, class loading up to several thousand-fold slower than container FS); OPcache, PostgreSQL, Redis, session, Nginx/PHP-FPM not the cause | `.zeenet/local/perf/results/breakdown_and_opcache.json`, `io_probe_bind_mount.txt`, `io_probe_container_fs.txt`, `component_bench_candidate.txt` |
| OPcache alone on bind mount | Disabling `validate_timestamps` still measured median 1372.20 ms; baseline OPcache ~97% hit rate and ~23/32 MiB used | `.zeenet/local/perf/results/optcache_no_timestamp.json` |
| Config/route cache alone on bind mount | Health median 2247.15 ms; no reproducible fix | `.zeenet/local/perf/results/laravel_config_route_cache.json` |
| Documentation / corrective actions | PERF-01..PERF-06 open; canonical findings, rejected options, checklist, and review table in [capacity and performance](06-operations/capacity-and-performance.md#2026-12-22-zn-r1-local-warm-path-performance-investigation); non-claim in [delivery gates](06-operations/delivery-gates-and-evidence.md); binding local target rule in [NFR](01-requirements/non-functional-requirements.md) | Tracked docs diff |
| Independent read-only specialists | **7/7 PASS** (`zn-architect`, `zn-devops`, `zn-backend`, `zn-database`, `zn-efficiency`, `zn-qa`, `zn-reviewer`); two initial HOLDs fixed and re-reviewed to PASS; no blocking findings remain | Real session IDs, findings, limitations, and reviewed paths recorded in [capacity and performance](06-operations/capacity-and-performance.md#independent-read-only-specialist-review) |

**Not claimed in this round:** VPS/staging measurement, concurrent load/capacity/cost results, production deployment, live/main setting change, P2-05 start/completion, plan-row acceptance, or automated performance regression gate. The exploratory candidate is not applied to product Compose/images. Corrective infrastructure work remains OWNER/NEXT-STEP work after this report.

## Continuation point

1. Specialist review is complete: all seven requested read-only roles completed with real session IDs recorded in the canonical capacity document; two HOLDs were resolved and re-reviewed to PASS. None of the specialists ran commands/tests or could read the permission-restricted ignored JSON evidence; the main session retains that evidence.
2. Run the final repository checks for this documentation-only change: link/anchor/encoding checks, `git diff --check`, `python -B tools/zn_ops.py scan --all`, and `python -B tools/zn_lease.py guard`; record real outputs under ignored `.zeenet/local/`. Do not rerun product gates unaffected by docs unless a real edit changes their scope.
3. Publish only with `python -B tools/zn_ops.py watch --once` while the lease is valid. Verify `git rev-parse HEAD origin/main`, `.zeenet/local/watch/last.json` (`status: published`, `push: verified`, `scan: PASS`), and clean `git status`. Publication is not deployment.
4. After verified publication, run `python -B tools/zn_shift.sh end-shift` and deliver the honest Persian owner report. Then wait for the owner's instruction before starting P2-05 or any infrastructure implementation.
5. Corrective actions after owner direction (separate authorized implementation change): serve runtime PHP code/`vendor` from an immutable Linux image (or Linux named volume for local dev), remove runtime Windows bind mounts, build with optimized Composer autoloader/no-dev, enable guarded per-container config/route caches only with runtime secrets/restricted storage and request-time `env()` moved to `config()`, use production OPcache with container recreation/new FPM master, add bounded PostgreSQL statement/read timeout and retry for readiness (PERF-06), add automated warm-path regression check, and reproduce on Linux VPS plus concurrent/authenticated load under deferred gates.

## Deferred/open items (not blockers to local docs publication)

- External deferred gates: VPS/staging/real restore/rollback (P0-12..P0-16, P1-14, host-dependent rows), second-device/member evidence (P0-18, multi-device P0-05..P0-07), Phase B GitHub server-side protection, D6 commercial/provider contracts, D7/GF-05, real owner login/QmSms/SMS, Horizon/`ext-pcntl` G-19, fresh-volume migration, worker/scheduler runtime, real SIGKILL/container-stop drills, deployment. See [gaps register](00-governance/gaps-and-missing-items.md).
- P2-05 through P2-10 remain pending; all P3 rows remain pending and need an explicit owner command; P4+ requires a new command.
- Owner-dependent: real provider/setup settings entered only through the product UI; owner-run live login/SMS verification; commercial/financial decisions; explicit next-row selection.

## Reproduction commands

```bash
git status -sb
git rev-parse HEAD origin/main
python -B tools/zn_lease.py status
python -B tools/zn_ops.py scan --all
python -B tools/zn_lease.py guard
```

The performance evidence files are ignored local artifacts under `.zeenet/local/perf/results/`; the findings and non-claims above are the public-safe record. Publication goes through `python -B tools/zn_ops.py watch --once` only while holding a valid writer lease.
