# V5 Rebuild Plan (Refined Snapshot)

## Plan identity and status

This document is a refined, public-safe summary of the V5 rebuild plan. The authoritative plan remains the archive-only `v5-kit/PLAN.json`; this page and the sanitized machine-readable snapshot [`plan-status.json`](plan-status.json) do not replace it, do not alter any row status, and do not grant acceptance.

**Primary sources:** `v5-kit/PLAN.json` (plan), `v5-kit/OpenCode_Rebuild_FA.txt` (P0-only execution brief), `v5-kit/REBUILD_FA.md` (rebuild contract).

| Field | Value |
|---|---|
| Source schema | `zeenet-plan-v5` |
| Generation | `laravel-docker-vps-01` |
| Source plan SHA-256 | `658bef83843654ef2a9e6d3c32eca537ff51cf03c1a25ec398490014bc80fefe` |
| Snapshot date | 2026-12-18 |
| Active phase | `P0` |
| Total rows | **118** |
| Accepted rows | **0** |
| Pending rows | **118** |
| Working / blocked rows in source plan | 0 / 0 (blockers below are execution findings, not plan-status mutations) |
| Completion basis | Accepted rows only; the machine gate is authoritative |
| Repository visibility | **Public** by owner decision, refined public-safe material only; **must become private before P4** (`EXEC-02`) |

All legacy evidence, checkmarks, scores, receipts, operation approvals, and tests remain historical only. The V5 generation starts from 118 pending rows and zero accepted; none of the older material carries forward as acceptance evidence.

## Phase overview

Phase titles and objectives are English refinements of the source plan. Row counts and IDs are exact. Status is uniformly `pending` with no receipt in this baseline.

| Phase | Refined title | Objective | Rows | Accepted | Gate / status note |
|---|---|---|---:|---:|---|
| `P0` | New infrastructure, Docker, collaboration, and VPS publication | Reproducible Docker environment and real deployment of the versioned health page on a test VPS; successful handoff across two devices. | 18 | 0 | Host-dependent rows P0-12..P0-16 blocked until a real VPS exists; P0-18 needs a second device/member; P0-01 remains pending. |
| `P1` | Laravel, Graphify, and the main Persian dashboard | Real Laravel API with PostgreSQL and Redis, the pinned `shadcn-admin` dashboard as the genuine base, and staging deployment. | 14 | 0 | Requires accepted P0 gate; D7 Graphify GF-01..GF-05 before product code; UI-BASE-01 provenance in P0-17 and seeding in P1-06. |
| `P2` | Shared panel foundation and all menus | Base customer and admin panel pages, role-based menus, and real examples of fields, tables, filters, and details modal. | 10 | 0 | Depends on P1; D6 operation contracts unresolved; `tenant_id`/scope semantics open. |
| `P3` | Identity, roles, contacts, and recipients | Registration, login, identity verification, permissions, and contact notebooks with synthetic data. | 9 | 0 | **Repository must be private before P4, so the privacy transition is required before starting P4 after P3.** D6 commercial operations required from P3 onward. Rows P3-04, P3-05, P3-06, P3-08, P3-09 need amendment. |
| `P4` | Providers, lines, tariffs, and pre-invoice | Admin configures line and tariff; customer sees a test message cost with an authorized line. | 7 | 0 | Private-before-P4 guardrail; D6 provider catalog/contracts; provider/line/tariff rules and negative privacy tests. |
| `P5` | Wallet, ledger, payment, and refunds | Single wallet and financial ledger page, test top-up, receipt, invoice, and refund details. | 9 | 0 | D6 commercial contract; G-10 tax/accounting confirmation; owner reserve/settlement and same-source refund rules. Rows P5-01, P5-03 need amendment. |
| `P6` | Campaigns, approvals, send queue, and delivery report | Campaign builder, admin queue, per-recipient delivery report, and financial effect matching the simulated provider. | 12 | 0 | D6 provider numeric mapping; engine contract and simulated-provider tests; owner dedupe/window rules. Rows P6-02, P6-04 need amendment. |
| `P7` | Inbox, patterns, API, and operations management | Customer and admin panels for inbound messages, patterns, API access, reports, exports, monitoring, notifications, and settings. | 11 | 0 | Depends on P6 and resolved D6/scope contracts. |
| `P8` | Mobile web completion and PWA | Installable web version with the same pages and permissions as the main panel on mobile. | 6 | 0 | Depends on P7 and UI/template acceptance. |
| `P9` | Android and Windows apps | Test-installable Android and Windows packages with local assets from the same web app. | 6 | 0 | Android follows web approval; Windows shell technology remains an experiment, not assumed final. |
| `P10` | Integrated test, capacity, security, and recovery | Reviewable report of all versions' behavior, real host limits, recovery, and release blockers. | 9 | 0 | Host/VPS required for LB-A01..A06 and recovery tests; real external services only under separate authorization. |
| `P11` | Manual release and operational handoff | Signed version, health report, operations guide, and formal handoff to the owner. | 7 | 0 | Separate written owner authorization for production; no automatic deployment; tests never connect to production. |

**Total: 118 rows, 0 accepted, 118 pending.** Per-phase counts P0..P11 = 18 / 14 / 10 / 9 / 7 / 9 / 12 / 11 / 6 / 6 / 9 / 7.

`blocked` and `working` are valid plan-row statuses but the source plan currently contains only `pending`; blockers recorded in these docs are execution observations until the governance process updates statuses with evidence.

## P0 execution queue

P0 is the only active phase. The queue is ordered by plan ID; dependencies are described in the evidence column of the source plan rather than inferred here.

| Row | Role | Refined task summary | Status / current note |
|---|---|---|---|
| `P0-01` | `zn-analyst` | Archive previous version; extract owner requirements and contracts without copying the previous architecture. | **Pending** — this documentation baseline is draft evidence only; independent review/acceptance absent. |
| `P0-02` | `zn-conductor` | Finalize architecture ADR and new plan generation with zero baseline. | Pending — this baseline records architecture and generation metadata; formal acceptance absent. |
| `P0-03` | `zn-devops` | Verify Docker/WSL2, Compose, Git/GitHub CLI, Node/pnpm, containerized PHP/Composer, Python tooling, and approved OpenCode models/roles. | Pending — not executed in this baseline. |
| `P0-04` | `zn-devops` | Build minimal Docker Compose/private network/profile design, pinned versions, health checks, persistent volumes. | Pending — no Compose services created. The separately authorized Docker purge is not product evidence. |
| `P0-05` | `zn-governance` | Repository access policy, MFA/personal keys, `main` reference, writer lease, view-only second member. | Pending — **needs amendment** for public-now/private-before-P4 sequence; access tests not executed. |
| `P0-06` | `zn-devops` | Team bootstrap and shift start from latest `main`; clean/fast-forward state and Docker sync. | Pending — needs a second member/device. |
| `P0-07` | `zn-devops` | Failure/recovery tests for network loss, conflict, stale version, local changes, crash, stop, shift recovery. | Pending — not executed. |
| `P0-08` | `zn-devops` | File-change watcher with debounce, deterministic gate, receipt/tests/push behavior. | Pending — not built. |
| `P0-09` | `zn-governance` | Secrets/env/customer data/artifacts/log safety; GitHub/CI/VPS least privilege; negative tests. | Pending — `.gitignore` and public-safety docs exist, but no negative-test evidence. |
| `P0-10` | `zn-frontend` | Local status dashboard/A4-printable HTML generated from the single plan source. | Pending — "latest verified staging version" must display **Unknown** until a real deployment exists. |
| `P0-11` | `zn-devops` | Immutable-image pipeline from fixed revision/locks; code sync separated from release. | Pending — not built. |
| `P0-12` | `zn-devops` | Prepare test VPS: supported Linux, Docker/Compose, restricted SSH, firewall, valid TLS, disk, system time. | **Blocked (execution finding)** — no VPS/host available (G-04). |
| `P0-13` | `zn-devops` | Registry/staging deployment with commit ID and digest verification. | **Blocked (execution finding)** — depends on P0-12 host. |
| `P0-14` | `zn-devops` | Version/health/volume/snapshot/backup, compatible migration, release lock, restart; real restore/failure test. | **Blocked (execution finding)** — depends on host. |
| `P0-15` | `zn-frontend-qa` | Deploy P0 page/versioned health and observe one approved change externally. | **Blocked (execution finding)** — depends on host. |
| `P0-16` | `zn-devops` | Controlled release failure and image rollback; stale release prevented. | **Blocked (execution finding)** — depends on host. |
| `P0-17` | `zn-frontend` | Verify upstream `satnaing/shadcn-admin` v2.2.1 commit `0217f8cb73af66f3cbf4141d5e0d00e1c5c30434` and license; no seeding yet. | Pending — upstream source not present/verified in this repository (G-05); no seeding allowed in P0. |
| `P0-18` | `zn-conductor` | Real two-device handoff, synthetic data continuity, shared staging, end shift, P0 gate. | **Blocked (execution finding)** — depends on host and second device/member. |

## V5 plan rows flagged for amendment

These rows are not edited in the archived source plan; the flag is carried in `plan-status.json` as `compliance_note` and listed in the [conflicts register](../00-governance/conflicts-register.md). Dependent work must not start against the unamended wording.

| Row | Conflict | Required reconciliation |
|---|---|---|
| `P0-05` | C-02 | Public now with refined public-safe material only; must become private before P4; adjust access-policy evidence accordingly. |
| `P3-04` | C-03 | Customer and admin roles only; independent admin permissions; remove organization/subuser scope. |
| `P3-05` | C-03 | Act-As layer removed; replace with audited admin access model or mark obsolete. |
| `P3-06` | C-05 | Remove "groups"; align contacts/notebooks with shared-profile semantics (G-09). |
| `P3-08` | C-04 | Duplicate recipient in a campaign is counted once; update snapshot/count tests. |
| `P3-09` | C-06 | Separate free-plan gift (after identity approval) from panel-purchase gift (after confirmed purchase, once per panel); values archive-only. |
| `P5-01` | C-03 | One customer wallet; remove shared organization/subuser wallet wording. |
| `P5-03` | C-06 | Update gift eligibility/timing as above; exact values archive-only. |
| `P6-02` | C-04 | 30,000-recipient cap counts unique canonical recipients; duplicates counted once. |
| `P6-04` | C-10 | Use 08:00-22:00 Tehran boundaries; confirm 22:00 inclusivity and shifted-time warning text. |

## Mandatory gates and sequencing

- **P0 only.** The execution brief restricts current work to P0. P1 starts only after all P0 rows and the P0 gate are accepted; product code and Laravel/Compose implementation are not authorized by this baseline.
- **D6 commercial contract:** unresolved; reconstructed OpenAPI (159 operations) is non-original, unapproved, and `release-ready=false`. Required before commercial implementation from P3 onward and before live provider use.
- **D7 Graphify:** mandatory before product code (including P1-02..P1-04 and later implementation); no install/run/evidence exists. Candidate `graphifyy` 0.9.118 is not approved; GF-01..GF-05 and H01..H06 evidence are required.
- **UI-BASE-01:** exact upstream template pin and license must be verified first; seeding is a P1 action with its own base receipt, dependency review, banned-version exclusion, screenshot/review evidence, and independent two-role approval.
- **Private-before-P4:** current public state ends before P4. Execute and evidence the transition checklist in [repository visibility](../00-governance/repository-visibility.md).
- **Host and second device:** unavailable now (G-04). Blocked P0 rows continue to be reported as blocked; they are not skipped, simulated, or waived.
- **Independent acceptance:** no acceptance without real evidence, matched revision/hash/log, and independent reviewer/supervisor approval recorded in the V5 machine gate. Four-line reporting (`Result / Evidence / Blocker / Next step`) applies to every status update.
- **Governance changes by the owner:** future amendments to plan text, status, or gates follow [authority and change control](../00-governance/authority-and-change-control.md) and require new evidence; this snapshot does not change the archived `PLAN.json`.

## Sanitized status snapshot

[`plan-status.json`](plan-status.json) contains the machine-readable refined snapshot: schema metadata, 118 rows with exact IDs/roles, English task/evidence refinements, `status: "pending"`, `receipt: null`, `compliance_note` only on the ten amendment rows, and total/accepted/pending counts. Raw Persian plan text is not copied into this repository.
