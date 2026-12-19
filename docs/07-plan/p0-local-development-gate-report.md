# P0 Local Development Readiness Gate (`P0-LDG-01`)

## Status

**PENDING — owner approval recorded 2026-12-19; independent acceptance review is not yet recorded.** This report defines the independent P0 local-development readiness gate required by the owner's 2026-12-19 sequencing decision. The owner has explicitly approved the local-Docker-first structure and `P0-LDG-01` for local development; that approval authorizes the independent review and remains insufficient to start P1 until the review PASS is recorded. The gate is not yet accepted, no plan row is accepted by this report, and P1 has not started.

The machine-readable status is stored only in [`plan-status.json`](plan-status.json) under `development_gate`; this report is the human-readable evidence record and must not become a parallel status source. Current plan counts remain **118 total / 7 accepted / 111 pending / 5.93%**.

## Owner sequencing decision

Recorded 2026-12-19 in [ADR-0002](../02-architecture/adr-0002-local-docker-development-first.md):

- Development continues on local Docker until the final stage.
- VPS provisioning, real deployment, restore/failure, and staging publication move to pre-official-release.
- Second-device handoff is suspended until the next developer joins.
- External dependencies must not block local development.
- The local readiness gate must be independently defined and accepted before P1 starts.
- No unperformed test may be accepted.

This gate is deliberately independent of VPS, GitHub server-side enforcement, a second member/device, and live provider access. Those remain deferred external gates with their own evidence requirements.

## Gate criteria and current evidence

| # | Criterion | Current status | Evidence |
|---:|---|---|---|
| 1 | Repository synchronized with `origin/main`, clean worktree, valid secret-free publication | **PASS (local candidate)** | The change starts from `HEAD = origin/main = 37637a3dcf02cbdb5c3654111bc90b72b5f92cf1`; final publication is verified after the gate record is committed. Local safety scan, markdown-link checks, syntax checks, and `git diff --check` are required before publication. |
| 2 | P0-03 toolchain and P0-04 local Docker test stack are available and healthy | **PASS (accepted evidence)** | P0-03 and P0-04 are accepted rows with independent review receipts in `plan-status.json`; reports: [P0-03](p0-03-execution-report.md), [P0-04](p0-04-execution-report.md). |
| 3 | Local immutable-image release pipeline and manifest verification are usable | **PASS (accepted local scope)** | P0-11 accepted local pipeline and one local non-deployed image at fixed revision `40eb10b9d67d251d7e3a5bbb69dc538c76c5bb8c`; see [P0-11 report](p0-11-execution-report.md). No registry/VPS/CI claim. |
| 4 | Local shift lifecycle, stop/end-shift, and unexpected-stop recovery checks pass | **PASS (local candidate)** | `tools/verify_p0_06_07.py --only lifecycle` local fixture PASS: stop preserves unpublished files and leaves the writer lease untouched; end-shift refuses dirty/behind/ahead/diverged states and cleanly releases the lease; expired lock recovery marks the session `unexpected_recovered`; corrupt session fails closed. Transcript recorded in [delivery gates](../06-operations/delivery-gates-and-evidence.md). |
| 5 | Local watcher and safety-scanner checks pass | **PASS (local candidate)** | `tools/verify_p0_08_09_10.py` local fixture PASS for single-watcher lock, lease guard, debounce, affected-test/worktree/stale-base blocks, receipt/push, synthetic secret/sensitive-data negatives, safe-template positive, and dashboard refresh. Real GitHub/CI/VPS enforcement is not claimed. |
| 6 | Local synthetic backup/restore, Redis protection, restart persistence, controlled release failure, and rollback checks pass | **PASS (local candidate)** | `tools/verify_p0_14_16.py` local `test`-profile PASS: PostgreSQL custom-format backup/restore with destructive-loss restore and negative refusals; Redis AOF/auth/noeviction check, RDB backup, isolated restore; restart persistence; unhealthy candidate auto-restores previous healthy image; stale/no-op/stale-state refusals; healthy rollback with data intact. Named volumes retained; stack stopped. |
| 7 | Persian A4 dashboard derives from the single status source and shows gate/deferred scope | **PASS (local candidate)** | `tools/zn_ops.py dashboard --offline` generates 12 phases, 118 tasks, 7 accepted, 111 pending, 5.93%, current `P0-05`, 13 documented blockers (including G-18 for this pending gate), separate local/GitHub/VPS cards with VPS literal `Unknown`, and the `P0-LDG-01` section with pending owner-approval/independent-review status and deferred external gates from `plan-status.json`. Output remains ignored under `.zeenet/local/dashboard/`; `tools/verify_p0_08_09_10.py` checks the gate section. |
| 8 | Owner approval and independent acceptance review are recorded | **PARTIAL — owner approved; independent review pending** | Owner explicitly approved the local-Docker-first structure and `P0-LDG-01` for local development on 2026-12-19 (recorded in `development_gate.owner_approval`). No independent acceptance verdict is recorded yet; this report is authored with the change and is not self-acceptance. G-18 records the open gate. |

## Local evidence boundary

The local candidate checks above prove only local Docker/fixture behavior. They do **not** prove:

- real VPS provisioning, TLS, firewall, SSH, deployment, host recovery, or host capacity;
- real staging publication or a real versioned health endpoint on a VPS;
- GitHub server-side push rejection, required PR/status checks, lease validation in CI, or organization MFA;
- a real second member/account/device viewer or unauthorized-push test;
- live provider contracts, live SMS/payment behavior, or production readiness;
- registry publication, CI execution, image signing/SBOM, or cross-environment reproducibility.

The accepted rows retain only their recorded scopes: P0-01/P0-02 documentation and architecture; P0-03/P0-04 environment and infrastructure; P0-10 local dashboard tooling; P0-11 local pipeline and one image; P0-17 read-only provenance. P0-06, P0-07, P0-08, P0-09, P0-14, and P0-16 remain pending with no receipts.

## Deferred external gates

These gates are deferred by owner decision and are **not** blockers for `P0-LDG-01` or local P1 work after this gate is accepted:

| Deferred scope | Rows/artifacts | Target |
|---|---|---|
| VPS provisioning, registry/staging deployment, external health, real restore/failure, image rollback | P0-12..P0-16, P1-14, host-dependent P10 rows | Pre-official-release |
| Second-device handoff and multi-device continuity | P0-18, multi-device parts of P0-05/P0-06/P0-07 | When the next developer joins |
| GitHub Phase B protection/CI, five-developer onboarding, server-side lease enforcement, viewer/unauthorized-push evidence | P0-05/P0-09 and the [Phase B plan](../06-operations/phase-b-protection-and-ci-plan.md) | Owner authorization; pre-release / next developer |
| D6 provider/commercial contracts and live provider access | P3+ commercial work and live operations | Before commercial implementation/live use |
| D7 Graphify evidence | P1 product code (P1-05+) | Before product code; P1-01..P1-04 may prepare/evaluate |
| Private-before-P4 transition | P4 | Before P4 |

D6, D7, UI-BASE-01, private-before-P4, and all row-specific evidence requirements remain in force. Deferral does not waive them.

## P1 start condition

P1 may start only when all of the following are recorded:

1. The owner explicitly approves `P0-LDG-01`. — **Satisfied 2026-12-19.**
2. An independent reviewer records a PASS verdict against this gate's criteria and evidence. — **Pending.**
3. The approval and review are reflected in `plan-status.json` and this report without changing any plan row to `accepted` unless that row's own receipt exists.

Until then, `active_phase` remains `P0`, P1 remains unauthorized, and no product code, Laravel installation, UI seeding, Graphify installation, or external deployment may start.

## Independent review checklist

A reviewer should verify, without relying on this report's assertions alone:

- [ ] `HEAD` equals `origin/main`; worktree is clean; no local state or secrets are tracked.
- [ ] Plan counts and accepted receipts in `plan-status.json` match the stated 118/7/111 and no unperformed row is accepted.
- [ ] P0-03/P0-04/P0-10/P0-11/P0-17 receipts and reports support only their stated scopes.
- [ ] The lifecycle transcript and local watcher/scanner/recovery transcripts are reproducible or are accurately bounded as local candidate evidence.
- [ ] The dashboard is generated from `plan-status.json` plus the canonical gaps register and contains no parallel status file.
- [ ] The gate status is `pending`; owner approval is recorded 2026-12-19 and independent review is not yet recorded; P1 is not claimed as started; G-18 records the pending gate.
- [ ] Deferred VPS, second-device, GitHub Phase B, D6, D7, and private-before-P4 gates are explicitly listed and not waived.
- [ ] No test was performed only in a document or simulated as real VPS/GitHub/second-device evidence.

## Non-claims

This gate record does not accept `P0-LDG-01` or any pending plan row, start P1, deploy to a VPS, publish an image, apply GitHub/CI settings, onboard a second member/device, install Graphify, seed the UI template, or contact an external provider. Owner approval is recorded 2026-12-19, but the gate remains pending a genuine independent PASS verdict. Local candidate evidence and the acceptance conditions are recorded for that review.
