# P1 Dependency Review — Banned Vite/Axios Versions and Safe Candidates

## Status

**Read-only dependency review completed 2026-12-19 and included in independent review PASS on 2026-12-20; no package install, package/lock edit, template seed, or UI work was performed in that review.** The approved upstream `satnaing/shadcn-admin` source remains the only authorized UI base. Historical review-state statements below describe the pre-install snapshot (before seeding); P1-06/P1-07 and later P1 rows were subsequently accepted with their own receipts in `plan-status.json`, which is the only source for current status.

| Field | Value |
|---|---|
| Related rows | `P1-06` (authentic upstream seed), `P1-07` (install-script/lock review and banned-version replacement) |
| Pinned upstream | `satnaing/shadcn-admin` v2.2.1, commit `0217f8cb73af66f3cbf4141d5e0d00e1c5c30434`, MIT license; provenance accepted read-only in `P0-17` |
| Upstream lock inspected | `pnpm-lock.yaml`, lockfileVersion `9.0`; root `packageManager` field is absent |
| Banned direct/transitive versions | `vite 7.1.11`, `vite 7.3.7`, `axios 1.12.2` |
| Local source state | No `web/` directory; no `.zeenet/template/base.json`; no install/build output |

## Upstream facts

- The pinned commit's `package.json` declares `shadcn-admin` version `2.2.1` with direct `vite: ^7.1.11` and `axios: ^1.12.2`. Its scripts are `dev`, `build`, `lint`, `preview`, `format:check`, `format`, and `knip`; the root package has no `preinstall`, `install`, `postinstall`, or `prepare` lifecycle script. Transitive install scripts still require review before any install.
- The pinned lock resolves banned `vite@7.1.11` and `axios@1.12.2`; it does not contain `vite@7.3.7`. `vite@7.1.11` also appears in peer snapshots of `@tailwindcss/vite` `4.1.14`, `@tanstack/router-plugin` `1.132.51`, and `@vitejs/plugin-react-swc` `4.1.0`. `axios@1.12.2` pulls `follow-redirects 1.15.9`, `form-data 4.0.4`, and `proxy-from-env 1.1.0`.
- The upstream app source is preserved as the genuine base; no parallel shell, lookalike, reimplementation, or sample external integration is authorized. The pinned sample Clerk integration must be disabled/reviewed before any install/run per UI-BASE-01.

## Safe candidate evaluation (read-only)

Registry metadata and OSV queries were checked read-only on 2026-12-19. These were candidate replacement targets at review time and are **not a claim that they were installed or lock-resolved by this review**; the later controlled P1-06/P1-07 work completed seeding, dependency replacement, lock generation, and acceptance with its own receipts in `plan-status.json`.

| Package | Banned versions | Candidate | Candidate facts | Banned-version facts |
|---|---|---|---|---|
| `vite` | `7.1.11`, `7.3.7` | **`7.3.8`** (latest 7.x at review) | MIT; satisfies the upstream `^7.1.11` range; declared engines `node ^20.19.0 \|\| >=22.12.0`; 0 OSV findings | `7.3.7` has 1 OSV advisory (`GHSA-p4f5-76q4-ffq7`); `7.1.11` is explicitly banned by policy |
| `axios` | `1.12.2` | **`1.22.0`** (latest 1.x at review) | MIT; satisfies the upstream `^1.12.2` range; 0 OSV findings; depends on `form-data ^4.0.6`, `follow-redirects ^1.16.2`, and `https-proxy-agent ^5.0.1` (removes `proxy-from-env`) | `1.12.2` is explicitly banned and has 32 OSV advisories at review |

The candidate versions are compatible with the upstream declared direct ranges. Peer compatibility is not assumed final: `P1-07` must prove actual resolution, generate the lock safely from the reviewed source, scan the final lock, and demonstrate that none of the banned versions remain direct or transitive before install/run.

## What remains gated

- **`P1-06`:** seed the actual fixed upstream source into an empty `web/` only after prerequisites are ready, with `.zeenet/template/base.json` and empty initial diff evidence. No seed happened in this review.
- **`P1-07`:** before any install/run, review transitive install scripts and the lockfile, replace all banned direct/transitive versions with exact reviewed compatible versions (candidate targets above, subject to final resolution), safely generate and scan the final lock, disable sample Clerk/external integrations, document first-run safety/compatibility diffs, and produce real command output and independent review evidence.
- At review time no dependency installation, lockfile edit, `package.json` edit, `web/` creation, build, browser run, or screenshot evidence existed yet, and `P1-06`, `P1-07`, and later P1 UI rows were pending. Those rows were subsequently completed and accepted with their own receipts in `plan-status.json`.

## Non-claims

This review records compatible candidate versions and upstream facts only. It does not claim a clean final lockfile, completed dependency replacement, installation, build, runtime compatibility, UI fidelity, vulnerability-free software, `P1-06`/`P1-07` acceptance, or authorization to copy or install the template.
