# V5 Rebuild Plan (Refined Snapshot)

## Plan identity and status

This document is a refined, public-safe summary of the V5 rebuild plan. The authoritative source plan remains the archive-only `v5-kit/PLAN.json` and is not mutated; this page and the sanitized machine-readable snapshot [`plan-status.json`](plan-status.json) mirror its structure and record only evidence-backed acceptance under governance.

**Primary sources:** `v5-kit/PLAN.json` (plan), `v5-kit/OpenCode_Rebuild_FA.txt` (P0-only execution brief), `v5-kit/REBUILD_FA.md` (rebuild contract).

| Field | Value |
|---|---|
| Source schema | `zeenet-plan-v5` |
| Generation | `laravel-docker-vps-01` |
| Source plan SHA-256 | `658bef83843654ef2a9e6d3c32eca537ff51cf03c1a25ec398490014bc80fefe` |
| Snapshot date | 2026-12-19 |
| Active phase | `P1` (entered 2026-12-19 in local Docker scope; all 14 P1 rows pending) |
| Total rows | **118** |
| Accepted rows | **7** (P0-01, P0-02, P0-03, P0-04, P0-10, P0-11, P0-17) |
| Pending rows | **111** |
| Working / blocked rows in source plan | 0 / 0 (blockers below are execution findings, not plan-status mutations) |
| Completion basis | Accepted rows only; the machine gate is authoritative |
| P0 local-development readiness gate | **`P0-LDG-01` accepted 2026-12-19** — owner-approved 2026-12-19 and independent read-only review PASS at `eee1def1b369412b40bb2e12db991f4146936220`; P1 entered in local Docker scope with all 14 P1 rows pending and no receipts |
| Repository visibility | **Public** by owner decision, refined public-safe material only; **must become private before P4** (`EXEC-02`) |

All legacy evidence, checkmarks, scores, receipts, operation approvals, and tests remain historical only. The V5 generation started from 118 pending rows and zero accepted; none of the older material carries forward as acceptance evidence. Current statuses and receipts live in [`plan-status.json`](plan-status.json).

## Phase overview

Phase titles and objectives are English refinements of the source plan. Row counts and IDs are exact. Only P0-01, P0-02, P0-03, P0-04, P0-10, P0-11, and P0-17 are accepted with receipts; all other rows are pending with no receipt.

| Phase | Refined title | Objective | Rows | Accepted | Gate / status note |
|---|---|---|---:|---:|---|
| `P0` | New infrastructure, Docker, collaboration, and deferred VPS publication | Reproducible local Docker environment and the independent P0 local-development readiness gate; real VPS deployment and two-device handoff are deferred. | 18 | 7 | P0-01, P0-02, P0-03, P0-04, P0-10, P0-11, and P0-17 accepted after independent review (P0-10 local dashboard scope, P0-11 local pipeline/image scope, P0-17 read-only provenance scope only); P0-05..P0-09 have local candidate tooling/evidence pending independent review or real evidence; P0-14/P0-16 have local synthetic test-profile recovery/rollback candidate checks but remain pending/deferred for real VPS evidence; host-dependent rows P0-12..P0-16 are deferred to pre-official-release; P0-18 and second-device/member evidence are suspended until the next developer joins; none blocks `P0-LDG-01`. |
| `P1` | Laravel, Graphify, and the main Persian dashboard | Real Laravel API with PostgreSQL and Redis, the pinned `shadcn-admin` dashboard as the genuine base, and local Docker integration. | 14 | 0 | **Active phase**, entered 2026-12-19 in local Docker scope after `P0-LDG-01` acceptance; P1-01..P1-14 remain pending with no receipts. D7 Graphify remains a hard gate before product code and blocks install/GF-01..GF-05 evidence until owner approval; UI-BASE-01 provenance was accepted in P0-17 and P1-06 seeding/P1-07 dependency review remain pending; P1-14 staging publication is deferred to pre-official-release. |
| `P2` | Shared panel foundation and all menus | Base customer and admin panel pages, role-based menus, and real examples of fields, tables, filters, and details modal. | 10 | 0 | Depends on P1; D6 operation contracts unresolved; `tenant_id`/scope semantics open. |
| `P3` | Identity, roles, contacts, and recipients | Registration, login, identity verification, permissions, and contact notebooks with synthetic data. | 9 | 0 | **Repository must be private before P4, so the privacy transition is required before starting P4 after P3.** D6 commercial operations required from P3 onward. Rows P3-04, P3-05, P3-06, P3-08, P3-09 are reconciled in the refined snapshot; P3-03 reviewed as a dependency. |
| `P4` | Providers, lines, tariffs, and pre-invoice | Admin configures line and tariff; customer sees a test message cost with an authorized line. | 7 | 0 | Private-before-P4 guardrail; D6 provider catalog/contracts; provider/line/tariff rules and negative privacy tests. |
| `P5` | Wallet, ledger, payment, and refunds | Single wallet and financial ledger page, test top-up, receipt, invoice, and refund details. | 9 | 0 | D6 commercial contract; G-10 tax/accounting confirmation; owner reserve/settlement and same-source refund rules. Rows P5-01, P5-03 are reconciled in the refined snapshot. |
| `P6` | Campaigns, approvals, send queue, and delivery report | Campaign builder, admin queue, per-recipient delivery report, and financial effect matching the simulated provider. | 12 | 0 | D6 provider numeric mapping; engine contract and simulated-provider tests; owner dedupe/window rules. Rows P6-02, P6-04 are reconciled in the refined snapshot; dependency rows reviewed. |
| `P7` | Inbox, patterns, API, and operations management | Customer and admin panels for inbound messages, patterns, API access, reports, exports, monitoring, notifications, and settings. | 11 | 0 | Depends on P6 and resolved D6/scope contracts. |
| `P8` | Mobile web completion and PWA | Installable web version with the same pages and permissions as the main panel on mobile. | 6 | 0 | Depends on P7 and UI/template acceptance. |
| `P9` | Android and Windows apps | Test-installable Android and Windows packages with local assets from the same web app. | 6 | 0 | Android follows web approval; Windows shell technology remains an experiment, not assumed final. |
| `P10` | Integrated test, capacity, security, and recovery | Reviewable report of all versions' behavior, real host limits, recovery, and release blockers. | 9 | 0 | Host/VPS required for LB-A01..A06 and recovery tests; real external services only under separate authorization. |
| `P11` | Manual release and operational handoff | Signed version, health report, operations guide, and formal handoff to the owner. | 7 | 0 | Separate written owner authorization for production; no automatic deployment; tests never connect to production. |

**Total: 118 rows, 7 accepted, 111 pending.** Per-phase counts P0..P11 = 18 / 14 / 10 / 9 / 7 / 9 / 12 / 11 / 6 / 6 / 9 / 7.

`blocked` and `working` are valid plan-row statuses but the source plan contains only `pending`; blockers recorded in these docs are execution observations. The refined snapshot records acceptance only with a receipt and does not mutate the source plan.

## Local-Docker-first sequencing and P0-LDG-01

The owner decision recorded 2026-12-19 in [ADR-0002](../02-architecture/adr-0002-local-docker-development-first.md) changes sequencing, not architecture or evidence rules:

- Development continues on local Docker through the final stage.
- VPS provisioning, real deployment, restore/failure testing, and staging publication move to the pre-official-release stage.
- Second-device testing is suspended until the next developer joins.
- External dependencies (D6, live provider access, GitHub Phase B settings, registry/CI, VPS) do not block local development.
- P1 starts only after independent acceptance of `P0-LDG-01` (owner-approved and independently accepted 2026-12-19; P1 entered in local Docker scope with all 14 P1 rows pending).

The gate is defined in [P0 local development readiness gate](p0-local-development-gate-report.md). Its machine-readable status is only in [`plan-status.json`](plan-status.json) under `development_gate`; the gate report is the human-readable evidence record. The gate is **accepted 2026-12-19** after owner approval and independent read-only review PASS. No plan row is accepted by the gate, and no unperformed test is marked accepted. Initial read-only P1 environment, D7 Graphify, and UI-BASE-01 prerequisite findings are in the [P1 start readiness assessment](p1-start-readiness-assessment.md).

## Execution queues and P1 entry

P1 is the active phase, entered in local Docker scope on 2026-12-19. All 14 P1 rows remain `pending` with `receipt: null`; the current task in `plan-status.json` is `P1-01` (environment/resource assessment). No P1 row is accepted. D7 Graphify owner approval and compatible offline Python/wheelhouse installation block GF-01..GF-05/H01..H06 evidence and P1-05+ product code; UI-BASE-01 seeding/install and banned-dependency review (P1-06/P1-07) remain pending; P1-14 staging publication is deferred to pre-official-release. See the [P1 start readiness assessment](p1-start-readiness-assessment.md) for the read-only preparation evidence.

The P0 queue below records the accepted rows, pending candidate tooling, and deferred host/second-device work. P0 is no longer the active phase; dependencies are described in the evidence column of the source plan rather than inferred here.

| Row | Role | Refined task summary | Status / current note |
|---|---|---|---|
| `P0-01` | `zn-analyst` | Archive previous version; extract owner requirements and contracts without copying the previous architecture. | **Accepted** 2026-12-18 — independent review PASS after fixes; receipt and baseline evidence in [`plan-status.json`](plan-status.json) and [P0-01 execution report](p0-01-execution-report.md). |
| `P0-02` | `zn-conductor` | Finalize architecture ADR and new plan generation with zero baseline. | **Accepted** 2026-12-18 — independent review PASS with no defects; [ADR-0001](../02-architecture/adr-0001-v5-platform-architecture.md) records architecture, plan version, P0/P1 scope, D6/D7/UI-BASE-01, and legacy-receipt separation; receipt in [`plan-status.json`](plan-status.json). |
| `P0-03` | `zn-devops` | Verify Docker/WSL2, Compose, Git/GitHub CLI, Node/pnpm, containerized PHP/Composer, Python tooling, and approved OpenCode models/roles. | **Accepted** 2026-12-18 — environment validation independent review PASS after fixes (two rounds); transient `composer:2` probe removed; receipt in [`plan-status.json`](plan-status.json) and [P0-03 execution report](p0-03-execution-report.md). |
| `P0-04` | `zn-devops` | Build minimal Docker Compose/private network/profile design, pinned versions, health checks, persistent volumes. | **Accepted** 2026-12-18 — minimal Docker Compose infrastructure baseline independent review PASS after fixes (two rounds); receipt in [`plan-status.json`](plan-status.json) and [P0-04 execution report](p0-04-execution-report.md). |
| `P0-05` | `zn-governance` | Repository access policy, MFA/personal keys, `main` reference, writer lease, view-only second member. | Pending — **reconciled** in refined snapshot for public-now/refined-only and mandatory private-before-P4. Independent parts delivered: [access policy](../00-governance/repository-access-policy.md), shared [writer-lease workflow](../06-operations/writer-lease-workflow.md), local lease verification PASS, and read-only GitHub snapshot in the [P0-05 report](p0-05-execution-report.md). Follow-up: owner-confirmed Phase A classic branch protection applied to `main` (force-push/deletion blocked, admins enforced, linear history; no PR/check/pusher/lease enforcement). A draft [Phase B protection and CI plan](../06-operations/phase-b-protection-and-ci-plan.md) records the proposed owner-gated controls, but no Phase B setting is applied. Real second-member viewer/unauthorized-push evidence, onboarding/MFA, and Phase B server-side lease/push restrictions are suspended until the next developer joins and do not block `P0-LDG-01`; no receipt. |
| `P0-06` | `zn-devops` | Team bootstrap and shift start from latest `main`; clean/fast-forward state and Docker sync. | Pending — independent tooling and local verification delivered (`tools/zn_shift.py`/`.sh`: `bootstrap`, `sync`/`--check`, `validate`, `status`, shared `launch` for OpenCode/Claude Code/Codex; `tools/verify_p0_06_07.*` local PASS); real second-member/device clone, start-of-shift round-trip, and environment evidence are suspended until the next developer joins and do not block `P0-LDG-01`; no receipt. |
| `P0-07` | `zn-devops` | Failure/recovery tests for network loss, conflict, stale version, local changes, crash, stop, shift recovery. | Pending — local deterministic fixture verification PASS for network loss/session recovery, stale checkout, local/diverged conflict blocking, crashed lock busy/expiry recovery, corrupt-lock fail-closed, and explicit `stop`/end-shift/recovery/corrupt-session lifecycle checks without force-push/autostash/deletion; formal row acceptance still requires real second-member/independent-device fault evidence, which is suspended until the next developer joins; local lifecycle checks are candidate evidence for `P0-LDG-01`, not row acceptance; no receipt. |
| `P0-08` | `zn-devops` | File-change watcher with debounce, deterministic gate, receipt/tests/push behavior. | Pending — independent local watcher delivered (`tools/zn_ops.py`/`.sh` `watch`: single-watcher lock, debounce, P0-05 writer-lease guard, safety scan before tests/commit, affected checks, traffic-change/stale-base blocking, receipt, fast-forward commit/push, lease checkpoint; `tools/verify_p0_08_09_10.*` local PASS); real second-member/device and CI/server-side enforcement are suspended/deferred and do not block `P0-LDG-01`; independent review remains required for row acceptance; no receipt. |
| `P0-09` | `zn-governance` | Secrets/env/customer data/artifacts/log safety; GitHub/CI/VPS least privilege; negative tests. | Pending — independent local scanner delivered (`tools/zn_ops.py` `scan`: content secret rules, sensitive/secret/env/log/archive paths, synthetic customer/private-data detection, binary/large-file rejection; synthetic negative tests and safe-template positive test PASS in `tools/verify_p0_08_09_10.*`); real GitHub/CI/VPS least-privilege configuration and runtime scans are deferred and do not block `P0-LDG-01`; independent review remains required for row acceptance; no receipt. |
| `P0-10` | `zn-frontend` | Local status dashboard/A4-printable HTML generated from the single plan source. | **Accepted** 2026-12-19 — independent review PASS on formal evidence; non-blocking documentation notes corrected. Local generator (`tools/zn_ops.py` `dashboard`) reads rows/ticks/percentage/active step (first non-accepted row) from `plan-status.json` plus blocker labels from the canonical gaps register; 12 phases, 118 rows, separate local/GitHub/VPS cards with the `data-version="vps"` card labeled `نسخه VPS` (staging test VPS) showing literal **Unknown** until real deployment, `--watch` auto-refresh, ignored `.zeenet/local/dashboard/` output; local fixture verification PASS; acceptance covers local tooling only and does not claim real VPS deployment/version evidence (G-04); receipt in [`plan-status.json`](plan-status.json). |
| `P0-11` | `zn-devops` | Immutable-image pipeline from fixed revision/locks; code sync separated from release. | **Accepted** 2026-12-19 — independent review PASS with non-blocking wording/hardening observations. Immutable-release pipeline (`release/runtime.lock.json`, hardened single `infra/php/Dockerfile`, `tools/zn_release.*`, `tools/verify_p0_11.*`): fixed-revision Git-object inputs, lock/lint/build/scan/health/manifest gates, fail-closed immutable tag/manifest verification; local deterministic fixture verification PASS; actual local release at `40eb10b9d67d251d7e3a5bbb69dc538c76c5bb8c` passed all six gates with local image/digest and manifest recorded in the [P0-11 execution report](p0-11-execution-report.md); acceptance covers the local pipeline and one local non-deployed image only; no registry push/CI/VPS deployment/signing/Git mutation claimed; receipt in [`plan-status.json`](plan-status.json). |
| `P0-12` | `zn-devops` | Prepare test VPS: supported Linux, Docker/Compose, restricted SSH, firewall, valid TLS, disk, system time. | **Deferred (pre-official-release)** — no VPS/host available yet (G-04); not a local `P0-LDG-01` blocker. |
| `P0-13` | `zn-devops` | Registry/staging deployment with commit ID and digest verification. | **Deferred (pre-official-release)** — depends on P0-12 host. |
| `P0-14` | `zn-devops` | Version/health/volume/snapshot/backup, compatible migration, release lock, restart; real restore/failure test. | **Pending / deferred (host)** — local synthetic test-profile PostgreSQL backup/restore, Redis protection/snapshot/restore, and restart-persistence checks PASS (`tools/zn_recovery.*`, `tools/verify_p0_14_16.*`); real VPS restore/failed-install evidence and independent review remain deferred to pre-official-release (G-04); no receipt. |
| `P0-15` | `zn-frontend-qa` | Deploy P0 page/versioned health and observe one approved change externally. | **Deferred (pre-official-release)** — depends on host. |
| `P0-16` | `zn-devops` | Controlled release failure and image rollback; stale release prevented. | **Pending / deferred (host)** — local synthetic test-profile checks PASS for unhealthy-candidate release failure with automatic previous-image restoration, stale/no-op deploy refusal, stale-state refusal, unhealthy/missing rollback-target rejection, and healthy rollback with data intact; real VPS rollback evidence and independent review remain deferred to pre-official-release (G-04); no receipt. |
| `P0-17` | `zn-frontend` | Verify upstream `satnaing/shadcn-admin` v2.2.1 commit `0217f8cb73af66f3cbf4141d5e0d00e1c5c30434` and license; no seeding yet. | **Accepted** 2026-12-19 — independent review PASS with non-blocking mirror/wording/hardening observations. Read-only verification of the approved mirror (`tools/zn_template.py`, `tools/verify_p0_17.py`/`.sh`): commit `0217f8cb73af66f3cbf4141d5e0d00e1c5c30434`, tree `c8e5f576543190e4f69d85ea27e2cfbc0935d1eb`, 247 files, MIT license, package/lock blobs verified; banned `vite@7.1.11`/`axios@1.12.2` recorded for P1 dependency review; ignored witness snapshot, no template copy, no `web/` seeding; acceptance covers provenance verification only; see [P0-17 execution report](p0-17-execution-report.md); receipt in [`plan-status.json`](plan-status.json). |
| `P0-18` | `zn-conductor` | Real two-device handoff, synthetic data continuity, shared staging, end shift, P0 gate. | **Suspended** — depends on host and the next developer/device; deferred until then. |

## V5 plan rows reconciled in the refined snapshot

The archived `v5-kit/PLAN.json` is not edited. The refined [`plan-status.json`](plan-status.json) applies the ten row amendments below (`amendment_status: applied-in-refined-snapshot`) and records the dependency review; dependent work must use the reconciled wording after owner/architect confirmation. `P0-05` remains pending after delivery of its independent policy/tooling parts; see the [P0-05 execution report](p0-05-execution-report.md).

| Row | Conflict | Applied reconciliation |
|---|---|---|
| `P0-05` | C-02 | Public now with refined public-safe material only; must become private before P4; access-policy evidence covers the transition. |
| `P3-04` | C-03 | Customer and admin roles only; independent admin permissions; organization/subuser scope removed. |
| `P3-05` | C-03 | Act-As removed; no replacement support-access mechanism unless separately authorized and audited. |
| `P3-06` | C-05 | "Groups" removed; contacts/notebooks align with shared-profile semantics (G-09). |
| `P3-08` | C-04 | Duplicate recipient in a campaign is counted once; snapshot/count tests updated. |
| `P3-09` | C-06 | Free-plan gift after identity approval separated from panel-purchase gift after confirmed purchase, once per same panel; values archive-only. |
| `P5-01` | C-03 | One customer wallet; shared organization/subuser wallet wording removed. |
| `P5-03` | C-06 | Gift eligibility/timing updated as above; exact values archive-only. |
| `P6-02` | C-04 | 30,000-recipient cap counts unique canonical recipients; duplicates counted once. |
| `P6-04` | C-10 | 08:00-22:00 Tehran boundaries; 22:00 inclusivity and shifted-time warning copy remain open (G-11). |

### Dependency review (no new amendment rows)

| Row | Review result |
|---|---|
| `P3-03` | Task/evidence already separate mobile verification from identity status; tests must include all C-11 mandatory fields, national ID card + birth certificate, admin approval, and private-document access. |
| `P5-07` | Duplicate/late events have one valid effect; unknown outcomes remain pending reconciliation (C-07/C-13). |
| `P6-01` | Composer recipient count means unique canonical recipients under C-04. |
| `P6-03` | Sender-line change reprices/checks credit and audits without renewed consent; stale revision rejected. |
| `P6-05` | Atomic capacity, frozen unique list, tariff, debit, and durable job record; no negative balance. |
| `P6-11` | Refund entitlement/settlement preserves unknown status and original-source refund. |
| `P10-05` | 100,000 synthetic occurrence inputs are a load-generator volume; report unique-recipient capacity and event throughput separately. |

## Mandatory gates and sequencing

- **P0 only.** The execution brief restricts P0 work until `P0-LDG-01` acceptance. Owner approval was recorded 2026-12-19 and independent read-only review returned PASS at revision `eee1def1b369412b40bb2e12db991f4146936220`; the gate was accepted 2026-12-19 and P1 entered in local Docker scope with all P1 rows pending. Product code and Laravel implementation are not authorized by this baseline before their own D7/UI-BASE-01 gates and evidence, and P0-04 provides only the minimal Compose infrastructure under `infra/`.
- **D6 commercial contract:** unresolved; reconstructed OpenAPI (159 operations) is non-original, unapproved, and `release-ready=false`. Required before commercial implementation from P3 onward and before live provider use.
- **D7 Graphify:** mandatory before product code (P1-05+ and later implementation); no install/run/evidence exists. Candidate `graphifyy` 0.9.118 is not approved: exact distribution version/license/upstream commit/wheel hash await owner approval, and the host currently lacks Python 3.12 for the candidate `cp312` wheels. P1-02..P1-04 may continue read-only evaluation/preparation, but GF-01..GF-05 and H01..H06 evidence and product code remain blocked until D7 is satisfied. See the [P1 start readiness assessment](p1-start-readiness-assessment.md).
- **UI-BASE-01:** exact upstream template pin and license are verified read-only from an approved mirror and accepted (P0-17; no source copied into this repo); seeding is a P1 action with its own base receipt, dependency review/replacement of banned Vite/Axios versions, screenshot/review evidence, and independent two-role approval.
- **Private-before-P4:** current public state ends before P4. Execute and evidence the transition checklist in [repository visibility](../00-governance/repository-visibility.md), including the access/credential review in the [repository access policy](../00-governance/repository-access-policy.md).
- **Host and second device:** deferred by owner decision (G-04). VPS rows move to pre-official-release; second-device testing is suspended until the next developer joins. Rows remain pending, are not skipped, simulated, or waived, and do not block `P0-LDG-01`.
- **Independent acceptance:** no acceptance without real evidence, matched revision/hash/log, and independent reviewer/supervisor approval recorded in the V5 machine gate. P0-01, P0-02, P0-03, P0-04, P0-10, P0-11, and P0-17 have met this and are accepted; all other rows remain pending. `P0-LDG-01` was owner-approved and independently accepted on 2026-12-19 at reviewed revision `eee1def1b369412b40bb2e12db991f4146936220`, and P1 entered in local Docker scope with no P1 row accepted. Four-line reporting (`Result / Evidence / Blocker / Next step`) applies to every status update.
- **Governance changes by the owner:** future amendments to plan text, status, or gates follow [authority and change control](../00-governance/authority-and-change-control.md) and require new evidence; this snapshot does not change the archived `PLAN.json`.

## Sanitized status snapshot

[`plan-status.json`](plan-status.json) contains the machine-readable refined snapshot: schema metadata, 118 rows with exact IDs/roles, English task/evidence refinements, `status: "pending"` for 111 rows, `status: "accepted"` with receipts for P0-01, P0-02, P0-03, P0-04, P0-10, P0-11, and P0-17, `compliance_note` only on the ten amendment rows, active phase `P1`, current total/accepted/pending counts, and accepted `development_gate` for `P0-LDG-01`. Raw Persian plan text is not copied into this repository.
