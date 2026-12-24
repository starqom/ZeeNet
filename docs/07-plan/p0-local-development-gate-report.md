# P0 Local Development Readiness Gate (`P0-LDG-01`)

## Status

**ACCEPTED 2026-12-19 — owner-approved 2026-12-19; independent read-only review verdict PASS recorded.** This report defines the independent P0 local-development readiness gate required by the owner's 2026-12-19 sequencing decision. The owner explicitly approved the local-Docker-first structure and `P0-LDG-01` for local development; an independent read-only reviewer with no authorship role reviewed the evidence at revision `eee1def1b369412b40bb2e12db991f4146936220` and returned **PASS** with no blocking findings. The gate acceptance itself changed no plan row status: P1 entered in local Docker scope on 2026-12-19 with `active_phase = "P1"`, and at gate acceptance all 14 P1 rows were `pending` with `receipt: null`. Later, on 2026-12-20, `P1-01` was separately accepted for its bounded local Docker test-profile capacity measurement only after independent read-only review PASS; subsequent P1 acceptances are recorded only in `plan-status.json`, each with its own receipt.

The machine-readable status is stored only in [`plan-status.json`](plan-status.json) under `development_gate`; this report is the human-readable evidence record and must not become a parallel status source. Current plan counts live only in `plan-status.json`; at gate acceptance on 2026-12-19 they were 118 total / 7 accepted / 111 pending / 5.93%, and later dates carry their own ledger counts (never copy prose snapshots as current).

## Acceptance record

| Field | Value |
|---|---|
| Gate ID | `P0-LDG-01` — Local Docker Development Readiness Gate |
| Gate status | **`accepted`** (2026-12-19) |
| Owner approval | **Approved 2026-12-19** — explicit approval of the local-Docker-first structure and `P0-LDG-01` for local development |
| Independent review | **PASS 2026-12-19** — independent read-only reviewer in an isolated context, no authorship role, no file modification, no Docker/VPS/Git mutation |
| Reviewed revision | `eee1def1b369412b40bb2e12db991f4146936220` (`HEAD = origin/main`, clean worktree before review) |
| Acceptance scope | Local Docker/test profile and synthetic data only; no VPS, registry, GitHub mutation, second device, or external provider |
| Effect on plan rows at gate acceptance | None; the gate accepted no plan row. P1 entered in local Docker scope with P1-01..P1-14 pending and no receipts at entry (subsequent P1 acceptances are recorded only in `plan-status.json`, each with its own ledger receipt) |
| Deferred gates | Not waived; VPS/second-device/Phase B/D6/D7/UI-BASE-01 gates remain in force where applicable |
| Non-blocking review observations | Stale owner-approval wording corrected; ignored dashboard artifact regenerated from the single status source; P0-14/P0-16 retained-transcript traceability note acknowledged (local candidate evidence remains bounded and both rows stay pending); starting-SHA citation replaced by reviewed revision |
| Publication verification | Clean, synced, secret-free publication verified after the acceptance record was pushed to `main` (see delivery gates and final commit status) |

## Owner sequencing decision

Recorded 2026-12-19 in [ADR-0002](../02-architecture/adr-0002-local-docker-development-first.md):

- Development continues on local Docker until the final stage.
- VPS provisioning, real deployment, restore/failure, and staging publication move to pre-official-release.
- Second-device handoff is suspended until the next developer joins.
- External dependencies must not block local development.
- The local readiness gate must be independently defined and accepted before P1 starts.
- No unperformed test may be accepted.

This gate is deliberately independent of VPS, GitHub server-side enforcement, a second member/device, and live provider access. Those remain deferred external gates with their own evidence requirements.

## Gate criteria and evidence

| # | Criterion | Final status | Evidence |
|---:|---|---|---|
| 1 | Repository synchronized with `origin/main`, clean worktree, valid secret-free publication | **PASS** | Reviewed revision `eee1def1b369412b40bb2e12db991f4146936220` had `HEAD = origin/main`, a clean worktree, `git diff --check` clean, `tools/zn_ops.py scan --all` PASS (`80` files, `0` findings), and `567` relative Markdown links with `0` missing. Final clean/synced/secret-free publication is re-verified after the acceptance record is committed and pushed. |
| 2 | P0-03 toolchain and P0-04 local Docker test stack are available and healthy | **PASS (accepted evidence)** | P0-03 and P0-04 are accepted rows with independent review receipts in `plan-status.json`; reports: [P0-03](p0-03-execution-report.md), [P0-04](p0-04-execution-report.md). Docker Server `29.6.1` and Compose `v5.3.0` are available; the local test-profile containers are stopped after verification with named volumes `zeenet-test_postgres_data` and `zeenet-test_redis_data` retained outside Git. No always-running or VPS service is claimed. |
| 3 | Local immutable-image release pipeline and manifest verification are usable | **PASS (accepted local scope)** | P0-11 accepted local pipeline and one local non-deployed image at fixed revision `40eb10b9d67d251d7e3a5bbb69dc538c76c5bb8c`; see [P0-11 report](p0-11-execution-report.md). Independent read-only review ran `zn_release.py verify-manifest` PASS (manifest SHA-256 `ff1e30a651ef1ce77c2024faa6f00e132c17512768751e9d7169baca824289f9`), matching local image `zeenet/php-fpm:8.5.14-p0.11-40eb10b9d67d` and six PASS gates. No registry/VPS/CI/signing claim. |
| 4 | Local shift lifecycle, stop/end-shift, and unexpected-stop recovery checks pass | **PASS (local candidate)** | `tools/verify_p0_06_07.py --only lifecycle` PASS transcript in [delivery gates](../06-operations/delivery-gates-and-evidence.md): stop preserves unpublished files and leaves the writer lease untouched; end-shift refuses dirty/behind/ahead/diverged states and cleanly releases the lease; expired lock recovery marks the session `unexpected_recovered`; corrupt session fails closed. P0-06/P0-07 remain pending with no receipts. |
| 5 | Local watcher and safety-scanner checks pass | **PASS (local candidate)** | `tools/verify_p0_08_09_10.py` hermetic local fixture PASS for single-watcher lock, lease guard, debounce, affected-test/worktree/stale-base blocks, receipt/push, synthetic secret/sensitive-data negatives, safe-template positive, and dashboard refresh. Direct `tools/zn_ops.py scan --all` PASS. Real GitHub/CI/VPS enforcement is not claimed; P0-08/P0-09 remain pending with no receipts. |
| 6 | Local synthetic backup/restore, Redis protection, restart persistence, controlled release failure, and rollback checks pass | **PASS (local candidate)** | `tools/verify_p0_14_16.py` implements real Docker Compose test-profile checks matching the retained transcript in [delivery gates](../06-operations/delivery-gates-and-evidence.md): PostgreSQL dump/restore with negative refusals and destructive-loss restore; Redis AOF/noeviction/auth check, RDB snapshot, isolated restore; restart persistence; unhealthy-candidate automatic restoration; stale/no-op/stale-state refusals; healthy rollback with data intact. The read-only reviewer inspected the verifier/transcript and corroborated stopped containers, retained volumes, and both images; the Docker-mutating verifier was not rerun during review. P0-14/P0-16 remain pending/deferred. |
| 7 | Persian A4 dashboard derives from the single status source and shows gate/deferred scope | **PASS (local candidate)** | The generator reads rows, ticks, percentage, active step, and `development_gate` only from `plan-status.json`, plus blocker labels from the canonical gaps register. At gate acceptance, `tools/zn_ops.py dashboard --offline` generated ignored output under `.zeenet/local/dashboard/` with 12 phases, 118 tasks, 7 accepted, 111 pending, 5.93%, active phase `P1` and current task `P1-01`, separate local/GitHub/VPS cards with VPS literal `Unknown`, the accepted gate section (owner approval and independent review recorded), and deferred external gates. The generator derives displayed counts from `plan-status.json`; later acceptances are reflected only in the ledger, not by editing this historical gate snapshot. Output is ignored and is not a parallel status source. |
| 8 | Owner approval and independent acceptance review are recorded | **PASS** | Owner approval was recorded 2026-12-19 in `development_gate.owner_approval` and matching documents. Independent reviewer verdict **PASS** was returned 2026-12-19 against revision `eee1def1b369412b40bb2e12db991f4146936220` with no blocking findings; it is recorded in `plan-status.json` (`status: accepted`, `independent_review: accepted`, `independent_review_verdict: PASS`) and this acceptance record. The author did not self-approve; the reviewer had no authorship role. |

## Local evidence boundary

The local candidate checks above prove only local Docker/fixture behavior. They do **not** prove:

- real VPS provisioning, TLS, firewall, SSH, deployment, host recovery, or host capacity;
- real staging publication or a real versioned health endpoint on a VPS;
- GitHub server-side push rejection, required PR/status checks, lease validation in CI, or organization MFA;
- a real second member/account/device viewer or unauthorized-push test;
- live provider contracts, live SMS/payment behavior, or production readiness;
- registry publication, CI execution, image signing/SBOM, or cross-environment reproducibility.

The rows accepted by or before this gate retain only their recorded scopes: P0-01/P0-02 documentation and architecture; P0-03/P0-04 environment and infrastructure; P0-10 local dashboard tooling; P0-11 local pipeline and one local image; P0-17 read-only provenance. Separately, P1-01 and later P1 rows were accepted only under their own receipts in `plan-status.json` (current pending rows live only there). P0-06, P0-07, P0-08, P0-09, P0-14, and P0-16 remain pending with no receipts.

## Deferred external gates

These gates are deferred by owner decision and are **not** blockers for `P0-LDG-01` or local P1 work after this gate's acceptance:

| Deferred scope | Rows/artifacts | Target |
|---|---|---|
| VPS provisioning, registry/staging deployment, external health, real restore/failure, image rollback | P0-12..P0-16, P1-14, host-dependent P10 rows | Pre-official-release |
| Second-device handoff and multi-device continuity | P0-18, multi-device parts of P0-05/P0-06/P0-07 | When the next developer joins |
| GitHub Phase B protection/CI, five-developer onboarding, server-side lease enforcement, viewer/unauthorized-push evidence | P0-05/P0-09 and the [Phase B plan](../06-operations/engineering-workflow.md#consolidated-phase-b-protection-and-ci-plan) | Owner authorization; pre-release / next developer |
| D6 provider/commercial contracts and live provider access | P3+ commercial work and live operations | Before commercial implementation/live use |
| D7 Graphify evidence | P1 product code (P1-05+) | Formal D7/GF-05 remains required for formal closure and production; the 2026-12-20 local-comparison amendment later permitted bounded local P1-05..P1-13 work and acceptance without granting D7 |
| Repository visibility | Public across phases under ADR-0003 | Continuous publication checks |

D6, D7, UI-BASE-01, and all row-specific evidence requirements remain in force. Deferral does not waive them.

## P1 start condition

All P1 start conditions are satisfied and recorded:

1. The owner explicitly approved `P0-LDG-01` on 2026-12-19. — **Satisfied.**
2. An independent reviewer recorded a PASS verdict against this gate's criteria and evidence on 2026-12-19. — **Satisfied.**
3. The approval and review are reflected in `plan-status.json` and this report without changing any plan row to `accepted` unless that row's own receipt exists. — **Satisfied; no plan row status changed.**

On 2026-12-19 `P0-LDG-01` moved `active_phase` to `P1` in local Docker scope (the ledger later moved to `P2`; current phase and counts are authoritative only in `plan-status.json`). P1's own gates still applied: formal D7 Graphify, UI-BASE-01 provenance/seeding/dependency review, synthetic data only, and no live provider or production access. The owner's 2026-12-20 local-comparison amendment later allowed bounded local implementation/acceptance of P1-05..P1-13 without granting formal D7. P1-14 staging publication remains deferred to pre-official-release. Initial P1 environment assessment and prerequisite preparation are recorded in the [P1 start readiness assessment](p1-graphify-evaluation-report.md#consolidated-p1-start-readiness-assessment). At gate acceptance all P1 rows were pending; later P1 acceptances are recorded only in `plan-status.json`, each requiring its own evidence and independent acceptance.

## Independent review checklist

- [x] `HEAD` equals `origin/main`; worktree is clean; no local state or secrets are tracked (`eee1def...`; `scan --all` and links PASS).
- [x] At gate acceptance, plan counts and accepted receipts in `plan-status.json` matched 118/7/111 and no unperformed row was accepted (later counts are recorded only in `plan-status.json`).
- [x] P0-03/P0-04/P0-10/P0-11/P0-17 receipts and reports support only their stated scopes.
- [x] Lifecycle transcripts and local watcher/scanner/recovery transcripts are bounded as local candidate evidence; P0-14/P0-16 verifier/transcript match and Docker state corroborates the recorded bounded run (retained standalone transcript remains a non-blocking traceability improvement).
- [x] Dashboard is generated from `plan-status.json` plus the canonical gaps register and contains no parallel status file.
- [x] Gate is `accepted` with owner approval recorded 2026-12-19 and the independent PASS verdict recorded 2026-12-19; P1 entered in local scope with all rows pending at entry (P1-01 later separately accepted 2026-12-20 for bounded local capacity measurement only); G-18 closed.
- [x] Deferred VPS, second-device, GitHub Phase B, D6 and D7 gates are explicitly listed and not waived.
- [x] No test was performed only in a document or simulated as real VPS/GitHub/second-device evidence.

## Non-claims

This gate acceptance accepts only `P0-LDG-01` for local Docker/test scope and permits P1 to begin in that local scope. It does not accept any pending plan row, claim real VPS deployment, publish an image, apply GitHub/CI settings, onboard a second member/device, install Graphify, seed the UI template, or contact an external provider. The separate 2026-12-20 P1-01 acceptance is recorded only in [`plan-status.json`](plan-status.json) for bounded local Docker test-profile capacity measurement and does not alter this gate's scope. D7 Graphify, UI-BASE-01 seeding gates, deferred external evidence, and all row-specific acceptance receipts remain required.

## Consolidated Local infrastructure review — 2026-12-20

<a id="consolidated-p0-local-review"></a>

Historical record; its dates, status and non-claims describe that original round. The current ledger and engineering workflow govern.  [Original version before consolidation](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/07-plan/p0-local-review.md).

Based on main 025dad704dcab3a6505bde27405dc78b36c33775. Independent read-only review covered the development port, watcher corrections, progress display and public visibility policy. The initial review found incomplete merge detection and missing HTTP tests. Both were fixed and the follow-up review passed.

| Scope | Observed | Remaining work |
|---|---|---|
| P0-05 | Owner login, one admin, public repository, enforced admins and linear history, force push and deletion disabled. Secret scanning and push protection enabled. | Real second member, MFA evidence and server-side lease enforcement deferred. |
| P0-08/09 | Local watcher fixtures, staged scanning, lost session and merge rejection passed. Scan of 46 reachable local commits covered 548 path/blob pairs with no text findings. Five historical WebP assets were not inspected visually. | Recheck after history changes. Independent CI and remote rejection evidence remain open. |
| P0-10 | Dashboard computes P0 through P3 and overall acceptance separately using only plan-status.json. | No additional row receipts. |
| P0-04/14/15/16 | Docker profiles validated. Development exposed only 127.0.0.1 port 8282. Test HTTP, dependency checks, headers, resource limits and synthetic PostgreSQL and Redis markers across stop/start and restart passed in infra/verify.sh. Markers removed, test volumes retained and test stack stopped. | No VPS, TLS, timed external rollout or production recovery claim. |

The local gate remains in effect. No external task was marked accepted.
