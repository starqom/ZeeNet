# P1 Start Readiness Assessment (Local Docker Scope)

## Status

**P1 entered 2026-12-19 in local Docker scope after `P0-LDG-01` acceptance.** This is a read-only environment and prerequisite assessment; it accepts no P1 row. All 14 P1 rows remain `pending` with `receipt: null`, current counts remain **118 total / 7 accepted / 111 pending**, and the dashboard derives current task `P1-01`. No Laravel skeleton, Composer lock, product code, Graphify installation, UI template seeding, or dependency change was created by this assessment.

## Environment and runtime observations

| Area | Observed (2026-12-19, read-only) | Prerequisite status |
|---|---|---|
| Docker and Compose | Docker Server `29.6.1`; Docker Compose `v5.3.0`; local P0-04 test-profile containers `zeenet-test-nginx-1`, `zeenet-test-app-1`, `zeenet-test-postgres-1`, `zeenet-test-redis-1` are stopped (`Exited (0)`, about 14 hours before inspection) with named volumes `zeenet-test_postgres_data` and `zeenet-test_redis_data` retained; local images from P0-04 and P0-11 (`zeenet/php-fpm:8.5.14-p0.4`, `zeenet/php-fpm:8.5.14-p0.11-40eb10b9d67d`) are present. No container was started or stopped and no volume was removed. | Docker path available and preserved. P1-01 resource/load measurements and p95/p99/cost ceilings are not yet measured or approved. |
| PHP and Composer | Host PHP `8.3.30` CLI (ZTS x64) meets the architecture minimum `PHP >= 8.3`; host modules include `curl`, `mbstring`, `openssl`, `PDO`, `pdo_mysql`, `pdo_sqlite`, and `zip`, but host does not list `pdo_pgsql` or `redis`. Composer is not available on the host PATH. P0-03 accepted evidence recorded a transient `composer:2` container probe (`PHP 8.5.14`, Composer `2.11.4`, diagnostics exit 0); no persistent Composer installation exists. P0-11's accepted local runtime image provides `PHP 8.5.14` with `PDO`, `pdo_pgsql`, and `redis` verified and without `xdebug`/`pcov`. | Laravel/Composer workflow not yet established. Do not install Laravel/product code before D7 Graphify evidence; P1-05 remains pending. |
| Frontend and collaboration CLI | Node `v24.18.0`, npm `11.16.0`, pnpm `12.23.0`, Corepack `0.35.0`, Git `2.56.0.windows.4`, GitHub CLI `2.104.0`, Python `3.14.4` (`py -0p` lists only Python 3.14 variants). | Frontend tooling exists read-only; compatibility with the upstream template lock and replacement dependency review is not yet validated. Python 3.12 is not installed for the candidate Graphify wheelhouse (below). |

## D7 Graphify evaluation (read-only candidate inspection)

- The outside-Git archive contains `graphify/graphify.lock` (SHA-256 `4dd7753ff213ccc380df64181b2b92f3127c3af60cc2f7ac7734e43cf7a7ad13`) with 34 locked packages and `graphify/wheelhouse/` with 34 wheels. Every present wheel SHA-256 appears in the lock (the lock also contains hashes for other platforms not present in this Windows wheelhouse), and the archive manifest records `34/34` wheel zip integrity and `0` unused wheels.
- Candidate `graphifyy==0.9.118` wheel SHA-256 is `f572453c275e82dcc052f6cf7fa79c0a5a14eaefab08ac9112e31edf7b9d75aa`, matching the lock. Read-only wheel metadata reports `License-Expression: Apache-2.0`, repository `https://github.com/Graphify-Labs/graphify`, and `Requires-Python: <3.15,>=3.11.5`.
- The inspected lock, archive manifest, and wheel metadata do not establish or record the exact upstream commit, and owner approval of the exact distribution version, license, upstream commit, and wheel hash is not recorded. `graphifyy 0.9.118` therefore remains only a **candidate**.
- The wheelhouse contains `cp312` Windows binary wheels for `numpy 2.5.5`, `pyyaml 6.0.5`, `rapidfuzz 4.0.0`, and `tree_sitter 0.25.2`, while the host provides only Python `3.14.4`. Offline hash-checked installation (`--no-index --only-binary=:all: --require-hashes`) is therefore not prepared on the current host; no installation or test run was attempted.

**D7 status:** blocked/not yet evidenced. No Graphify install, run, graph, `.zeenet/reports/Graphify.json`, GF-01..GF-05, or H01..H06 evidence exists. P1-02..P1-04 remain pending with no receipts. Unblocking requires the owner-approved exact distribution facts (version, license, upstream commit, wheel hash), an approved local-only compatible Python/wheelhouse environment, real isolated installation and execution, and independent review; missing owner decision is not an exemption.

## UI-BASE-01 / `shadcn-admin` prerequisite preparation

- P0-17 provenance is accepted read-only from the approved archive mirror: `satnaing/shadcn-admin` v2.2.1 at commit `0217f8cb73af66f3cbf4141d5e0d00e1c5c30434`, MIT license, 247 files, no install lifecycle scripts. The working tree currently has **no `web/` directory and no `.zeenet/template/base.json`**; no template source was copied, seeded, or installed.
- Read-only inspection of the pinned upstream source shows `package.json` declares `shadcn-admin` 2.2.1 with direct `vite: ^7.1.11` and `axios: ^1.12.2`, `packageManager: null`, and `pnpm-lock.yaml` lockfile 9.0. The lock resolves banned `vite@7.1.11` and `axios@1.12.2`, and also references `vite@7.1.11` in peer snapshots of `@tailwindcss/vite@4.1.14`, `@tanstack/router-plugin@1.132.51`, and `@vitejs/plugin-react-swc@4.1.0`. UI-BASE-01 bans `vite@7.1.11`, `vite@7.3.7`, and `axios@1.12.2`.
- No replacement versions have been selected or approved, and no dependency or lockfile edit was performed. Before any seeding/install, P1-06/P1-07 require the actual upstream source seed into an empty `web/` with `.zeenet/template/base.json` and empty initial diff evidence, install-script/lock review, exact reviewed compatible replacements for all banned direct/transitive versions, and a final lock containing none of them. P1-08 baseline capture and the UI-BASE-01 screenshot/review evidence also remain pending.

## P1 row status and next steps

- **P1 rows:** P1-01..P1-14 are all `pending` with no receipts; none is accepted or claimed complete.
- **Current step:** P1-01 environment/resource assessment has begun with the observations above; resource ceilings, idle/load measurements, p95/p99, and cost/approval remain outstanding.
- **Parallel prerequisite work:** P1-02..P1-04 may continue read-only evaluation/preparation, but Graphify installation and GF/H evidence are blocked until D7 owner approval and a compatible offline Python environment are available. Laravel setup (P1-05) remains blocked behind the D7 hard gate before product code; `shadcn-admin` seeding/install (P1-06/P1-07) remains blocked behind UI-BASE-01 dependency review and replacement. P1-14 staging publication stays deferred to pre-official-release.

## Non-claims

This assessment creates no Laravel/product code, Composer lock, migrations, containers, Graphify installation or report, `web/` seed, template receipt, dependency change, UI artifact, VPS/second-device evidence, GitHub/CI mutation, or external provider contact. All P1 rows remain pending with no receipts.
