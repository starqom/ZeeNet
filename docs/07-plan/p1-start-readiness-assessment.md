# P1 Start Readiness Assessment (Local Docker Scope)

## Status

**P1 entered 2026-12-19 in local Docker scope after `P0-LDG-01` acceptance.** This page began as a read-only start assessment; it now summarizes the bounded local P1 work completed on 2026-12-19. No plan row is accepted on this page: `P1-01` bounded measurement is **PASS** and awaiting independent review, Graphify GF-01..GF-04 local evidence is **PASS** while GF-05 is **BLOCKED**, and the Vite/Axios replacement review is **read-only candidates only**. All 14 P1 rows remain `pending` with `receipt: null` pending the independent review and acceptance record in [`plan-status.json`](plan-status.json).

| Field | Value |
|---|---|
| Active phase | `P1` (local Docker scope; entered 2026-12-19 after accepted `P0-LDG-01`) |
| Plan rows accepted | None from P1; 7 accepted rows are still P0-01, P0-02, P0-03, P0-04, P0-10, P0-11, P0-17 |
| P1-01 | Bounded local capacity measurement **PASS**; [capacity report](p1-01-capacity-report.md); independent review pending |
| P1-02..P1-04 | GF-01..GF-04 real local evidence **PASS**; GF-05 **BLOCKED**; no `.zeenet/reports/Graphify.json`; rows pending with no receipts; see [Graphify evaluation report](p1-graphify-evaluation-report.md) |
| P1-06/P1-07 preparation | Read-only dependency review completed; safe candidates `vite 7.3.8` and `axios 1.22.0`; no install, lock edit, seed, or UI artifact; see [dependency review](p1-dependency-review.md) |

## Environment and runtime observations

| Area | Observed (2026-12-19) | Prerequisite status |
|---|---|---|
| Docker and Compose | Docker Server `29.6.1`; Docker Compose `v5.3.0`; Docker VM `12` CPUs / ~`15.54 GiB`; host `12` logical CPUs / `31.84 GiB` RAM. The existing P0-04 `test` stack was used only for the bounded P1-01 measurement, then stopped with `./infra/stack.sh --env test stop`; named volumes `zeenet-test_postgres_data` and `zeenet-test_redis_data` were preserved and never removed. | Local Docker path validated; P1-01 measurements and pre-approved ceilings/limits are recorded in the [capacity report](p1-01-capacity-report.md). |
| PHP and Composer | Host PHP `8.3.30` CLI (ZTS x64) meets `PHP >= 8.3`; host Composer is not on PATH. P0-03 recorded a transient `composer:2` container probe (`PHP 8.5.14`, Composer `2.11.4`), and the P0-11 runtime image provides `PHP 8.5.14` with `PDO`, `pdo_pgsql`, and `redis` verified and without `xdebug`/`pcov`. | Laravel/Composer workflow is not yet established. `P1-05` remains pending behind the incomplete D7 Graphify gate; no Laravel skeleton or product code exists. |
| Frontend and collaboration CLI | Node `v24.18.0`, npm `11.16.0`, pnpm `12.23.0`, Corepack `0.35.0`, Git `2.56.0.windows.4`, GitHub CLI `2.104.0`, Python `3.14.4`. | Read-only dependency review identified compatible candidate versions for the banned upstream Vite/Axios entries; no package install or lock edit was made. |
| Graphify local runtime | Owner-approved `graphifyy 0.9.118` is installed offline in the isolated Git-ignored `.zeenet/local/graphify/venv` from the approved lock/wheel hash. Real `pip show`, `--help`, `extract`, `query`, `explain`, and `path` outputs are recorded locally. | GF-01..GF-04 PASS locally; GF-05 remains blocked on the independent second member and benchmark. No product code is authorized by this partial D7 evidence. |

## D7 Graphify evaluation

- **Owner approval:** On 2026-12-19 the owner approved exact `graphifyy 0.9.118` (Apache-2.0), upstream commit `5ce8fceff41d1b636f872b6206b917ec2af7ac54`, wheel SHA-256 `f572453c275e82dcc052f6cf7fa79c0a5a14eaefab08ac9112e31edf7b9d75aa`, lock SHA-256 `4dd7753ff213ccc380df64181b2b92f3127c3af60cc2f7ac7734e43cf7a7ad13`, and local-only offline install/GF-01..GF-04 execution. GF-05 remains separately required.
- **Real evidence:** GF-01 verifies provenance, isolation, and a real two-file graph with query/explain/path. GF-02 records real CLI query/explain/path for a fixed-revision current-state dashboard task with input IDs, code sections, two historical skill references, and data/API/UI/ACL impact. GF-03 records clean inputs/artifacts, synthetic dirty-probe rejection with clean control, sensitive-environment stripping, and a loaded network guard with no external transfer attempted. GF-04 rejects a stale graph after a file change, refreshes it, verifies the new path, and records relation diffs and pre-merge control.
- **Remaining blocker:** GF-05 requires a second member with no prior conversation and real same-model/tokenizer with-graph versus without-graph comparison over 17 design skills and `H01`-`H06`. That has not happened; no benchmark data or `.zeenet/reports/Graphify.json` was fabricated. `graph_check.py` is expected to remain blocked on the missing report.
- **Row status:** `P1-02`, `P1-03`, and `P1-04` remain pending with no receipts; their required evidence includes GF-01..GF-05 and `facts.graph_sha256` from the report, which cannot exist yet. Full details and non-claims are in the [P1 Graphify evaluation report](p1-graphify-evaluation-report.md).

## UI-BASE-01 / `shadcn-admin` prerequisite preparation

- P0-17 provenance is accepted read-only from the approved archive mirror: `satnaing/shadcn-admin` v2.2.1 at commit `0217f8cb73af66f3cbf4141d5e0d00e1c5c30434`, MIT license, 247 files. The working tree still has **no `web/` directory and no `.zeenet/template/base.json`**; no template source was copied, seeded, or installed.
- The pinned upstream `package.json` declares direct `vite: ^7.1.11` and `axios: ^1.12.2` with no root install lifecycle scripts, and its pnpm lock `9.0` resolves banned `vite@7.1.11` and `axios@1.12.2` (including `vite@7.1.11` in peer snapshots). Banned direct/transitive versions are `vite 7.1.11`, `vite 7.3.7`, and `axios 1.12.2`.
- Read-only registry/OSV review identified compatible candidate targets `vite 7.3.8` (latest 7.x; 0 OSV findings) and `axios 1.22.0` (latest 1.x; 0 OSV findings; pulls `https-proxy-agent ^5.0.1` instead of `proxy-from-env`). No package or lockfile edit, install, build, or test was performed.
- Before `P1-06` seeding and `P1-07` install, the exact upstream source must be seeded into an empty `web/` with `.zeenet/template/base.json` and empty initial diff; transitive install scripts and the lock must be reviewed, banned versions replaced and removed from the final lock, sample external integrations such as Clerk disabled, and the result scanned/tested with real evidence. See the [P1 dependency review](p1-dependency-review.md).

## P1-01 capacity status

The owner approved the pre-load local plan, resource ceilings, load scenarios, acceptance thresholds, stop conditions, and `0 USD/hour` local incremental cost on 2026-12-19 before measurement. The bounded local run then completed with all checks passing: unchanged container ceilings of `1.50` CPU and `592 MiB` total, idle/load CPU and memory, `/healthz` and `/` throughput with p95/p99, `pgbench` SELECT throughput/latency, Redis operations/p95/p99/memory/evictions, disk floor, and container health all passed. The stack was stopped afterward and named volumes were preserved. Exact measurements, tooling-defect note, reproduction commands, and non-claims are in the [P1-01 capacity report](p1-01-capacity-report.md); independent review is pending.

## P1 row status and next steps

- **P1 rows:** all 14 remain `pending` with no receipts; no P1 row is accepted or claimed complete at this candidate stage.
- **Next gate:** independent read-only review of the P1-01 capacity evidence, GF-01..GF-04 local Graphify evidence, dependency review, and public-safety state. Only after a genuine PASS may `P1-01` receive an acceptance receipt; `P1-02`..`P1-04` cannot be accepted before GF-05 and the real Graphify report.
- **Parallel / blocked work:** product code and Laravel setup (`P1-05`+) remain blocked behind D7; `P1-06`/`P1-07` remain pending behind UI-BASE-01 seeding/dependency work; `P1-08`..`P1-13` depend on the real template and app foundation; `P1-14` staging publication stays deferred to pre-official-release.

## Non-claims

This assessment creates no Laravel/product code, Composer lock, migrations, `web/` seed, template receipt, package/lock dependency change, `.zeenet/reports/Graphify.json`, GF-05 benchmark, UI artifact, VPS/second-device evidence, GitHub/CI mutation, external provider contact, or plan-row acceptance by itself. All P1 rows remain pending until their own required evidence and independent acceptance are recorded in [`plan-status.json`](plan-status.json).
