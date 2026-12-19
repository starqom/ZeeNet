# ZeeNet V5 Documentation Map

This is the proposed documentation structure for the public, refined ZeeNet V5 baseline. It separates current requirements and architecture from historical material, keeps decisions traceable to archive-relative sources, and gives each topic a single canonical home.

## Proposed structure

```text
.
├── .gitattributes
├── .gitignore
├── README.md
├── infra/
│   ├── README.md
│   ├── compose.yaml
│   ├── env/
│   ├── nginx/
│   ├── php/
│   ├── redis/
│   ├── smoke/
│   ├── stack.sh
│   └── verify.sh
├── release/
│   └── runtime.lock.json
├── tools/
│   ├── zn_lease.py
│   ├── zn_lease.sh
│   ├── verify_p0_05.py
│   ├── verify_p0_05.sh
│   ├── probe_github_access.py
│   ├── main_protection.py
│   ├── zn_shift.py
│   ├── zn_shift.sh
│   ├── verify_p0_06_07.py
│   ├── verify_p0_06_07.sh
│   ├── zn_ops.py
│   ├── zn_ops.sh
│   ├── verify_p0_08_09_10.py
│   ├── verify_p0_08_09_10.sh
│   ├── zn_release.py
│   ├── zn_release.sh
│   ├── verify_p0_11.py
│   ├── verify_p0_11.sh
│   ├── zn_recovery.py
│   ├── zn_recovery.sh
│   ├── verify_p0_14_16.py
│   ├── verify_p0_14_16.sh
│   ├── zn_template.py
│   ├── verify_p0_17.py
│   ├── verify_p0_17.sh
│   ├── zn_checklist.py
│   ├── measure_p1_01.py
│   ├── p1_graph_evidence.py
│   └── graph_check.py
└── docs/
    ├── README.md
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
    │   ├── v5-architecture.md
    │   ├── data-and-integration.md
    │   └── security-and-privacy.md
    ├── 03-finance/
    │   ├── wallet-and-billing.md
    │   └── refunds-and-settlement.md
    ├── 04-sms-engine/
    │   ├── sms-engine-contract.md
    │   ├── campaign-and-messaging-rules.md
    │   └── inbox-and-monitoring.md
    ├── 05-ui/
    │   └── ui-and-ux-standards.md
    ├── 06-operations/
    │   ├── capacity-and-performance.md
    │   ├── delivery-gates-and-evidence.md
    │   ├── phase-b-protection-and-ci-plan.md
    │   └── writer-lease-workflow.md
    ├── 07-plan/
    │   ├── v5-rebuild-plan.md
    │   ├── plan-status.json
    │   ├── p0-01-execution-report.md
    │   ├── p0-03-execution-report.md
    │   ├── p0-04-execution-report.md
    │   ├── p0-05-execution-report.md
    │   ├── p0-11-execution-report.md
    │   ├── p0-17-execution-report.md
    │   ├── p0-local-development-gate-report.md
    │   ├── p1-01-capacity-report.md
    │   ├── p1-graphify-evaluation-report.md
    │   ├── p1-dependency-review.md
    │   └── p1-start-readiness-assessment.md
    └── 08-analysis/
        ├── requirements-extraction-matrix.md
        └── historical-and-superseded-material.md
```

## Document ownership and purpose

| Path | Purpose |
|---|---|
| `README.md` | Repository entry point, current status, guardrails, non-claims |
| `infra/README.md` | P0-04 minimal Docker Compose infrastructure baseline: pinned images, environment profiles, networks, secrets, limits, commands, verification, non-claims |
| `tools/zn_lease.py`, `tools/zn_lease.sh` | P0-05 agent-agnostic writer-lease CLI + shared Bash wrapper (row pending acceptance; cooperative client-side control) |
| `tools/verify_p0_05.py`, `tools/verify_p0_05.sh` | Deterministic local P0-05 lease verification against a temporary bare remote; no GitHub or Docker dependency |
| `tools/probe_github_access.py` | Read-only GitHub server-side access-control state/capability probe; GET requests only |
| `tools/main_protection.py` | Owner-confirmed Phase A classic branch-protection plan/apply helper for `main`; read-only by default, explicit `--apply --confirm-owner` required for the single PUT mutation |
| `tools/zn_shift.py`, `tools/zn_shift.sh` | Independent P0-06/P0-07 agent-agnostic team bootstrap/shift CLI + shared Bash wrapper: `bootstrap`, `sync`/`sync --check`, `stop`, `end-shift`, `recover`, `validate`, `status`, shared `launch` for OpenCode/Claude Code/Codex |
| `tools/verify_p0_06_07.py`, `tools/verify_p0_06_07.sh` | Deterministic local P0-06/P0-07 fixture verification (bootstrap, wrapper/launcher, sync/stale, network loss, conflicts, crashed lock expiry, corrupt lock); no GitHub mutation, force-push, auto-stash, or container start |
| `tools/zn_ops.py`, `tools/zn_ops.sh` | P0-08/P0-09/P0-10 local ops CLI + shared Bash wrapper: debounced lease-guarded watcher with affected checks, receipt, fast-forward commit/push (no force-push/auto-stash/deletion); secret/sensitive/private-data scanner; Persian RTL A4 dashboard generator reading status rows/ticks/percentage/active step from `plan-status.json` plus blocker labels from the canonical gaps register, with `--watch` refresh, separate local/GitHub/VPS cards, and the `data-version="vps"` card labeled `نسخه VPS` showing **Unknown** until real deployment, and the accepted `P0-LDG-01` gate/deferred-scope section from `plan-status.json` (gate accepted 2026-12-19; P0-10 accepted local scope; P0-08/P0-09 pending) |
| `tools/verify_p0_08_09_10.py`, `tools/verify_p0_08_09_10.sh` | Deterministic local P0-08/P0-09/P0-10 fixture verification (single watcher lock, lease/session block, debounce reset, affected-test failure/worktree-change/stale-base blocks, receipt/commit/push/lease checkpoint, synthetic secret/sensitive-data negatives, A4/RTL dashboard counts/blocks/versions/gate section, `--watch` auto-refresh); no GitHub/VPS mutation or row acceptance |
| `tools/zn_release.py`, `tools/zn_release.sh` | P0-11 accepted local immutable-release pipeline CLI + shared Bash wrapper (`inspect`, `release`, `verify-manifest`): reads only fixed-revision Git objects, enforces clean HEAD/worktree, lock/lint/build/scan/health/manifest gates, revision-scoped immutable image tag and ignored manifest; no code-sync/Git/registry/VPS mutation |
| `tools/verify_p0_11.py`, `tools/verify_p0_11.sh` | Deterministic local P0-11 fixture verification against temporary Git repos and the local Docker daemon: lock/tamper/fixed-revision/forbidden-instruction/PECL/healthcheck negatives, failing build/scan/health gates create no tag/manifest, immutable-tag conflict, positive release, manifest verification; local fixture scope only; accepted as P0-11 evidence |
| `tools/zn_recovery.py`, `tools/zn_recovery.sh` | P0-14/P0-16 local test-profile helper (pending/deferred external gate): PostgreSQL custom-format backup/restore with confirmation/digest guards, Redis protection check/manual snapshot backup, local image deploy/rollback with real health and data checks, automatic restoration of the previous healthy image, and ignored local state; never contacts GitHub/registry/VPS and never removes named volumes |
| `tools/verify_p0_14_16.py`, `tools/verify_p0_14_16.sh` | Deterministic local P0-14/P0-16 synthetic-data verification: PostgreSQL dump/restore negative cases and destructive-loss restore, Redis AOF/protection/snapshot/isolated restore, restart persistence, controlled unhealthy release failure, stale/no-op deploy and stale-state refusal, rollback rejection, and healthy rollback with data intact; local test profile only, no row acceptance |
| `tools/zn_template.py` | P0-17 accepted read-only upstream template provenance inspector (`inspect`): reads local Git objects from an approved mirror at the pinned commit, verifies commit/tree/parent/blobs/file count/license/package/lock metadata, fails closed on mismatch; no seed/copy/install command |
| `tools/verify_p0_17.py`, `tools/verify_p0_17.sh` | P0-17 accepted deterministic provenance verification and ignored witness snapshot writer (`.zeenet/local/template/witness.json`): synthetic mismatch/malformed negatives, upstream identity check, witness/ignored-path guard, refuses `web/` or `.zeenet/template/base.json`; read-only scope |
| `tools/zn_checklist.py` | Shared receipt digest helper: LF/UTF-8-no-BOM SHA-256 for the Graphify report path contract (`digest(path)`) and CLI `digest <path>`; no evidence creation or approval |
| `tools/measure_p1_01.py` | P1-01 bounded local Docker `test`-profile capacity measurement: approved ceilings/scenarios/thresholds, idle/load CPU and memory, `/healthz` and `/` p95/p99, `pgbench` SELECT, Redis operations/eviction, disk floor, cost and stop conditions; raw JSON stays under Git-ignored `.zeenet/local/p1-01/`, never removes named volumes |
| `tools/p1_graph_evidence.py` | P1 local Graphify GF-01..GF-04 evidence harness: real approved CLI execution in isolated local environment, sensitive-environment stripping, loopback-only network guard, current-state query/explain/path evidence, clean/dirty scan controls, stale-graph rejection/refresh/diff/pre-merge control; no GF-05 fabrication, no `.zeenet/reports/Graphify.json`, raw artifacts stay under Git-ignored `.zeenet/local/graphify/` |
| `tools/graph_check.py` | Fail-closed local D7 structural checker and LF-normalized scope fingerprint (`--fingerprint`): validates provenance, local run/graph/report structure, freshness, receipt `facts.graph_sha256` linkage; reports missing report as blocked and cannot prove attribution or benchmark correctness |
| `release/runtime.lock.json` | P0-11 release lock: pinned base digest, image version, PECL `redis-6.3.0`, required/forbidden extensions, SHA-256 of locked `infra/php` context inputs, healthcheck path, runtime scan policy and size budget |
| `docs/README.md` | This map, reading order, and structure rationale |
| `00-governance/authority-and-change-control.md` | Source precedence, status vocabulary, change and acceptance rules |
| `00-governance/repository-visibility.md` | Public/private status, private-before-P4 guardrail, publishable vs forbidden material |
| `00-governance/repository-access-policy.md` | P0-05 access policy (pending row): five-developer seats, MFA/personal credentials, least privilege, writer-lease/viewer rules, owner-confirmed Phase A `main` protection, deferred Phase B server-side targets, suspended second-member/device evidence |
| `00-governance/source-register.md` | Human-readable classification of all 67 sources, archive integrity summary |
| `00-governance/source-register.json` | Machine-readable source inventory with hashes, classes, authority, disposition |
| `00-governance/conflicts-register.md` | Older/current conflicts and how each is resolved or still open |
| `00-governance/gaps-and-missing-items.md` | Missing `AGENTS.md`, missing evidence, open owner/architecture inputs |
| `01-requirements/business-requirements.md` | Current product model, roles, journeys, contacts, recipients, providers, campaigns |
| `01-requirements/security-and-access-requirements.md` | Identity, OTP/2FA, authorization, sensitive data, files/exports, threat controls |
| `01-requirements/non-functional-requirements.md` | Reliability, performance, recoverability, observability, localization, engineering quality |
| `02-architecture/adr-0001-v5-platform-architecture.md` | Accepted V5 platform architecture ADR (P0-02): Laravel/Docker/VPS, PostgreSQL, Redis, SMS-engine boundary, template-first UI, gates and consequences; sequencing amended by ADR-0002 |
| `02-architecture/adr-0002-local-docker-development-first.md` | Sequencing amendment (2026-12-19): local Docker development through the final stage, VPS/real deployment testing deferred to pre-official-release, second-device testing suspended, external dependencies non-blocking, `P0-LDG-01` owner-approved and independently accepted 2026-12-19 with P1 entered in local Docker scope at entry all P1 rows pending; P1-01 accepted 2026-12-20 for bounded local capacity measurement only, 13 P1 rows pending |
| `02-architecture/v5-architecture.md` | Active target architecture vs historical runtime, deployment and environment boundaries |
| `02-architecture/data-and-integration.md` | Module/entity ownership, data rules, durable messaging, API/report/export boundaries |
| `02-architecture/security-and-privacy.md` | Trust boundaries, data classification, secret/PII handling, privacy architecture |
| `03-finance/wallet-and-billing.md` | IRR integer policy, wallet, top-up/tax, panel purchase, gifts, pricing snapshots, invoices |
| `03-finance/refunds-and-settlement.md` | Reservation/release/settlement lifecycle, billable statuses, refund destination, aggregated refund row |
| `04-sms-engine/sms-engine-contract.md` | Replaceable engine boundary, ownership, queue/lease/idempotency, adapter contract |
| `04-sms-engine/campaign-and-messaging-rules.md` | Campaign limits, recipient rules, scheduling, segmentation boundary, polling, reporting |
| `04-sms-engine/inbox-and-monitoring.md` | Inbound inbox ACL, monitoring domains, incident handling, reports/exports |
| `05-ui/ui-and-ux-standards.md` | Template pin, Iranian RTL/Jalali/rial UI rules, tables, cards, modal, privacy projection |
| `06-operations/capacity-and-performance.md` | Capacity target, experiments, metrics, stop conditions, host constraints |
| `06-operations/delivery-gates-and-evidence.md` | D6/D7/UI-BASE-01 gates, accepted `P0-LDG-01` local-development readiness gate and deferred external gates, acceptance and four-line reporting rules, accepted P0-10/P0-11/P0-17 scope, pending P0-05..P0-09 local tooling evidence, local P0-14/P0-16 synthetic recovery/rollback checks, independently reviewed P1 local evidence with P1-01 accepted 2026-12-20 for bounded local capacity measurement only (13 P1 rows pending), and Phase B status |
| `06-operations/phase-b-protection-and-ci-plan.md` | Draft Phase B GitHub protection and CI plan (deferred): current baseline, personal/organization/private options, required PR/lease check design, CI security boundary, onboarding/MFA, temporary write grants, owner-gated rollout, rollback, and non-claims; no setting applied |
| `06-operations/writer-lease-workflow.md` | P0-05 shared writer-lease commands, exit codes, shift/viewer/recovery procedures (including `zn_shift stop`/`end-shift`/`recover`), and OpenCode/Claude Code/Codex protocol |
| `07-plan/v5-rebuild-plan.md` | Refined V5 plan summary, phase counts, local-Docker-first sequencing and accepted `P0-LDG-01` status, P0 queue, P1 entry status, privacy status |
| `07-plan/plan-status.json` | Machine-readable sanitized plan snapshot: 118 rows, 8 accepted (P0-01, P0-02, P0-03, P0-04, P0-10, P0-11, P0-17, P1-01), 110 pending, active phase P1, public with guardrail, and accepted `development_gate` for `P0-LDG-01`; P1-01 accepted 2026-12-20 for bounded local capacity measurement only; 13 P1 rows and GF-05 remain pending, no Graphify report exists |
| `07-plan/p0-01-execution-report.md` | P0-01 scope, accepted evidence, independent review result, non-claims, four-line report |
| `07-plan/p0-03-execution-report.md` | Accepted P0-03 environment validation: exact tool versions, resources, access, container probe, ADR-0001 compatibility, checklist, and review record |
| `07-plan/p0-04-execution-report.md` | Accepted P0-04 minimal Docker Compose infrastructure baseline: pinned images, profiles, private network, volumes, secrets, resource limits, verification evidence, checklist, and review record |
| `07-plan/p0-05-execution-report.md` | Pending P0-05 independent deliverables: access policy, writer-lease tooling, local deterministic lease verification transcript, read-only GitHub capability snapshot, suspended second-member/unauthorized-push evidence, candidate review record, and pointer to the draft Phase B plan |
| `07-plan/p0-11-execution-report.md` | Accepted P0-11 immutable-release pipeline: hardened runtime Dockerfile, release lock, gate design, deterministic fixture transcript, actual local release evidence at fixed revision `40eb10b9d67d`, independent review record, non-claims (no registry/CI/VPS) |
| `07-plan/p0-local-development-gate-report.md` | Accepted `P0-LDG-01` local-development readiness gate: criteria and evidence, deferred external gates, independent review checklist, acceptance record, non-claims; owner approval and independent read-only review PASS recorded 2026-12-19; P1 entered in local scope with all rows pending at entry (P1-01 later accepted 2026-12-20) |
| `07-plan/p1-01-capacity-report.md` | P1-01 owner-approved pre-load local limits/scenarios/thresholds/cost and bounded PASS measurements on the existing test profile; tooling-defect note, reproduction, non-claims; independent review PASS and P1-01 accepted 2026-12-20 with non-blocking observations recorded; receipt in `plan-status.json` |
| `07-plan/p1-graphify-evaluation-report.md` | P1 Graphify evaluation: owner-approved provenance/offline isolated install, real local GF-01..GF-04 PASS evidence included in independent review PASS on 2026-12-20, GF-05/D7 blocker, absent `.zeenet/reports/Graphify.json`, non-claims; P1-02..P1-04 remain pending with no receipts |
| `07-plan/p1-dependency-review.md` | P1-06/P1-07 read-only dependency review: pinned upstream package/lock facts, banned Vite/Axios versions, compatible candidate `vite 7.3.8`/`axios 1.22.0` with OSV check, no install/lock edit/seed, non-claims; candidate scope confirmed in independent review; rows remain pending |
| `07-plan/p1-start-readiness-assessment.md` | P1 local status: environment/tooling observations, D7 Graphify local evidence and GF-05 blocker, UI-BASE-01/dependency candidate status, accepted P1-01 capacity measurement (2026-12-20), 13 P1 rows pending, no other acceptance |
| `07-plan/p0-17-execution-report.md` | Accepted P0-17 read-only upstream provenance: pinned commit/tree/blobs/license/package/lock, banned dependency versions for P1 review, witness snapshot, deterministic verifier transcript, independent review record, no-seeding evidence |
| `08-analysis/requirements-extraction-matrix.md` | Traceability from source documents to refined requirement topics |
| `08-analysis/historical-and-superseded-material.md` | What is historical only and must not guide active implementation |

## Reading order

- **New contributor:** root `README.md` -> authority -> repository visibility/access policy -> business requirements -> V5 architecture -> [ADR-0002](02-architecture/adr-0002-local-docker-development-first.md) -> [gate report](07-plan/p0-local-development-gate-report.md) -> plan status.
- **Before acting as a writer or reviewer:** [repository access policy](00-governance/repository-access-policy.md) -> [writer-lease workflow](06-operations/writer-lease-workflow.md) -> [delivery gates and evidence](06-operations/delivery-gates-and-evidence.md) -> [gate report](07-plan/p0-local-development-gate-report.md) -> deferred draft [Phase B protection and CI plan](06-operations/phase-b-protection-and-ci-plan.md) only when separately authorized.
- **Before implementation:** `delivery-gates-and-evidence.md` -> `p0-local-development-gate-report.md` -> `conflicts-register.md` -> `gaps-and-missing-items.md` -> `p1-start-readiness-assessment.md` and the P1 local preparation reports (capacity, Graphify evaluation, dependency review) -> domain-specific requirement and architecture docs.
- **Before touching money or sending:** financial docs -> SMS engine docs -> security requirements -> architecture security/privacy.
- **Before UI work:** UI standards -> template pin and evidence rules in delivery gates.
- **Audit/provenance:** source register -> requirements extraction matrix -> historical material.

## Structure rationale

- **One topic, one canonical doc.** Requirements state the obligation; architecture/domain docs explain boundaries and constraints; analysis docs trace provenance.
- **Current vs historical is explicit.** Superseded RC11 material is not mixed silently into active rules; conflicts are resolved in the register.
- **Public-safe by construction.** Raw private sources, exact commercial values, gift amounts, secrets, and personal data stay out of Git. Reader-facing values are symbolic or rule-based, not copies of archive rate tables.
- **Plan status is evidence-driven.** This tree summarizes the refined snapshot; the archived source plan is not mutated, and acceptance is recorded only with required evidence and independent review.
