# P1-01 Capacity Report — Local Docker Test Profile

## Status

**Owner-approved pre-load plan recorded 2026-12-19; bounded local measurement completed 2026-12-19; independent review PASS 2026-12-20; `P1-01` accepted 2026-12-20.** This report covers the existing local `test` profile only. It makes no VPS, production, provider, registry, or second-device claim. Named volumes `zeenet-test_postgres_data` and `zeenet-test_redis_data` are preserved; the stack is stopped with `./infra/stack.sh --env test stop`, never `docker compose down -v`.

| Field | Value |
|---|---|
| Plan row | `P1-01` (`zn-backend`) — measure Docker/VPS resources, raw PHP-FPM/Nginx, PostgreSQL/Redis baseline, and CPU/RAM/disk budget |
| Required evidence | Resource ceilings recorded; idle/load measurements, p95/p99, and cost; acceptance limits approved before load |
| Scope | Local Docker Desktop test profile, synthetic/no user data, bounded runs |
| Approval | Owner approved the pre-load plan, acceptance limits, stop conditions, and local incremental cost on 2026-12-19 |
| Measurement tool | `tools/measure_p1_01.py` (standard library; Docker CLI; no network client to any external service) |
| Raw output | `.zeenet/local/p1-01/measurement.json` (Git-ignored) |
| Acceptance | **`P1-01` accepted 2026-12-20** after independent read-only review PASS at candidate revision `e2178c88169d8ec98b98588920dfbcaa6240e5be`; receipt in [`plan-status.json`](plan-status.json) |
| Independent review | One round, PASS, no blocking defects; non-blocking observations recorded below |

## Approved resource ceilings

| Service | CPU limit | Memory limit | Basis |
|---|---:|---:|---|
| `nginx` | 0.25 CPU | 48 MiB | Existing `infra/compose.yaml` |
| `app` (PHP-FPM) | 0.50 CPU | 192 MiB | Existing `infra/compose.yaml` |
| `postgres` | 0.50 CPU | 256 MiB | Existing `infra/compose.yaml` |
| `redis` | 0.25 CPU | 96 MiB | Existing `infra/compose.yaml` |
| **Total** | **1.50 CPU** | **592 MiB** | Sum of unchanged container ceilings |

Additional guardrails: PostgreSQL connections must stay below `40`; Redis `used_memory` must stay below `56 MiB` with zero evictions; repository disk free must stay at or above `5 GiB`; the complete measurement run must finish within `600` seconds; any container restart, OOM kill, unhealthy state, or failed response validity check stops the run.

## Approved load scenarios and acceptance thresholds

All load is generated from the host to `http://127.0.0.1:18080` or inside the existing containers. No product code, Laravel seed, external provider, VPS, or real customer data is used.

| Scenario | Load | Pass threshold |
|---|---|---|
| Idle | 30 s settle, then 60 s sampling, at least 10 samples | Average total container CPU below `22.5%` of one Docker CPU (`0.225` CPU) and no restart/OOM/unhealthy state |
| `/healthz` | 8 concurrent keep-alive clients for 30 s | 100% valid `200 ok`; at least `100` successful requests/s; p95 ≤ `100 ms`; p99 ≤ `250 ms` |
| `/` full probe | 3 concurrent keep-alive clients for 60 s | 100% valid JSON with `ok=true`, `postgres=ok`, `redis=ok`; at least `10` successful requests/s; p95 ≤ `500 ms`; p99 ≤ `1500 ms` |
| PostgreSQL baseline | `pgbench` SELECT-only, 3 clients, 20 s, 1 scale | At least `50` transactions/s; average latency ≤ `20 ms`; zero failed transactions |
| Redis baseline | 5,000 PHP Redis operations (PING/SET/GET), 3 clients | Zero errors; p95 ≤ `10 ms`; p99 ≤ `25 ms` |

## Cost rule

The local host is owner-provided and is not a VPS. The approved local incremental cost is **`0 USD/hour`** for this bounded run; electricity, hardware depreciation, and VPS cost are explicitly excluded. VPS cost remains deferred to `G-04` and is not estimated or claimed here.

## Stop conditions

The tool stops early and records `FAIL` if any approved threshold is exceeded, a response is invalid, a request errors, PostgreSQL connections reach `40`, Redis reaches `56 MiB`, Redis evicts any key, a container is not running/healthy, a restart or OOM is observed, disk free falls below `5 GiB`, or total runtime reaches `600` seconds. No threshold is relaxed after observing results.

## Measurement results

**Result: PASS** — the bounded run completed with all approved checks passing. Raw measurements remain local and ignored; the sanitized summary is below.

| Metric | Observed | Approved threshold | Result |
|---|---:|---:|---|
| Host logical CPUs / RAM | 12 / 31.84 GiB | Environment record | Recorded |
| Docker VM CPUs / memory | 12 / ~15.54 GiB | Environment record | Recorded |
| Repository disk free at start / end | ~1,028 GiB / ~1,028 GiB | ≥ 5 GiB | PASS |
| Container CPU/memory ceilings | Docker limits 1.50 CPU / 592 MiB; recorded load-sample max 104.29% CPU (`1.0429` CPU) / 52.95 MiB | As approved | PASS |
| Idle average total CPU | 1.079% (`0.0108` CPU) | < 22.5% (`0.225` CPU) | PASS |
| Idle peak total memory | 46.08 MiB | ≤ 592 MiB | PASS |
| `/healthz` throughput | 6,454.9 req/s | ≥ 100 req/s | PASS |
| `/healthz` p95 / p99 | 1.987 ms / 2.698 ms | ≤ 100 ms / ≤ 250 ms | PASS |
| `/` throughput | 73.4 req/s | ≥ 10 req/s | PASS |
| `/` p95 / p99 | 91.419 ms / 109.641 ms | ≤ 500 ms / ≤ 1500 ms | PASS |
| PostgreSQL throughput | 4,931.5 tps | ≥ 50 tps | PASS |
| PostgreSQL average latency | 0.597 ms | ≤ 20 ms | PASS |
| Redis operations | 5,000 / 5,000 | 5,000 | PASS |
| Redis p95 / p99 | 0.098 ms / 0.159 ms | ≤ 10 ms / ≤ 25 ms | PASS |
| PostgreSQL connections at end | 9 | < 40 | PASS |
| Redis used memory at end | 0.95 MiB | < 56 MiB | PASS |
| Redis evictions | 0 | 0 | PASS |
| Container restarts / OOM / unhealthy | 0 / 0 / 0 | 0 | PASS |
| Total run duration | 204.333 s | ≤ 600 s | PASS |
| Local incremental cost | 0 USD/hour | 0 USD/hour | PASS |

The measurement used 14 idle samples and observed zero failed requests/transactions, zero restarts, zero OOM kills, and zero unhealthy containers. The exact raw JSON, Docker stats samples, image IDs, disk figures, and all per-scenario records are in the ignored local measurement file. The stack was stopped after the run; named volumes were retained.

The peak-memory row above is the idle-only peak (`46.084 MiB`, shown as `46.08 MiB`); the overall recorded peak across idle and load samples was `52.95 MiB`, still within the approved `592 MiB` ceiling. The ceiling and duration rows are supported by the unchanged Compose limits, recorded load samples, and measured runtime rather than separate named boolean checks; the raw `checks` dictionary names all five scenarios plus `resources`. The reviewed complete run included all five scenarios. The tool's optional `--skip-*` flags can omit scenarios from `checks`, so only a complete run is acceptable evidence for PASS.

**Measurement-tooling note:** the first bounded attempt returned `FAIL` because two defects in the new harness misparsed Docker memory units and sent PHP scripts without an opening `<?php` tag. Both defects were fixed in `tools/measure_p1_01.py`, no threshold was changed, and the recorded PASS run above is a fresh full run. No failed run is counted as evidence.

## Independent review and acceptance

An independent read-only reviewer with no authorship role and no prior conversation context reviewed candidate revision `e2178c88169d8ec98b98588920dfbcaa6240e5be` on 2026-12-20 and returned **PASS** with no blocking defects. The reviewer modified no files and performed no Git, Docker, package-install, or evidence-write mutation. The review verified the raw ignored measurement (SHA-256 `15cab5c6b82ab76a5b1c8d40d32c10b297ac9b64cb3c484c3d243c0e9175c11b`), report figures, thresholds, tool behavior, stop/cleanup state, preserved named volumes, and public-safety state, and explicitly limited approval to accepting `P1-01` for bounded local Docker `test`-profile capacity measurement only.

Non-blocking observations recorded with the review:

- `tools/measure_p1_01.py` exposes optional `--skip-*` flags that omit the corresponding scenario checks; only the complete reviewed run, which contains all five scenarios and `resources` as `true`, supports PASS. No tool change was made after review.
- Container global ceilings and the 600-second duration bound are supported by Compose limits, recorded load samples, and measured runtime rather than separate named boolean check fields; the table above states the observed load-sample maximum CPU/memory explicitly.
- The report's idle peak memory (`46.08 MiB`) is idle-only; the overall recorded load-sample peak was `52.95 MiB`, within the approved ceiling.
- The Graphify freshness provenance in the local evidence is CLI-fixture control evidence only; it is not `.zeenet/reports/Graphify.json`, GF-05, or a `P1-02`..`P1-04` receipt.
- The dependency review remains candidate-only; no install, lock edit, seeding, or UI work is accepted.

Acceptance in [`plan-status.json`](plan-status.json) covers only the local Docker test-profile capacity measurement. It does not accept any other P1 row, D7/GF-05, VPS/production capacity, or later work.

## Limits and non-claims

- This is a local Docker Desktop test-profile baseline, not a VPS or production capacity test. CPU scheduling, disk I/O, and network behavior on a VPS can differ.
- The `/` probe is a synthetic PHP/PostgreSQL/Redis health probe, not a Laravel API or business workload.
- The PostgreSQL baseline uses a temporary `pgbench` database created and dropped inside the run; it does not measure application queries, locks, or write amplification.
- The Redis baseline uses 5,000 synthetic PING/SET/GET operations; it does not measure queue depth, persistence fsync cost, or eviction under memory pressure.
- p95/p99 values are for the bounded sample windows and must not be presented as SLOs. No SLA, RPO/RTO, autoscaling, or production sizing is approved by this report.
- VPS cost, provider cost, and electricity/depreciation are out of scope and remain `G-04`/`G-11` items.

## Reproduction

```text
./infra/stack.sh --env test start
py -3 -X utf8 -B tools/measure_p1_01.py --out-dir .zeenet/local/p1-01
./infra/stack.sh --env test stop
```

The tool never removes named volumes and never calls `docker compose down -v`.
