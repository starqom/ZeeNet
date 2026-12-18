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
│   └── verify_p0_08_09_10.sh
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
    │   └── writer-lease-workflow.md
    ├── 07-plan/
    │   ├── v5-rebuild-plan.md
    │   ├── plan-status.json
    │   ├── p0-01-execution-report.md
    │   ├── p0-03-execution-report.md
    │   ├── p0-04-execution-report.md
    │   └── p0-05-execution-report.md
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
| `tools/zn_shift.py`, `tools/zn_shift.sh` | Independent P0-06/P0-07 agent-agnostic team bootstrap/shift CLI + shared Bash wrapper: `bootstrap`, `sync`/`sync --check`, `validate`, `status`, shared `launch` for OpenCode/Claude Code/Codex |
| `tools/verify_p0_06_07.py`, `tools/verify_p0_06_07.sh` | Deterministic local P0-06/P0-07 fixture verification (bootstrap, wrapper/launcher, sync/stale, network loss, conflicts, crashed lock expiry, corrupt lock); no GitHub mutation, force-push, auto-stash, or container start |
| `tools/zn_ops.py`, `tools/zn_ops.sh` | Independent P0-08/P0-09/P0-10 local ops CLI + shared Bash wrapper: debounced lease-guarded watcher with affected checks, receipt, fast-forward commit/push (no force-push/auto-stash/deletion); secret/sensitive/private-data scanner; single-source Persian RTL A4 dashboard generator with `--watch` refresh and **Unknown** VPS version |
| `tools/verify_p0_08_09_10.py`, `tools/verify_p0_08_09_10.sh` | Deterministic local P0-08/P0-09/P0-10 fixture verification (single watcher lock, lease/session block, debounce reset, affected-test failure/worktree-change/stale-base blocks, receipt/commit/push/lease checkpoint, synthetic secret/sensitive-data negatives, A4/RTL dashboard counts/blocks/versions, `--watch` auto-refresh); no GitHub/VPS mutation or row acceptance |
| `docs/README.md` | This map, reading order, and structure rationale |
| `00-governance/authority-and-change-control.md` | Source precedence, status vocabulary, change and acceptance rules |
| `00-governance/repository-visibility.md` | Public/private status, private-before-P4 guardrail, publishable vs forbidden material |
| `00-governance/repository-access-policy.md` | P0-05 access policy (pending row): five-developer seats, MFA/personal credentials, least privilege, writer-lease/viewer rules, owner-confirmed Phase A `main` protection, remaining Phase B server-side targets |
| `00-governance/source-register.md` | Human-readable classification of all 67 sources, archive integrity summary |
| `00-governance/source-register.json` | Machine-readable source inventory with hashes, classes, authority, disposition |
| `00-governance/conflicts-register.md` | Older/current conflicts and how each is resolved or still open |
| `00-governance/gaps-and-missing-items.md` | Missing `AGENTS.md`, missing evidence, open owner/architecture inputs |
| `01-requirements/business-requirements.md` | Current product model, roles, journeys, contacts, recipients, providers, campaigns |
| `01-requirements/security-and-access-requirements.md` | Identity, OTP/2FA, authorization, sensitive data, files/exports, threat controls |
| `01-requirements/non-functional-requirements.md` | Reliability, performance, recoverability, observability, localization, engineering quality |
| `02-architecture/adr-0001-v5-platform-architecture.md` | Accepted V5 platform architecture ADR (P0-02): Laravel/Docker/VPS, PostgreSQL, Redis, SMS-engine boundary, template-first UI, gates and consequences |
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
| `06-operations/delivery-gates-and-evidence.md` | D6/D7/UI-BASE-01 gates, host blocks, acceptance and four-line reporting rules, P0-05 Phase A protection evidence, and P0-06..P0-10 independent local tooling evidence and blockers |
| `06-operations/writer-lease-workflow.md` | P0-05 shared writer-lease commands, exit codes, shift/viewer/recovery procedures, and OpenCode/Claude Code/Codex protocol |
| `07-plan/v5-rebuild-plan.md` | Refined V5 plan summary, phase counts, P0 queue, privacy status |
| `07-plan/plan-status.json` | Machine-readable sanitized plan snapshot: 118 rows, 4 accepted (P0-01, P0-02, P0-03, P0-04), 114 pending, public with guardrail |
| `07-plan/p0-01-execution-report.md` | P0-01 scope, accepted evidence, independent review result, non-claims, four-line report |
| `07-plan/p0-03-execution-report.md` | Accepted P0-03 environment validation: exact tool versions, resources, access, container probe, ADR-0001 compatibility, checklist, and review record |
| `07-plan/p0-04-execution-report.md` | Accepted P0-04 minimal Docker Compose infrastructure baseline: pinned images, profiles, private network, volumes, secrets, resource limits, verification evidence, checklist, and review record |
| `07-plan/p0-05-execution-report.md` | Pending P0-05 independent deliverables: access policy, writer-lease tooling, local deterministic lease verification transcript, read-only GitHub capability snapshot, blocked second-member/unauthorized-push evidence, candidate review record |
| `08-analysis/requirements-extraction-matrix.md` | Traceability from source documents to refined requirement topics |
| `08-analysis/historical-and-superseded-material.md` | What is historical only and must not guide active implementation |

## Reading order

- **New contributor:** root `README.md` -> authority -> repository visibility/access policy -> business requirements -> V5 architecture -> plan status.
- **Before acting as a writer or reviewer:** [repository access policy](00-governance/repository-access-policy.md) -> [writer-lease workflow](06-operations/writer-lease-workflow.md) -> [delivery gates and evidence](06-operations/delivery-gates-and-evidence.md).
- **Before implementation:** `delivery-gates-and-evidence.md` -> `conflicts-register.md` -> `gaps-and-missing-items.md` -> domain-specific requirement and architecture docs.
- **Before touching money or sending:** financial docs -> SMS engine docs -> security requirements -> architecture security/privacy.
- **Before UI work:** UI standards -> template pin and evidence rules in delivery gates.
- **Audit/provenance:** source register -> requirements extraction matrix -> historical material.

## Structure rationale

- **One topic, one canonical doc.** Requirements state the obligation; architecture/domain docs explain boundaries and constraints; analysis docs trace provenance.
- **Current vs historical is explicit.** Superseded RC11 material is not mixed silently into active rules; conflicts are resolved in the register.
- **Public-safe by construction.** Raw private sources, exact commercial values, gift amounts, secrets, and personal data stay out of Git. Reader-facing values are symbolic or rule-based, not copies of archive rate tables.
- **Plan status is evidence-driven.** This tree summarizes the refined snapshot; the archived source plan is not mutated, and acceptance is recorded only with required evidence and independent review.
