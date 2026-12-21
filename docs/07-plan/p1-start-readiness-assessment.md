# P1 Start Readiness Assessment (Local Docker Scope)

## Status

**P1 entered 2026-12-19 in local Docker scope after `P0-LDG-01` acceptance.** This page began as a read-only start assessment; it now summarizes the bounded local P1 work completed on 2026-12-19 and independently reviewed on 2026-12-20. **`P1-01` capacity measurement is accepted 2026-12-20 after independent read-only review PASS** (bounded local Docker test-profile measurement only); Graphify GF-01..GF-04 local evidence was included in that review PASS while GF-05 is **BLOCKED**, and the Vite/Axios replacement review is **read-only candidates only**. Later P1 rows were subsequently accepted with their own receipts; current status is recorded only in [`plan-status.json`](plan-status.json).

| Field | Value |
|---|---|
| Active phase at this assessment | `P1` (local Docker scope; entered 2026-12-19 after accepted `P0-LDG-01`); current phase is authoritative only in `plan-status.json` |
| Plan rows accepted (historic 2026-12-20 snapshot) | `8` total: P0-01, P0-02, P0-03, P0-04, P0-10, P0-11, P0-17, and P1-01; current counts live only in `plan-status.json` |
| P1-01 | Bounded local capacity measurement **accepted 2026-12-20** after independent review PASS; [capacity report](p1-01-capacity-report.md) and receipt in [`plan-status.json`](plan-status.json) |
| P1-02..P1-04 | Real local GF-01..GF-04 evidence **PASS** and included in the 2026-12-20 independent review PASS; GF-05 **BLOCKED**; no `.zeenet/reports/Graphify.json`; rows pending with no receipts; see [Graphify evaluation report](p1-graphify-evaluation-report.md) |
| P1-06/P1-07 preparation | Read-only dependency review completed and included in independent review with candidate-only scope confirmed; safe candidates `vite 7.3.8` and `axios 1.22.0`; no install, lock edit, seed, or UI artifact; see [dependency review](p1-dependency-review.md) |

## Environment and runtime observations

| Area | Observed (2026-12-19) | Prerequisite status |
|---|---|---|
| Docker and Compose | Docker Server `29.6.1`; Docker Compose `v5.3.0`; Docker VM `12` CPUs / ~`15.54 GiB`; host `12` logical CPUs / `31.84 GiB` RAM. The existing P0-04 `test` stack was used only for the bounded P1-01 measurement, then stopped with `./infra/stack.sh --env test stop`; named volumes `zeenet-test_postgres_data` and `zeenet-test_redis_data` were preserved and never removed. | Local Docker path validated; P1-01 local Docker test-profile measurements and pre-approved ceilings/limits are recorded in the [capacity report](p1-01-capacity-report.md) and independently accepted 2026-12-20 for local bounded scope only; no VPS claim. |
| PHP and Composer | Host PHP `8.3.30` CLI (ZTS x64) meets `PHP >= 8.3`; host Composer is not on PATH. P0-03 recorded a transient `composer:2` container probe (`PHP 8.5.14`, Composer `2.11.4`), and the P0-11 runtime image provides `PHP 8.5.14` with `PDO`, `pdo_pgsql`, and `redis` verified and without `xdebug`/`pcov`. | At this start snapshot the Laravel/Composer workflow was not yet established; `P1-05`..`P1-13` were subsequently implemented and accepted with their own receipts in `plan-status.json`. |
| Frontend and collaboration CLI | Node `v24.18.0`, npm `11.16.0`, pnpm `12.23.0`, Corepack `0.35.0`, Git `2.56.0.windows.4`, GitHub CLI `2.104.0`, Python `3.14.4`. | Read-only dependency review identified compatible candidate versions for the banned upstream Vite/Axios entries; no package install or lock edit was made. |
| Graphify local runtime | Owner-approved `graphifyy 0.9.118` is installed offline in the isolated Git-ignored `.zeenet/local/graphify/venv` from the approved lock/wheel hash. Real `pip show`, `--help`, `extract`, `query`, `explain`, and `path` outputs are recorded locally. | GF-01..GF-04 PASS locally and included in the 2026-12-20 independent review PASS; GF-05 remains blocked on the independent second member and benchmark. No product code is authorized by this partial D7 evidence. |

## D7 Graphify evaluation

- **Owner approval:** On 2026-12-19 the owner approved exact `graphifyy 0.9.118` (Apache-2.0), upstream commit `5ce8fceff41d1b636f872b6206b917ec2af7ac54`, wheel SHA-256 `f572453c275e82dcc052f6cf7fa79c0a5a14eaefab08ac9112e31edf7b9d75aa`, lock SHA-256 `4dd7753ff213ccc380df64181b2b92f3127c3af60cc2f7ac7734e43cf7a7ad13`, and local-only offline install/GF-01..GF-04 execution. GF-05 remains separately required.
- **Real evidence:** GF-01 verifies provenance, isolation, and a real two-file graph with query/explain/path. GF-02 records real CLI query/explain/path for a fixed-revision current-state dashboard task with input IDs, code sections, two historical skill references, and data/API/UI/ACL impact. GF-03 records clean inputs/artifacts, synthetic dirty-probe rejection with clean control, sensitive-environment stripping, and a loaded network guard with no external transfer attempted. GF-04 rejects a stale graph after a file change, refreshes it, verifies the new path, and records relation diffs and pre-merge control.
- **Remaining blocker:** GF-05 requires a second member with no prior conversation and real same-model/tokenizer with-graph versus without-graph comparison over 17 design skills and `H01`-`H06`. That has not happened; no benchmark data or `.zeenet/reports/Graphify.json` was fabricated. Independent review on 2026-12-20 returned PASS for the local GF-01..GF-04 candidate evidence only and confirmed it does not approve GF-05 or D7 completion; `graph_check.py` remains blocked solely on the missing report.
- **Row status:** `P1-02`, `P1-03`, and `P1-04` remain pending with no receipts; their required evidence includes GF-01..GF-05 and `facts.graph_sha256` from the report, which cannot exist yet. Full details and non-claims are in the [P1 Graphify evaluation report](p1-graphify-evaluation-report.md).

## UI-BASE-01 / `shadcn-admin` prerequisite preparation

- P0-17 provenance is accepted read-only from the approved archive mirror: `satnaing/shadcn-admin` v2.2.1 at commit `0217f8cb73af66f3cbf4141d5e0d00e1c5c30434`, MIT license, 247 files. At this assessment the working tree had **no `web/` directory and no `.zeenet/template/base.json`**; no template source had been copied, seeded, or installed. `web/` and `.zeenet/template/base.json` were later created through the P1-06 seeding/P1-07 install rows, which carry their own ledger receipts.
- The pinned upstream `package.json` declares direct `vite: ^7.1.11` and `axios: ^1.12.2` with no root install lifecycle scripts, and its pnpm lock `9.0` resolves banned `vite@7.1.11` and `axios@1.12.2` (including `vite@7.1.11` in peer snapshots). Banned direct/transitive versions are `vite 7.1.11`, `vite 7.3.7`, and `axios 1.12.2`.
- Read-only registry/OSV review identified compatible candidate targets `vite 7.3.8` (latest 7.x; 0 OSV findings) and `axios 1.22.0` (latest 1.x; 0 OSV findings; pulls `https-proxy-agent ^5.0.1` instead of `proxy-from-env`). No package or lockfile edit, install, build, or test was performed.
- Before `P1-06` seeding and `P1-07` install, the exact upstream source was required to be seeded into an empty `web/` with `.zeenet/template/base.json` and empty initial diff; transitive install scripts and the lock reviewed, banned versions replaced and removed from the final lock, sample external integrations such as Clerk disabled, and the result scanned/tested with real evidence. Those rows were subsequently completed and accepted with their own ledger receipts; see the [P1 dependency review](p1-dependency-review.md).

## P1-01 capacity status

The owner approved the pre-load local plan, resource ceilings, load scenarios, acceptance thresholds, stop conditions, and `0 USD/hour` local incremental cost on 2026-12-19 before measurement. The bounded local run then completed with all checks passing: unchanged container ceilings of `1.50` CPU and `592 MiB` total, idle/load CPU and memory, `/healthz` and `/` throughput with p95/p99, `pgbench` SELECT throughput/latency, Redis operations/p95/p99/memory/evictions, disk floor, and container health all passed. The stack was stopped afterward and named volumes were preserved. Exact measurements, tooling-defect note, reproduction commands, and non-claims are in the [P1-01 capacity report](p1-01-capacity-report.md). Independent review returned PASS with no blocking defects on 2026-12-20, and `P1-01` was accepted 2026-12-20 with non-blocking observations recorded; acceptance covers bounded local Docker test-profile capacity measurement only.

## P1 row status and next steps

- **P1 rows:** `P1-01` was accepted 2026-12-20 for bounded local capacity measurement only; `P1-05`..`P1-13` were subsequently accepted with their own receipts; `P1-02`..`P1-04` and `P1-14` remain `pending` (current status only in `plan-status.json`).
- **Next work (historic start assessment):** `P1-02`..`P1-04` cannot be accepted before GF-05 and the real Graphify report; the Laravel/UI foundation rows `P1-05`..`P1-13` were subsequently implemented and accepted with their own receipts under the bounded local-comparison amendment (without granting formal GF-05/D7); `P1-14` staging publication stays deferred to pre-official-release.
- **Independent acceptance:** later rows still require their own genuine required evidence and independent review before any receipt is added.

## Non-claims

Except for acceptances recorded with their own receipts in [`plan-status.json`](plan-status.json), this assessment creates no Laravel/product code, Composer lock, migrations, `web/` seed, template receipt, package/lock dependency change, `.zeenet/reports/Graphify.json`, GF-05 benchmark, UI artifact, VPS/second-device evidence, GitHub/CI mutation, external provider contact, or plan-row acceptance by itself. All pending P1 rows remain pending until their own required evidence and independent acceptance are recorded in [`plan-status.json`](plan-status.json).
