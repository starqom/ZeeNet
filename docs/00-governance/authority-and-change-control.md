# Authority and Change Control

## Purpose

This document defines which sources govern ZeeNet V5, how older material is treated, and what is required before a requirement or plan row can be called accepted. It protects the project from silently reviving superseded architecture, copying private material into public Git, or treating documentation as implementation evidence.

## Source precedence

When sources disagree, apply this order. A lower source never overrides a higher one.

| Rank | Source class | Files | Use |
|---:|---|---|---|
| 1 | Explicit, latest owner decisions | `owner-decisions/DECISIONS.md`, `owner-decisions/DECISIONS_FA_0.1.6.2.md`, `owner-decisions/EXEC-02.md`, `owner-decisions/docs_addendum/09_Template_First_FA.md`, `owner-decisions/docs_addendum/Capacity_FA.md`, `owner-decisions/docs_addendum/Graphify_FA.md`, the 2026-12-19 sequencing decision in [ADR-0002](../02-architecture/adr-0002-local-docker-development-first.md), plus explicit owner confirmations recorded in the [conflicts register](conflicts-register.md) | Binding product, privacy, UI-base, capacity, Graphify, scope, and sequencing decisions |
| 2 | V5 rebuild contract and plan | `v5-kit/REBUILD_FA.md`, `v5-kit/PLAN.json`, `v5-kit/OpenCode_Rebuild_FA.txt` | Target architecture (Laravel/Docker/VPS), phase order, gates, acceptance counts, execution rules |
| 3 | Retained RC11 Final requirements | `rc11-final/01` through `08`, `Global_UI_Standards_FA.md` and owner-approved clauses elsewhere, only where not superseded | Detailed domain rules, UI rules, security/capacity inputs, domain inventory |
| 4 | Historical RC11 design/control material | RC11 status, roadmap, audit, verification, changelog, handoff, manifests, reconstructed catalogs/OpenAPI/registries/JSON evidence, skill designs | Provenance and historical context only; not active instructions or acceptance evidence |

If a newer explicit owner decision conflicts with the V5 plan or an RC11 rule, the owner decision wins, and the mismatch must be recorded in the [conflicts register](conflicts-register.md). The underlying archive files are not edited.

## Status vocabulary

- **Current / active:** governing rule for V5 work.
- **Retained:** older rule that remains valid because no newer decision supersedes it. It still needs implementation and evidence before acceptance.
- **Provisional:** owner-stated default that must be reviewed before commercial launch.
- **Superseded / historical:** kept for provenance and audit only; do not implement as active behavior.
- **Reconstructed draft:** rebuilt artifact with no approval or release authority. RC11 reconstructed OpenAPI/catalogs remain `release-ready=false`.
- **Open:** undecided or conflicting; must be resolved by the named owner before dependent work.
- **Pending / accepted:** plan-row statuses only. Of 118 rows, `P0-01`, `P0-02`, `P0-03`, `P0-04`, `P0-10`, `P0-11`, `P0-17`, and `P1-01` are currently accepted with evidence receipts and 110 rows are `pending`. `accepted` requires required evidence and independent review/supervisor approval.

## What the V5 baseline changed

- The active runtime is **Laravel 13.x / PHP >= 8.3 with PHP-FPM and Nginx first, PostgreSQL, Redis, Docker Compose on a VPS, modular monolith**. Django/DRF, cPanel/Passenger, and related runtime instructions are historical.
- The SMS engine is a **replaceable, language-neutral contract**. Rust is a future option only, not part of the current phase.
- Plan generation is `laravel-docker-vps-01`: generation began at 118 pending rows / 0 accepted, and no legacy receipt counts toward acceptance. Evidence-backed acceptance is tracked in `plan-status.json`; P0-01, P0-02, P0-03, P0-04, P0-10, P0-11, P0-17, and P1-01 are accepted and 110 rows remain pending.
- Owner sequencing decision 2026-12-19 ([ADR-0002](../02-architecture/adr-0002-local-docker-development-first.md)): local Docker development continues through the final stage; VPS provisioning and real deployment testing move to pre-official-release; second-device testing is suspended until the next developer joins; external dependencies do not block local development; P1 starts only after owner approval and independent acceptance of the local-development readiness gate `P0-LDG-01`. Owner approved `P0-LDG-01` for local development on 2026-12-19, and an independent read-only reviewer returned PASS at revision `eee1def1b369412b40bb2e12db991f4146936220`; the gate was accepted 2026-12-19 and P1 entered in local Docker scope with all 14 P1 rows pending at entry; P1-01 was accepted 2026-12-20 after independent review, leaving 13 P1 rows pending. The gate is described in [the gate report](../07-plan/p0-local-development-gate-report.md); its machine-readable status is in `plan-status.json` under `development_gate`.
- Repository visibility for V5 working status is now **public** by owner confirmation, with the guardrail that the repository must become **private before P4**. See [repository visibility](repository-visibility.md).
- Older evidence, checkmarks, receipts, scores, operation approvals, and test claims remain historical only.

## Reconciliation rules

1. Cite sources by archive-relative path, matching the [source register](source-register.md). Do not rely on undocumented memory or unreferenced summaries.
2. Never publish raw owner/private material. Refined docs may state the rule and cite the source, but exact commercial prices, gift values, provider cost/margin data, credentials, personal data, and raw screenshots stay archive-only.
3. Resolve each conflict explicitly: state the older position, the newer authority, the resolution, and any remaining action. If unresolved, use `Open` and do not present the older rule as settled.
4. Keep active architecture and historical material separate. Historical module names and operation counts may be used as domain inventory, not as the active contract.
5. Do not silently edit plan status, acceptance counts, or gates. Changes require their own evidence and review.

## Acceptance and evidence rules

- **P0-01 is accepted** after independent review (initial verdict FAIL with defects, re-review PASS after fixes; receipt recorded 2026-12-18 in `plan-status.json`). Its documentation baseline is accepted evidence and creates no P1 authorization.
- **P0-02 is accepted** in [ADR-0001](../02-architecture/adr-0001-v5-platform-architecture.md) after independent review PASS with no defects (receipt recorded 2026-12-18 in `plan-status.json`). Acceptance covers architecture documentation only; no P0-03 or P1 work was started in that change.
- **P0-03 is accepted** after independent review (initial FAIL on four evidence defects, fixes applied, re-review PASS with no defects; receipt recorded 2026-12-18 in `plan-status.json` and report in [P0-03 execution report](../07-plan/p0-03-execution-report.md)). Acceptance covers environment/tooling validation only; it authorizes no P0-04, product code, or P1 work.
- **P0-04 is accepted** after independent review (initial FAIL on native Linux secret-file readability plus non-blocking evidence observations, fixes applied, re-review PASS with no blocking defects; receipt recorded 2026-12-18 in `plan-status.json` and report in [P0-04 execution report](../07-plan/p0-04-execution-report.md)). Acceptance covers only the minimal Docker Compose infrastructure baseline under `infra/`; it authorizes no P0-05, Laravel/product code, or P1 work.
- **P0-10 is accepted** after independent review PASS on the formal evidence with non-blocking documentation notes corrected (receipt recorded 2026-12-19 in `plan-status.json`). Acceptance covers the local Persian RTL A4 dashboard tooling only: statuses/rows/ticks/calculated percentage/active step (first non-accepted row) come from `plan-status.json`, blocker labels from the canonical gaps register, no duplicate status source, separate local/GitHub/VPS version cards, and the `data-version="vps"` card labeled `نسخه VPS` (staging test VPS) remains literal **Unknown** until a real deployment is observed. It does not claim real VPS deployment/version evidence (G-04 remains open), does not authorize product code or P1, and does not close G-04.
- **P0-11 is accepted** after independent review PASS on the formal evidence with non-blocking wording/hardening observations recorded (receipt recorded 2026-12-19 in `plan-status.json`). Acceptance covers the local immutable-release pipeline and one local non-deployed image only: hardened runtime Dockerfile, release lock, deterministic local fixture verification, and a local fixed-revision release/manifest recorded in the [P0-11 execution report](../07-plan/p0-11-execution-report.md). Registry publication, CI execution, VPS deployment, signing/SBOM, cross-environment reproducibility, and Git mutation are not claimed; acceptance does not authorize product code or P1.
- **P0-17 is accepted** after independent review PASS on the formal evidence with non-blocking mirror/wording/hardening observations recorded (receipt recorded 2026-12-19 in `plan-status.json`). Acceptance covers read-only upstream provenance verification from the approved local Git mirror only: pinned commit/tree/blob/license evidence, ignored witness snapshot, and banned-version notes are recorded in the [P0-17 execution report](../07-plan/p0-17-execution-report.md). No template source was copied, installed, or seeded; `web/` and `.zeenet/template/base.json` remain absent, P1 seeding remains unauthorized, and independence beyond the approved mirror is not claimed.
- **P0-05 is not accepted; it remains `pending` with `receipt: null`.** Its independent parts are recorded in the [P0-05 execution report](../07-plan/p0-05-execution-report.md): the [repository access policy](repository-access-policy.md), the shared [writer-lease workflow](../06-operations/writer-lease-workflow.md) and tooling under `tools/`, deterministic local lease verification, and a read-only GitHub capability snapshot. Real second-member viewer evidence and unauthorized-push rejection are suspended until the next developer joins and do not block `P0-LDG-01`; the row remains pending with no receipt; current counts live in `plan-status.json` (`118` total / `8` accepted / `110` pending after the P0-10/P0-11/P0-17/P1-01 acceptances).
- No plan row may be marked accepted without real evidence matching the row's required evidence field and an independent reviewer/supervisor approval.
- All new evidence uses the V5 generation. Legacy receipts, screenshots, tests, ticks, or operation approvals are not reused.
- The machine-readable gate is authoritative for counts; current counts are in `docs/07-plan/plan-status.json` (`118` total, `8` accepted, `110` pending).
- Every status report follows the four-line form: **Result / Evidence / Blocker / Next step**, including result, SHA or evidence reference, blocker, and next step.
- **`P0-LDG-01` (P0 local-development readiness gate) is accepted 2026-12-19.** Owner approval was recorded 2026-12-19 and an independent read-only review returned PASS at revision `eee1def1b369412b40bb2e12db991f4146936220`; evidence is recorded in the [gate report](../07-plan/p0-local-development-gate-report.md) and [delivery gates](../06-operations/delivery-gates-and-evidence.md). P1 entered in local Docker scope with all 14 P1 rows pending and no receipts at entry; P1-01 was accepted 2026-12-20 for bounded local capacity measurement only after independent review with non-blocking observations recorded, leaving 13 P1 rows pending; the gate does not accept any plan row or waive deferred external evidence. Initial P1 observations are in the [P1 start readiness assessment](../07-plan/p1-start-readiness-assessment.md).
- D6, D7, `UI-BASE-01`, and private-before-P4 remain hard gates as detailed in [delivery gates and evidence](../06-operations/delivery-gates-and-evidence.md). Host/VPS and second-device evidence are deferred and do not block local development or `P0-LDG-01`; D6/D7 do not block local P0 work or P1 preparation/evaluation, but remain required before product code or commercial implementation.

## Change procedure

1. Identify the governing source and whether the change is product, architecture, security, finance, UI, or execution.
2. Check the [conflicts register](conflicts-register.md) and [gaps register](gaps-and-missing-items.md) for related decisions.
3. Update the canonical refined document only; cross-link instead of duplicating rules.
4. Record any new conflict, gap, or plan-row mismatch.
5. Run public-safety checks before committing: no secrets, raw private data, customer data, or commercial values.
6. For plan progress, attach evidence and obtain independent approval before changing any status. Documentation changes alone never change a row from `pending` to `accepted`.
