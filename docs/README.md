# ZeeNet V5 Documentation Map

Reconciled 2026-12-23 UTC against the repository working tree (published base `a4828a9dadcf52723a70e91f5bdb727cef468198` plus the P2-05..P2-10 accepted candidate prepared for official-watcher publication). This is the single navigation map for the public, refined ZeeNet V5 baseline. It gives each topic one canonical reference, records the per-file documentation disposition from a fresh inventory, and keeps historical/provenance material separate from current rules.

**Status authority:** [`07-plan/plan-status.json`](07-plan/plan-status.json) is the **only** authoritative source for plan-row status, receipts, accepted/pending counts, phase order, and percentages. The Persian dashboard under `.zeenet/local/dashboard/index.html` is generated from it. Any count written in prose or in a historical report is a dated snapshot and loses to the ledger.

## Current documentation tree

```text
docs/
├── README.md                         # this map, canonical topics, inventory, glossary
├── PROJECT_MEMORY.md                 # durable context and decisions (not a status ledger)
├── PHASE_HANDOFF.md                  # session continuation handoff (not a status ledger)
├── 00-governance/
│   ├── authority-and-change-control.md
│   ├── repository-visibility.md
│   ├── repository-access-policy.md
│   ├── source-register.md
│   ├── source-register.json
│   ├── conflicts-register.md
│   └── gaps-and-missing-items.md
├── 01-requirements/
│   ├── business-requirements.md
│   ├── security-and-access-requirements.md
│   └── non-functional-requirements.md
├── 02-architecture/
│   ├── adr-0001-v5-platform-architecture.md
│   ├── adr-0002-local-docker-development-first.md
│   ├── adr-0003-public-repository.md
│   ├── adr-0004-local-account-boundaries.md
│   ├── v5-architecture.md
│   ├── module-boundaries.md
│   ├── data-and-integration.md
│   ├── security-and-privacy.md
│   └── openapi.json
├── 03-finance/
│   ├── wallet-and-billing.md
│   └── refunds-and-settlement.md
├── 04-sms-engine/
│   ├── sms-engine-contract.md
│   ├── campaign-and-messaging-rules.md
│   ├── inbox-and-monitoring.md
│   └── result-v1.schema.json
├── 05-ui/
│   ├── page-map.md
│   └── ui-and-ux-standards.md
├── 06-operations/
│   ├── capacity-and-performance.md
│   ├── delivery-gates-and-evidence.md
│   ├── phase-b-protection-and-ci-plan.md
│   └── writer-lease-workflow.md
├── 07-plan/
│   ├── plan-status.json              # sole machine-readable status ledger
│   ├── v5-rebuild-plan.md
│   ├── p0-01-execution-report.md
│   ├── p0-03-execution-report.md
│   ├── p0-04-execution-report.md
│   ├── p0-05-execution-report.md
│   ├── p0-11-execution-report.md
│   ├── p0-17-execution-report.md
│   ├── p0-local-development-gate-report.md
│   ├── p0-local-review.md
│   ├── p1-01-capacity-report.md
│   ├── p1-05-local.md
│   ├── p1-06-source.md
│   ├── p1-dependency-review.md
│   ├── p1-graphify-evaluation-report.md
│   ├── p1-local-comparison.md
│   ├── p1-start-readiness-assessment.md
│   ├── p1-ui-review.md
│   ├── p2-access-review.md
│   ├── p2-04-outbox-review.md
│   ├── p2-05-10-panel-review.md       # 2026-12-23 P2-05..P2-10 panel evidence and serial reviews
│   └── zn-r1-panel-review.md          # ZN-R1 panel/test round review evidence (dated 2026-12-21)
└── 08-analysis/
    ├── requirements-extraction-matrix.md
    └── historical-and-superseded-material.md
```

Repository-level counterparts remain at the root: `README.md` (entry point), `AGENTS.md` (V5 working agreement, not the missing archive `rc11-final/AGENTS.md`), `infra/` (Docker baseline and panel overlay), `release/runtime.lock.json` (accepted P0-11 release lock), `tools/` (lease, shift, watcher/dashboard, release, template, Graphify, recovery, contract/panel checks), `web/` (seeded/pinned upstream source and panel UI), `app/`, `routes/`, `tests/`, and `docs/`.

## Single canonical reference per topic

| Topic | Canonical reference | Notes / what it does not decide |
|---|---|---|
| Plan row status, receipts, counts, percentages | [`07-plan/plan-status.json`](07-plan/plan-status.json) | Only ledger; prose snapshots never override it. |
| Source precedence, change and acceptance rules | [`00-governance/authority-and-change-control.md`](00-governance/authority-and-change-control.md) | How a row may move to `accepted`. |
| Public safety, visibility, publishable material | [`00-governance/repository-visibility.md`](00-governance/repository-visibility.md) | ADR-0003 public-across-phases rule. |
| Repository access policy and GitHub capability | [`00-governance/repository-access-policy.md`](00-governance/repository-access-policy.md) | P0-05 remains pending; Phase B draft is separate. |
| Writer lease protocol and recovery | [`06-operations/writer-lease-workflow.md`](06-operations/writer-lease-workflow.md) | Lease CLI/wrapper rules; local shift session is separate. |
| Delivery gates, evidence levels, non-claims | [`06-operations/delivery-gates-and-evidence.md`](06-operations/delivery-gates-and-evidence.md) | Gate definitions and current dated snapshot. |
| Open gaps and deferred external gates | [`00-governance/gaps-and-missing-items.md`](00-governance/gaps-and-missing-items.md) | Canonical blocker labels parsed by the dashboard. |
| Resolved/current conflicts and amendment rationale | [`00-governance/conflicts-register.md`](00-governance/conflicts-register.md) | Older vs current resolution trail. |
| Source provenance and archive integrity | [`00-governance/source-register.json`](00-governance/source-register.json) / [`00-governance/source-register.md`](00-governance/source-register.md) | 67 classified sources; raw files stay archive-only. |
| Product scope, roles, journeys | [`01-requirements/business-requirements.md`](01-requirements/business-requirements.md) | Security/NFR docs add obligations, not scope expansion. |
| Security, privacy, access requirements | [`01-requirements/security-and-access-requirements.md`](01-requirements/security-and-access-requirements.md) | Includes OTP/2FA and sensitive data rules. |
| Architecture and sequencing decisions | [ADR-0001](02-architecture/adr-0001-v5-platform-architecture.md), [ADR-0002](02-architecture/adr-0002-local-docker-development-first.md), [ADR-0003](02-architecture/adr-0003-public-repository.md), [ADR-0004](02-architecture/adr-0004-local-account-boundaries.md) | ADR IDs are stable and preserved. |
| Module/API/data boundaries and contracts | [`02-architecture/module-boundaries.md`](02-architecture/module-boundaries.md) and [`02-architecture/openapi.json`](02-architecture/openapi.json) | OpenAPI covers implemented local panel API; D6 remains unresolved. |
| UI routes, roles, screen matrix | [`05-ui/page-map.md`](05-ui/page-map.md) | Current local routes plus proposed/blocked family matrix. |
| UI standards, template pin, RTL/Jalali rules | [`05-ui/ui-and-ux-standards.md`](05-ui/ui-and-ux-standards.md) | UI-BASE-01 evidence rules. |
| SMS engine contract and result event | [`04-sms-engine/sms-engine-contract.md`](04-sms-engine/sms-engine-contract.md) and [`04-sms-engine/result-v1.schema.json`](04-sms-engine/result-v1.schema.json) | Replaceable-engine boundary; no engine may touch business tables. |
| Durable outbox/inbox/worker/scheduler design | [`07-plan/p2-04-outbox-review.md`](07-plan/p2-04-outbox-review.md), [`02-architecture/module-boundaries.md`](02-architecture/module-boundaries.md) | Native PostgreSQL transport; Horizon/`ext-pcntl` gap is G-19. |
| Finance rules | [`03-finance/wallet-and-billing.md`](03-finance/wallet-and-billing.md) and [`03-finance/refunds-and-settlement.md`](03-finance/refunds-and-settlement.md) | Commercial values and D6 contracts remain blocked. |
| Durable session context | [`PROJECT_MEMORY.md`](PROJECT_MEMORY.md) and [`PHASE_HANDOFF.md`](PHASE_HANDOFF.md) | Context only; never a status ledger. |
| Historical/superseded material | [`08-analysis/historical-and-superseded-material.md`](08-analysis/historical-and-superseded-material.md) | Not active instructions or evidence. |

## Fresh inventory and per-file decisions (2026-12-23 update of 2026-12-22 inventory)

Inventory method: fresh recursive file listing of `docs/` on 2026-12-22 compared with the real routes/controllers/schema in `routes/api.php`, `app/Http/Controllers`, `app/Modules`, `tools/`, and `web/src`, updated on 2026-12-23 for the new P2-05..P2-10 evidence file. The original fresh inventory contained 56 files; the earlier ZN-R1 panel round added `07-plan/zn-r1-panel-review.md` (57 files), and the 2026-12-23 P2-05..P2-10 round added `07-plan/p2-05-10-panel-review.md`, so the current tree contains 58 documentation files (54 Markdown, 4 JSON). The performance-investigation/implementation rounds updated existing docs in place; the P2 round also added the P2 evidence file. Decision vocabulary: **Keep** (accurate; retained unchanged), **Update** (targeted reconciliation edits), **Rewrite** (rebuilt content map), **Add** (new evidence file). No original file was deleted or moved: every path is linked from current docs, a historical report, a ledger receipt, or provenance records, and preserving paths avoids breaking receipt evidence. No original file was merged: overlapping topics are resolved by the canonical-reference table above, while dated execution reports remain historical records.

| File | Decision | Reason / disposition |
|---|---|---|
| `README.md` | Rewrite | Rebuilt tree, canonical topics, inventory, link check, glossary; removed stale "proposed" tree and no-seed claim. |
| `PROJECT_MEMORY.md` | Update | Current published base `a4828a9`, P2-05..P2-10 acceptance for the tested local path, current service snapshots, and preserved historical sections; durable decisions retained. |
| `PHASE_HANDOFF.md` | Update | Current base, 2026-12-23 ledger snapshot (27/91/22.9%), P2 evidence/reviews, continuation point, and preserved historical live-deployment and ZN-R1 records. |
| `00-governance/authority-and-change-control.md` | Keep | Source precedence and change rules remain accurate. |
| `00-governance/repository-visibility.md` | Keep | ADR-0003 public-across-phases and safety rules accurate. |
| `00-governance/repository-access-policy.md` | Keep | P0-05 pending status and Phase A/B separation accurate. |
| `00-governance/source-register.md` | Keep | Human-readable classification of 67 sources; archive integrity unchanged. |
| `00-governance/source-register.json` | Keep | Machine-readable provenance; validated JSON. |
| `00-governance/conflicts-register.md` | Keep | Conflict resolution and amendment rationale trail preserved. |
| `00-governance/gaps-and-missing-items.md` | Update | Clarified G-03 local-comparison scope (no formal benchmark claim) and G-12 `zn_template.py` seed capability for P1. |
| `01-requirements/business-requirements.md` | Keep | Product scope, roles and journeys unchanged. |
| `01-requirements/security-and-access-requirements.md` | Keep | Security/OTP/sensitive-data obligations unchanged. |
| `01-requirements/non-functional-requirements.md` | Update | Added the 2026-12-22 local warm-path target/evidence and binding immutable-image/no-bind-mount corrective rule; reliability/localization obligations unchanged. |
| `02-architecture/adr-0001-v5-platform-architecture.md` | Keep | Accepted architecture ADR; ID and provenance preserved. |
| `02-architecture/adr-0002-local-docker-development-first.md` | Keep | Sequencing ADR; local-first and deferred-gate wording accurate. |
| `02-architecture/adr-0003-public-repository.md` | Keep | Public visibility ADR; accurate. |
| `02-architecture/adr-0004-local-account-boundaries.md` | Keep | Account-scoped/admin-support boundary decisions accurate. |
| `02-architecture/v5-architecture.md` | Keep | Target architecture and historical boundary accurate. |
| `02-architecture/module-boundaries.md` | Keep | Module edges and table ownership match `ModuleBoundaryTest`. |
| `02-architecture/data-and-integration.md` | Keep | Entity ownership and integration boundaries accurate. |
| `02-architecture/security-and-privacy.md` | Keep | Trust boundaries and data classification accurate. |
| `02-architecture/openapi.json` | Update | Added the real `GET /api/v1/admin/support-targets` operation and updated the v1.2.0 panel contract; validated by `check_contracts.py` against real routes. |
| `03-finance/wallet-and-billing.md` | Keep | IRR integer policy and wallet rules accurate. |
| `03-finance/refunds-and-settlement.md` | Keep | Refund lifecycle rules accurate. |
| `04-sms-engine/sms-engine-contract.md` | Keep | Engine boundary and adapter contract accurate. |
| `04-sms-engine/campaign-and-messaging-rules.md` | Keep | Campaign limits and recipient rules accurate. |
| `04-sms-engine/inbox-and-monitoring.md` | Keep | Inbox ACL and monitoring rules accurate. |
| `04-sms-engine/result-v1.schema.json` | Keep | Language-neutral `sms.result.v1` schema validated by contracts check. |
| `05-ui/page-map.md` | Update | Authority paragraph now lists the real active local routes (`/`, `/users`, `/settings`, `/settings/profile`, `/settings/account`, `/settings/notifications`, `/settings/otp`, sign-in/logout) and P2-05..P2-10 accepted local slice; proposed/deferred matrix unchanged. |
| `05-ui/ui-and-ux-standards.md` | Keep | Template pin, Persian RTL, Jalali/rial and privacy standards accurate. |
| `06-operations/capacity-and-performance.md` | Update | Records the 2026-12-22 ZN-R1 local warm-path investigation and the owner-authorized local implementation/validation of PERF-01..PERF-04 and local PERF-06: immutable panel image/lock/lifecycle, guarded runtime caches/OPcache, readiness bounds, sanitized fail-closed harness, measured perf/load metrics, Nginx dist assessment, runbook, non-claims, and review records; PERF-05 remains open/deferred. |
| `06-operations/delivery-gates-and-evidence.md` | Update | Current snapshot updated to published base `a4828a9` / 27 accepted / 91 pending and records the 2026-12-23 P2-05..P2-10 local acceptance evidence plus earlier performance/live-deployment non-claims; D6/D7/deferred gate boundaries preserved. |
| `06-operations/phase-b-protection-and-ci-plan.md` | Keep | Draft plan only; no setting applied. |
| `06-operations/writer-lease-workflow.md` | Keep | Lease commands/protocol accurate. |
| `07-plan/plan-status.json` | Update (2026-12-23) | Sole ledger; P2-05..P2-10 moved to `accepted` with real receipts, evidence, serial review records, and compliance notes for the tested local panel path only; counts recomputed to 118/27/91 (22.9%), preserving P2-01..P2-04 receipts. |
| `07-plan/v5-rebuild-plan.md` | Update | Snapshot line updated to 2026-12-23, published base `a4828a9` plus prepared P2-05..P2-10 candidate, 27 accepted / 91 pending / 22.9%, P2 10/10; counts remain ledger-only. |
| `07-plan/p0-01-execution-report.md` | Keep | Historical accepted report; dated snapshot preserved. |
| `07-plan/p0-03-execution-report.md` | Keep | Historical accepted report; dated snapshot preserved. |
| `07-plan/p0-04-execution-report.md` | Keep | Historical accepted report; dated snapshot preserved. |
| `07-plan/p0-05-execution-report.md` | Update | Replaced a broken anchor link with the existing canonical repository-visibility path; historical content preserved. |
| `07-plan/p0-11-execution-report.md` | Keep | Historical accepted report; local-only scope preserved. |
| `07-plan/p0-17-execution-report.md` | Keep | Historical accepted read-only provenance report; later P1 seed capability is recorded in current docs/ledger. |
| `07-plan/p0-local-development-gate-report.md` | Keep | Accepted gate record; preserved. |
| `07-plan/p0-local-review.md` | Keep | Historical review record; preserved. |
| `07-plan/p1-01-capacity-report.md` | Keep | Accepted local capacity report; preserved. |
| `07-plan/p1-05-local.md` | Keep | Local foundation evidence record; preserved. |
| `07-plan/p1-06-source.md` | Keep | Seed provenance evidence record; preserved. |
| `07-plan/p1-dependency-review.md` | Update | Clarified historical pre-install tense; candidate targets are not claimed as installed by that review. |
| `07-plan/p1-graphify-evaluation-report.md` | Keep | Local GF-01..GF-04 report with GF-05/D7 blocker; accurate. |
| `07-plan/p1-local-comparison.md` | Keep | Development-only comparison amendment; does not grant D7/GF-05 or receipts. |
| `07-plan/p1-start-readiness-assessment.md` | Keep | Historical start assessment; current status explicitly delegated to ledger. |
| `07-plan/p1-ui-review.md` | Keep | Historical UI evidence with its digest; not reusable for the current panel UI. |
| `07-plan/p2-access-review.md` | Keep | Independent P2-03 review record and non-blocking observations. |
| `07-plan/p2-04-outbox-review.md` | Keep | Independent P2-04 review record and non-blocking observations. |
| `07-plan/p2-05-10-panel-review.md` | Add | 2026-12-23 P2-05..P2-10 template digest/delta, implementation scope, executed checks, serial independent review records (reviewer/QA/police), and non-claims. |
| `08-analysis/historical-and-superseded-material.md` | Keep | Historical-material boundary accurate. |
| `08-analysis/requirements-extraction-matrix.md` | Keep | Source-to-requirement traceability accurate. |

New evidence file added after the 56-file inventory in the earlier ZN-R1 panel round: `07-plan/zn-r1-panel-review.md` — **Add** — ZN-R1 panel/test round (2026-12-21) review evidence recording its `web_digest`, screenshot hashes, executed local checks, and role records; no original doc was deleted or merged. The 2026-12-23 P2 round added `07-plan/p2-05-10-panel-review.md` — **Add** — P2-05..P2-10 evidence, digest `c3f04e78…`, executed checks, independent review records, and non-claims; current total is 58 files (54 Markdown, 4 JSON).

### Conflicts reconciled in the 2026-12-22–23 documentation rounds

- **Stale tree map / proposed wording:** the old `README.md` tree omitted ADRs 0003/0004, `openapi.json`, `page-map.md`, P1/P2 reports, and JSON schemas. Rebuilt from the actual 56-file inventory; the current tree is those 56 files plus the two added review evidence files (`zn-r1-panel-review.md`, `p2-05-10-panel-review.md`), 58 files total (54 Markdown, 4 JSON).
- **False "no seed command" claim:** `tools/zn_template.py` now exposes `inspect`, `seed`, `diff`, `draft`, and `verify`; P0-17 acceptance remains read-only provenance, while P1-06/P1-07 used the seed/dependency workflow and carry their own ledger receipts. Corrected in this map, `delivery-gates-and-evidence.md`, and gap G-12.
- **Stale UI map:** `page-map.md` previously described only `/`, `/users`, and `/settings/otp`; it now lists the P2-05..P2-10 local routes (`/settings`, `/settings/profile`, under-construction `/settings/account` and `/settings/notifications`) plus the API-backed support-target table while keeping all proposed/P3+ routes disabled and pending.
- **D7 / local comparison wording:** G-03 no longer implies a completed formal benchmark; it records the 2026-12-20 development-only comparison and keeps formal GF-05, second-member handoff, exact usage, and `.zeenet/reports/Graphify.json` open.
- **Dependency review tense:** candidate versions are clearly labeled as review-time candidates; later P1-06/P1-07 completion is cited only to the ledger.
- **P2-05..P2-10 acceptance and evidence sync:** `plan-status.json` now records P2-05 through P2-10 accepted for the tested local panel path only with 2026-12-23 receipts, real serial independent reviewer/QA/police records, and preserved P2-01..P2-04 receipts. `AGENTS.md`, `PROJECT_MEMORY.md`, `PHASE_HANDOFF.md`, `delivery-gates-and-evidence.md`, `page-map.md`, and `v5-rebuild-plan.md` are synchronized to published base `a4828a9` plus that candidate. No P3 row was started or accepted.
- **Historical reports:** P0/P1/P2 dated reports keep their original snapshots and receipts; no historical ID, ADR ID, provenance hash, or report was deleted or rewritten to look current. Earlier memory/handoff snapshots for `6e20754` are superseded by the current base `a4828a9` and P2 round.

## Repository tooling map

| Tool(s) | Role and scope |
|---|---|
| `tools/zn_lease.py`, `.sh` | Shared writer-lease CLI/wrapper (`status`, `acquire`, `renew`, `release`, `guard`, `recover`); cooperative Git-ref lock. |
| `tools/verify_p0_05.*` | Deterministic local fixture verification of lease protocol and failure cases. |
| `tools/probe_github_access.py`, `tools/main_protection.py` | Read-only GitHub capability probe and owner-confirmed Phase A branch-protection helper; Phase B remains a draft. |
| `tools/zn_shift.py`, `.sh`, `tools/verify_p0_06_07.*` | Agent-agnostic local shift lifecycle (`bootstrap`, `sync`, `stop`, `end-shift`, `recover`, `validate`, `status`, shared `launch`) and fixture verification. |
| `tools/zn_ops.py`, `.sh` | Local watcher (`watch --once`), public-safety scanner (`scan --all`), and Persian A4 dashboard generator (`dashboard`) reading `plan-status.json` plus canonical gap labels. |
| `tools/verify_p0_08_09_10.*` | Deterministic local fixture verification for watcher/scan/dashboard. |
| `tools/zn_release.py`, `.sh`, `tools/verify_p0_11.*` | Local immutable-release pipeline (`inspect`, `release`, `verify-manifest`) using `release/runtime.lock.json`; no registry/VPS/Git mutation. |
| `tools/zn_recovery.py`, `.sh`, `tools/verify_p0_14_16.*` | Local synthetic test-profile PostgreSQL dump/restore, Redis protection/snapshot/restore, restart persistence, and local image deploy/rollback checks. |
| `tools/zn_template.py` | Template tooling: `inspect` (read-only provenance acceptance for P0-17), `seed` (P1-06 controlled extraction), `diff`, `draft`, `verify` (review/screenshot metadata checks; does not prove reviewer authenticity or visual correctness). |
| `tools/verify_p0_17.*`, `tools/verify_ui_receipts.py` | P0-17 witness verification against an approved mirror and in-memory UI receipt guard tests. |
| `tools/zn_checklist.py` | LF/UTF-8-no-BOM SHA-256 digest helper used by the Graphify report contract. |
| `tools/measure_p1_01.py`, `tools/p1_graph_evidence.py`, `tools/graph_check.py` | Bounded local capacity measurement, local Graphify GF-01..GF-04 evidence harness, and fail-closed Graphify structural/fingerprint checker. |
| `tools/verify_p1_api.py`, `tools/verify_p1_seed.py`, `tools/check_web_lock.mjs` | Isolated P1 API outage/contract checks, P1-06 seed check against an approved mirror, and offline pnpm-lock banned/source check. |
| `tools/check_contracts.py` | Offline contract verification: real route list vs `docs/02-architecture/openapi.json`, plus `sms.result.v1` schema fixtures/negatives. |
| `tools/panel_smoke.mjs` | Current panel browser acceptance smoke against the compiled `web/dist` and isolated test API on `127.0.0.1:18080` with synthetic fixtures cleaned in `finally`. |
| `tools/p2_shared_tests.mjs`, `tools/p2_components.mjs`, `tools/ui_harness/` | Isolated shared/component verification for P2-05..P2-10: money/digit/Jalali/filter-persistence helpers and component states/accessibility/responsive layouts; harness demonstrates the isolated three-column recipient table exception and is not a production route. |
| `tools/ui_smoke.mjs` | Template/reference capture smoke (`original`, `rtl`, `result` stages) using local Playwright dependency. |
| `tools/zn_panel.py`, `infra/panel/`, `release/panel.lock.json` | Versioned immutable panel image build/verify/update/recreate/rollback tooling (`app` and `test` targets, prod-vs-test Composer vendor, digest-pinned bases, guarded runtime cache bootstrap, production OPcache lock/verifier); local state under `.zeenet/local/panel/`. |
| `tools/zn_perf.py`, `release/perf-budget.json` | Bounded sanitized test-only performance/regression harness and budgets: isolated `127.0.0.1:18080` / `zeenet-test-app-1` only, synthetic fixture seeding+cleanup, 12 endpoint timings, bounded read-only load, runtime mount/cache/OPcache invariants, relative baseline checks; sanitized reports under ignored `.zeenet/local/perf/results/`. |
| `infra/panel.sh`, Compose overlay files | Local live/test diagnostic stacks on `127.0.0.1:8282` and `127.0.0.1:18080` using the versioned panel image and runtime cache/bootstrap overlay (no PHP runtime code/vendor host mounts; Nginx retains read-only config + `web/dist` static mounts), plus build/update/recreate/rollback/test commands; live mutations require `--allow-live`. Automated checks/tests use synthetic fixtures and never call a real provider/SMS service; owner-run live provider setup/verification and live deployment remain separate unclaimed steps. |

## Inline glossary

| Term | Meaning in this repository |
|---|---|
| `P0`..`P11` | Plan phases; only P0–P3 are within current owner mission, and P3+ need explicit owner command before starting. |
| Row / receipt | Plan row in `plan-status.json`; `receipt` records accepted evidence and review. Empty receipt = not accepted. |
| `P0-LDG-01` | Local Docker Development Readiness Gate, accepted 2026-12-19 for local synthetic scope only. |
| `P1-02`..`P1-04` / `GF-01`..`GF-05` | Graphify evaluation rows and gate evidence items; GF-05/formal D7 remain blocked. |
| `D6` | Unresolved commercial/provider contract gate (`release-ready=false`). |
| `D7` | Graphify gate; formal closure/production remains open despite local GF-01..GF-04 evidence. |
| `UI-BASE-01` | Template provenance/evidence gate for the pinned `satnaing/shadcn-admin` source. |
| Writer lease | Single-writer Git ref lock managed by `tools/zn_lease.py`/`.sh`; others are viewers while active. |
| Panel session / actor | Server-side session for an authenticated `panel_principals` row; actor is never replaced by a customer identity during support. |
| Support context | Time-limited admin access context (`support_sessions`, `X-Support-Id`) revalidated on every request, audited, and ended explicitly or on expiry/revocation. |
| Outbox / inbox / lease / fence | P2-04 durable PostgreSQL transport: queued result rows, transactional dedupe, worker lease with fencing token, Redis ID-only wakeup. |
| Masked projection | Server returns only allow-listed fields (e.g. masked account IDs); no private payloads or provider tokens. |
| Evidence level | Distinguishes executed local tests, static review, deterministic fixture, live/real delivery, and unrun/deferred gates. Never conflate a fake/mocked run with real delivery. |
| `PASS` / `FAIL` / `BLOCKED` / `HOLD` / `NOT RUN` | Reporting states used honestly: executed success, executed failure, blocked by missing dependency/evidence, held pending decision, or not executed. |

## Reading order

- **New contributor:** root `README.md` -> authority -> repository visibility/access policy -> business requirements -> V5 architecture -> [ADR-0002](02-architecture/adr-0002-local-docker-development-first.md) -> [gate report](07-plan/p0-local-development-gate-report.md) -> plan status.
- **Before acting as a writer or reviewer:** [repository access policy](00-governance/repository-access-policy.md) -> [writer-lease workflow](06-operations/writer-lease-workflow.md) -> [delivery gates and evidence](06-operations/delivery-gates-and-evidence.md) -> [gate report](07-plan/p0-local-development-gate-report.md) -> deferred draft [Phase B protection and CI plan](06-operations/phase-b-protection-and-ci-plan.md) only when separately authorized.
- **Before implementation:** `delivery-gates-and-evidence.md` -> `p0-local-development-gate-report.md` -> `conflicts-register.md` -> `gaps-and-missing-items.md` -> P1 local reports (capacity, Graphify evaluation, dependency review) -> module/API/UI contracts.
- **Before touching money or sending:** financial docs -> SMS engine docs -> security requirements -> architecture security/privacy.
- **Before UI work:** UI standards -> page map -> template pin and evidence rules in delivery gates.
- **Audit/provenance:** source register -> requirements extraction matrix -> historical material.

## Link and encoding verification

Run after the 2026-12-23 P2-05..P2-10 documentation reconciliation: relative Markdown links and in-document anchors are checked locally with a deterministic script; every documentation file is UTF-8 without BOM, LF line endings, and all JSON files parse. Result: **58 documentation files (54 Markdown, 4 JSON), 643 relative links (plus 3 anchor-only links) checked, 0 broken paths or anchors, 0 encoding/BOM/CRLF/JSON issues.**

## Structure rationale

- **One topic, one canonical reference.** Requirements state the obligation; architecture/domain docs explain boundaries; reports preserve evidence; analysis docs trace provenance.
- **Current vs historical is explicit.** Superseded RC11 material is not mixed silently into active rules; conflicts are resolved in the register.
- **Public-safe by construction.** Raw private sources, exact commercial values, gift amounts, secrets, and personal data stay out of Git. Reader-facing values are symbolic or rule-based, not copies of archive rate tables.
- **Plan status is evidence-driven.** Acceptance is recorded only with required evidence and independent review in `plan-status.json`; this tree does not carry status counts.
