# Delivery Gates and Evidence

## Purpose and authority

This document is the canonical control sheet for hard gates, acceptance evidence, team execution rules, and non-claims. It governs how a plan row may move from `pending` to `accepted`. A plan row is not accepted because a document exists, a tool ran once, or an agent claims success.

**Primary sources:** `owner-decisions/DECISIONS.md`, `owner-decisions/EXEC-02.md`, `owner-decisions/docs_addendum/09_Template_First_FA.md`, `owner-decisions/docs_addendum/Graphify_FA.md`, `v5-kit/OpenCode_Rebuild_FA.txt`, `v5-kit/PLAN.json`, `v5-kit/REBUILD_FA.md`.

Historical provenance sources (not active evidence or instructions): `rc11-final/Architecture_FA.md`, `rc11-final/Audit_Register_FA.md`, `rc11-final/CHANGELOG_FA.md`, `rc11-final/Change_Diff_FA.md`, `rc11-final/Data_Model_ERD_FA.md`, `rc11-final/Delivery_Verification_RC11.json`, `rc11-final/Double_Audit_Evidence_RC11.json`, `rc11-final/Execution_Roadmap_FA.md`, `rc11-final/Handoff_FA.md`, `rc11-final/INDEX_FA.md`, `rc11-final/OpenAPI_Design_RC8.json`, `rc11-final/Operation_Review_RC10.json`, `rc11-final/PROJECT_STATE.md`, `rc11-final/Quality_Gates_FA.md`, `rc11-final/README.md`, `rc11-final/Recovery_Design_RC11.json`, `rc11-final/START_HERE_FA.md`, `rc11-final/Verification_FA.md`, `rc11-final/Version_Design_RC11.json`, `rc11-final/ZeeNet_Analysis_Agents_FA.md`, `rc11-final/context-index.md`, `rc11-final/dependency_graph.json`, `rc11-final/source_manifest.json`. None of these proves V5 readiness; see [historical and superseded material](../08-analysis/historical-and-superseded-material.md).

## Current baseline status (2026-12-18)

| Item | Status |
|---|---|
| Plan generation | `laravel-docker-vps-01` (`zeenet-plan-v5`) |
| Total rows / accepted / pending | `118` / `4` / `114` (P0-01, P0-02, P0-03, and P0-04 accepted) |
| Active phase | `P0` |
| P0-01 | **Accepted** 2026-12-18 — independent review PASS after fixes (two rounds); receipt in `plan-status.json` |
| P0-02 | **Accepted** 2026-12-18 — [ADR-0001](../02-architecture/adr-0001-v5-platform-architecture.md) independent review PASS with no defects; receipt in `plan-status.json` |
| P0-03 | **Accepted** 2026-12-18 — environment validation independent review PASS after fixes (two rounds); receipt in `plan-status.json`, report in [P0-03 execution report](../07-plan/p0-03-execution-report.md) |
| P0-04 | **Accepted** 2026-12-18 — minimal Docker Compose infrastructure baseline independent review PASS after fixes (two rounds); receipt in `plan-status.json`, report in [P0-04 execution report](../07-plan/p0-04-execution-report.md) |
| P0-05 | **Pending** — [access policy](../00-governance/repository-access-policy.md), shared [writer-lease workflow](../06-operations/writer-lease-workflow.md) and tooling, local deterministic lease verification PASS, and read-only GitHub capability snapshot recorded in the [P0-05 report](../07-plan/p0-05-execution-report.md); real second-member viewer test, unauthorized-push rejection, five-developer onboarding/MFA, and server-side protection remain blocked; no receipt |
| D6 | Unresolved; reconstructed contract remains `release-ready=false` |
| D7 Graphify | Not installed/run/evidenced; mandatory before product code |
| UI-BASE-01 template provenance | Pending (P0-17); no seed/UI work yet |
| Host VPS / second-device evidence | Unavailable (P0-12..P0-16, P0-18) |
| Private-before-P4 transition | Not executed/evidenced; repo currently public with refined-only guardrail |
| Docker services/product code/Laravel/agents | P0-04 minimal Compose infrastructure baseline exists under `infra/` (Nginx, PHP-FPM, PostgreSQL, Redis; private data network; named volume definitions; no public database ports). Local verification-profile containers are stopped and two named volumes remain outside Git; no Laravel/product code or agent definitions exist. P0-05 adds only governance docs and standard-library lease/probe tools under `tools/`; it creates no remote lease branch and changes no GitHub settings |

## Acceptance model and status vocabulary

- **Statuses:** only `pending`, `working`, `blocked`, `accepted` for plan rows. The machine gate is authoritative for counts and checkmarks; percentages are calculated only from accepted rows.
- **Single sources:** `PLAN.json` is the authoritative plan; new state lives under `.zeenet/state/`; generated HTML/Markdown/brief derive from that source. Do not edit status in presentation docs.
- **Stable identity:** each row keeps a stable ID/generation key. Legacy ticks, receipts, IDs, scores, screenshots, or test counts never carry into V5.
- **Acceptance definition:** a row may be accepted only when its required evidence exists for the exact revision, matches the required hash/log/artifact, and has an independent reviewer/supervisor/governance vote recorded through the machine gate. The author cannot approve their own work. All prior rows and the phase gate must be accepted before the next phase starts.
- **No fake marks:** never pre-tick, copy old receipts, claim a command works before it is built/tested, or present a plan row as accepted from documentation alone.
- **Four-line reporting:** every status update uses **Result / Evidence / Blocker / Next step**, including result, SHA or evidence reference, blocker, and next step.
- **Historical evidence reset:** all old RC11 evidence, checkmarks, scores, receipts, reconstructed operation/catalog approvals, and verification artifacts are historical only. The V5 generation began at 118 pending / 0 accepted; current acceptance counts live in `docs/07-plan/plan-status.json`.

## Hard gates

### D6 — commercial and API contract

- The reconstructed OpenAPI/catalog has 159 historical operations; **all are `release-ready=false`**, not the original contract, not approved, and not a license to implement. D6 remains unresolved (G-02).
- Commercial implementation from P3 onward and any provider operation require owner resolution per operation (or approved contract set), a real provider catalog/capability contract, and independent D6 evidence. Proposed historical operation/table names are not final.
- Provider numeric delivery mapping, contract groups, refund policy data, tariffs, plans, and entitlements must be approved before live/financial use. Base commercial values are archive-only; exact rates are configured securely, never copied to public docs.

### D7 — Graphify gate (mandatory before product code)

**Status:** `graphifyy` `0.9.118` is only a **candidate**. No Graphify install, run, report, or benchmark exists yet (G-03). D7 is a hard gate before product code (including P1-02..P1-04 and later implementation); missing tool/approval/evidence blocks that part and cannot be waived by starting code anyway.

**Installation and privacy rules:**

- Owner approves the exact Python distribution version, license, upstream commit, and wheel hash. No floating version, automatic installer, or unapproved package source.
- Use an offline locked wheelhouse outside Git with hashes; isolated virtual environment; install with `--no-index --only-binary=:all: --require-hashes`; record `pip show graphifyy`, `--help`, and `python -B tools/graph_check.py --fingerprint`.
- Run local-only. Inputs are reviewed source copies/public guides with real data, secrets, env files, logs, KYC, backups, and user data stripped. No external models or external transfer are permitted for Graphify evidence. Raw inputs/outputs/cache/log stay local.
- Fingerprint covers only `SCOPES`/`TYPES` text files normalized to LF and excludes evidence/handoff/graph outputs.

**Acceptance evidence GF-01..GF-05:**

| ID | Evidence required |
|---|---|
| GF-01 | Approved version/license/upstream hash verified; isolated offline install with hash-checked wheelhouse; small 2-file graph built and queried through the real CLI |
| GF-02 | For a current-state task, record search/explain path, commit/time, referenced sections, 1-3 relevant skills, and assessed impact on data/API/UI/ACL |
| GF-03 | Evidence that sensitive data was stripped from input, output, cache, and logs and that no external transfer occurred |
| GF-04 | Stale graph rejected after a test file change; refreshed graph matches the new path; record relation diffs, critical-path tests, and pre-merge control result |
| GF-05 | A second member with no prior conversation compares 17 skills and six exercises `H01-H06` on the same model/tokenizer with and without the graph; record correctness, indexing cost, and per-run usage separately |

**Exercises `H01-H06`:** duplicate refund; response interruption after send; permission revocation; 320 px table; recovery after debit; inbox file.

**Required report and local artifacts:**

- Create `.zeenet/reports/Graphify.json` **only after** a real run passes its tests. Required fields: `package="graphifyy"`, semver `version`, 40-hex `upstream_commit`, `license`, full `wheel_sha256`, `backend="local"`, full main `revision`, ISO-8601 `at` with timezone, boolean `real`, `scope_sha256` from the fingerprint, `checks` object for GF-01..GF-05 each with `passed` and `evidence_sha256`, and `benchmark` containing `model`, `tokenizer`, `cold_handoff`, `index_tokens`, and `tasks` H01..H06 each with `on` and `off` records (`input`, `output`, `cached` counted as part of input, `correct`).
- P1-02..P1-04 receipts require `facts.graph_sha256` equal to the LF/UTF-8-no-BOM hash of `.zeenet/reports/Graphify.json` computed with `tools.zn_checklist.digest('.zeenet/reports/Graphify.json')`.
- Each member builds their own graph under `.zeenet/local/graphify/`: `graph.json` (nodes/links or edges with `id`/`source`/`target`) and `run.json` (`version`, `revision`, `report_sha256`, `scope_sha256`, `cli_sha256`, `graph_sha256`, computed from exact executable/graph bytes). Booleans `real`, `smoke`, `query`, `privacy` may be true only for real results.
- No fake/default evidence before tests pass. Refresh fingerprint/graph/query/`run.json` after any material change and after a tool update.
- `python -B tools/graph_check.py` exits nonzero when blocked; local check validates only structure/hashes/receipts. An independent reviewer must verify attribution, raw file evidence, actual CLI output, and benchmark correctness. If Graphify/second device is unavailable, mark that part blocked and continue independent work in the same phase without skipping/overriding.

### UI-BASE-01 — template provenance and UI evidence gate

- **Pinned source:** `satnaing/shadcn-admin` v2.2.1 commit `0217f8cb73af66f3cbf4141d5e0d00e1c5c30434`. Actual upstream app source must be preserved; no parallel shell, lookalike, screenshot shell, or reimplementation. Banned direct/transitive versions: `vite 7.1.11`, `vite 7.3.7`, `axios 1.12.2`.
- **P0-17 only** verifies commit/tree/license provenance using a local Git repo/approved mirror and `tools/zn_template.py inspect`; non-matching source aborts UI work. **Seeding is P1** and requires `web/` absent/no prior seed proof, `seed`, empty initial diff check, and `.zeenet/template/base.json`; existing valid work must be preserved and ported carefully, never blind-merged or manually receipted.
- **Evidence chain:** capture actual upstream reference before changes; six real PNGs at `.zeenet/local/ui/` (`original-desktop.png`, `original-mobile.png`, `rtl-desktop.png`, `rtl-mobile.png`, `result-desktop.png`, `result-mobile.png`; desktop 1440×900, mobile 390×844, pixel ratio 1); raw images never enter Git/host/external messages. Run `diff` then `draft`, fill real `.zeenet/template/review.draft.json` fields (`commit`, `web_digest`, `delta`, `screenshots`, per-file changes, `components` for layout/header/sidebar/dashboard/table/theme/ui with actual `used_by`, reason/scope), and write a Markdown evidence report with full `web_digest`, build output, import chain, browser result, diff table, tests, exceptions, and two-role review.
- **Independent review:** QA and police PASS votes must be genuine and independent; move the approved draft to `.zeenet/template/review.json`. Verify with `python tools/zn_template.py verify` and `verify --local`; source changes invalidate prior reports. Show `index.html` -> React root/router -> authenticated layout -> active components, and run the Header no-op marker control to observe it in the active DOM before removing the marker. Details are in [UI and UX standards](../05-ui/ui-and-ux-standards.md).
- **Limits:** the marker control alone does not prove visual correctness, execution chain, reviewer honesty, image validity, package security, or server performance. QA must show real source running in the user-visible page before release; independent build host consumes the same digest/evidence.

### Host, staging, backup, and production gates

- **P0-12..P0-16:** real VPS is required for support Linux, Docker/Compose, restricted non-root SSH, firewall, valid TLS, measured resources, staging deployment, versioned health, real restore/fault test, and image rollback. VPS unavailable = **blocked**, not skipped or simulated (G-04). P0-10's "latest verified test version" card must remain **Unknown** until a real deployment is observed; no fake version.
- **Deployment:** immutable image/asset digests from a fixed commit, CI tests/scans/locks, staging only after test receipt and release authorization; deploy permission separate from author permission; minimal runner access; VPS gets only runtime image/files/volumes (no dev deps, secrets, agent tools). Pre-built change target ≤3 minutes is an aim, not a guarantee.
- **Backup/recovery:** encrypted off-VPS backups, real restore test, reconcile ledger/outbox; no automatic DB rollback; Redis never authoritative. Proposed RPO/RTO are not approved (G-11, G-13).
- **Production P11:** only after explicit written owner authorization for the exact release/destination, pre-release backup/restore check, manual deployment, external health verification, monitoring, and runbook handoff. Tests/CI never connect to production. No real sends or payments without specific authorization.
- **Real data/payment/SMS:** out of scope until separate written authorization; D6/provider contract/legal gates must be satisfied. Simulators do not replace real acceptance tests where real external validation is required.

### Repository visibility gate

- Current status is **public** for refined public-safe material only. The repository **must become private before P4** under `EXEC-02`/`09_Template_First_FA`. Before P4, execute and evidence the [private-before-P4 checklist](../00-governance/repository-visibility.md); public visibility does not relax the guardrail (C-02, G-15). Raw private docs, exact prices/gift values/costs/margins, secrets, real data, raw screenshots, backups, and local volumes are forbidden in Git.

## Team, Git, and watch rules

- Re-define ten roles from scratch for V5: `zn-conductor` (workflow/delivery), `zn-context-optimizer` (complex context/token budget only), `zn-analyst` (minimal research/dependencies/technical prompt/ADR), `zn-product-manager` (contracts/acceptance criteria), `zn-backend` (Laravel/DB/engine), `zn-frontend` (template only), `zn-frontend-qa` (UI), `zn-api-qa` (API/contract/performance), `zn-devops` (Docker/VPS/CI/Git), `zn-governance` (independent security/rules review). Reports, checklists, scores, sync, and deterministic work use Python/Git, not another agent. Do not create/install agent definitions in P0-01.
- Start each step with a brief: completed/active/remaining phases and step IDs. No repeated role calls without a delta. Only one independent relevant reviewer plus governance at security/acceptance boundaries; the author never reviews their own work.
- **Single writer lease:** records person/device/expiry and is renewable; other members are viewers while active. Use the shared `tools/zn_lease.sh` wrapper (same CLI for OpenCode, Claude Code, Codex, or shell) defined in the [writer-lease workflow](writer-lease-workflow.md); access structure and credentials are in the [repository access policy](../00-governance/repository-access-policy.md). End of shift: final SHA equals `origin/main`, brief note, stop watcher, release lease. Real second-member viewer and unauthorized-push evidence is still blocked.
- **Git safety:** shared `main` is the reference; fetch before starting, fast-forward only, clean worktree; no force-push, destructive reset, auto-stash, or deletion; stop on conflict. Git safety cannot rely only on an app lock or the cooperative lease guard: real server-side push restrictions, member training, and CI checks are required. The read-only probe in the [P0-05 report](../07-plan/p0-05-execution-report.md) shows `main` is currently unprotected, so unauthorized-push rejection is not yet evidenced.
- **Single watcher:** one watcher per active writer; 15-second debounce after edits settle; run affected lint/tests, produce receipt, commit/push valid changes. Test failure or change during build blocks publication. Push alone is not deployment.
- **Starter tooling:** build/validate `start`, `sync`, `brief`, `whoami`, `check`, `finish` with real tests on Desktop/CLI/OpenCode/Claude/Codex. Do not claim command functionality before it is built. New users always start from the new English root `README.md`; starter tools remain unbuilt beyond the P0-05 lease subset.

## Validation and non-claims for this baseline

- **P0-01 evidence (accepted 2026-12-18):** baseline SHA and recoverable archive reference; requirements list and per-document mapping; no deletion of private data. Independent review initially returned FAIL for a wrong baseline SHA, inaccurate manifest wording, basename-only provenance citations, and `.gitignore` edge cases; fixes were applied and re-review returned PASS. Receipt is recorded in `plan-status.json` and [P0-01 execution report](../07-plan/p0-01-execution-report.md).
- **P0-02 evidence (accepted 2026-12-18):** [ADR-0001](../02-architecture/adr-0001-v5-platform-architecture.md) records the Laravel/PostgreSQL/Redis/Docker/VPS architecture, modular monolith, independent SMS-engine contract and Rust replaceability, complete `satnaing/shadcn-admin` source requirement, plan generation, P0/P1 scope, D6/D7/UI-BASE-01 gates, and legacy-receipt separation. Independent review returned PASS with no defects, and the receipt is recorded in `plan-status.json`.
- **P0-03 evidence (accepted 2026-12-18):** environment validation recorded in [P0-03 execution report](../07-plan/p0-03-execution-report.md): exact host/Docker Desktop/Engine/Compose/WSL/Git/GitHub CLI/Node/pnpm/Python/OpenCode versions, resource and GitHub ADMIN access measurements, one real transient `composer:2` container run (PHP `8.5.14`, Composer `2.11.4`, diagnostics exit 0), and cleanup leaving zero images/containers/volumes/build cache. Independent review returned FAIL for four evidence defects (exposed absolute user-profile paths, Docker Desktop version typo, stale exact VM memory value, WSL runtime state wording), fixes were applied, and re-review returned PASS with no defects; receipt is recorded in `plan-status.json`.
- **P0-04 evidence (accepted 2026-12-18):** minimal Docker Compose infrastructure baseline recorded in [P0-04 execution report](../07-plan/p0-04-execution-report.md) and `infra/README.md`: one `infra/compose.yaml` with `dev`/`test`/`staging` profiles, tag+digest-pinned Nginx `1.30.9`, PostgreSQL `18.7`, and Redis `8.12.2`, locally derived PHP-FPM `8.5.14` with pinned PECL `redis-6.3.0`, internal `backend` network, loopback-only Nginx port in local profiles, named `postgres_data`/`redis_data` volumes, health-check dependency order, CPU/memory limits, log rotation, ignored file secrets, and portable lifecycle commands. Deterministic verification passed for config matrix, HTTP Nginx→PHP-FPM→PostgreSQL+Redis connectivity, direct database/Redis checks, non-root secret reads, stop/start and restart persistence, marker cleanup, and volume preservation; CPU/RAM/disk measurements are recorded (time-sensitive local snapshot). Independent review round 1 returned FAIL on native Linux secret-file readability (0600 bind-mounted files unreadable by non-root container users) plus non-blocking evidence issues; fixes set `0700` directory/`0444` generated files, added non-root read and Linux-only mode checks, narrowed Git ignore profiles, and corrected evidence wording; round 2 returned PASS with no blocking defects. Only the local verification profile was started; stack remains stopped with named volumes preserved; no Laravel/product code was added.
- **P0-05 evidence (pending, not accepted; 2026-12-18):** independent parts recorded in the [P0-05 execution report](../07-plan/p0-05-execution-report.md), with canonical [repository access policy](../00-governance/repository-access-policy.md) and [writer-lease workflow](writer-lease-workflow.md). Local deterministic verification (`./tools/verify_p0_05.sh`) passed for lease schema/public-safety, acquisition/CAS conflict, same-owner second-session denial, outside-shift holder denial, renewal, stale-base blocking and explicit re-base, release/crash retry, TTL expiry blockers, expired takeover metadata, forced break-glass lockout, concurrent race, and fail-closed corruption on a temporary local fixture. A read-only GitHub probe (`tools/probe_github_access.py`, snapshot `2026-12-18T18:26:02Z`) confirms public repository, owner-only admin, zero invitations/keys/webhooks/environments/Actions secrets/variables, unprotected `main`, zero rulesets, read-only default workflow token, and enabled secret scanning/push protection. An independent candidate implementation review returned PASS with no blocking findings, and its observations (exit-code contract, transcript verbatim, local-state robustness, probe payload handling, doc nits) were addressed before publication; this is candidate review only, not row acceptance. **P0-05 remains pending**: real second-member viewer test, real unauthorized-push rejection, five-developer onboarding/MFA attestation, and server-side protection are blocked; local cooperative lease evidence is not a substitute. No remote settings were changed and counts remain `118`/`4`/`114`.
- P0-04 leaves the local verification-profile stack containers stopped with named volumes retained outside Git; no product code, Laravel install, P0-06+ work, or production/VPS deployment exists; P0-05 independent policy/tooling deliverables exist but P0-05 remains pending. The minimal `infra/` stack is not a production readiness or security certification claim.
- D6, D7, UI-BASE-01, host/VPS, second device, private-before-P4, production authorization, legal/accounting, and the remaining 114 plan rows remain open/blocked where applicable. P0-05 remains pending (real second-member viewer and unauthorized-push evidence blocked), Laravel/product code has not started, and P1 is not authorized. See [gaps and missing items](../00-governance/gaps-and-missing-items.md) and [V5 plan](../07-plan/v5-rebuild-plan.md).
