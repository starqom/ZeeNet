# ZeeNet V5 documentation map

Start with the [local P0–P3 amendment](07-plan/v5-rebuild-plan.md), [workflow](06-operations/engineering-workflow.md) and [current handoff](PHASE_HANDOFF.md). Earlier estimates and role names in historical reports are not assignments or current counts.

Start with [AGENTS.md](../AGENTS.md), the [authority rules](00-governance/authority-and-change-control.md), [handoff](PHASE_HANDOFF.md), and the applicable ledger row selected by `python -B tools/zn_context.py --task <row-id> --role <role>`. Use `--task governance` for explicitly authorized work outside a row.

[plan-status.json](07-plan/plan-status.json) is the sole authoritative plan status/receipt/count source. Other files are requirements, constraints, evidence or dated observations; do not infer acceptance or deployment from them. Historical data is not live state. All four machine-readable contracts/registries remain separate; only the source register's refined document cross-references were redirected.

## Current canonical files

### 00-governance

- [authority-and-change-control.md](00-governance/authority-and-change-control.md)
- [conflicts-register.md](00-governance/conflicts-register.md)
- [gaps-and-missing-items.md](00-governance/gaps-and-missing-items.md)
- [repository-access-policy.md](00-governance/repository-access-policy.md)
- [repository-visibility.md](00-governance/repository-visibility.md)
- [source-register.json](00-governance/source-register.json)
- [source-register.md](00-governance/source-register.md)

### 01-requirements

- [business-requirements.md](01-requirements/business-requirements.md)

### 02-architecture

- [adr-0001-v5-platform-architecture.md](02-architecture/adr-0001-v5-platform-architecture.md)
- [adr-0002-local-docker-development-first.md](02-architecture/adr-0002-local-docker-development-first.md)
- [adr-0003-public-repository.md](02-architecture/adr-0003-public-repository.md)
- [adr-0004-local-account-boundaries.md](02-architecture/adr-0004-local-account-boundaries.md)
- [data-and-integration.md](02-architecture/data-and-integration.md)
- [module-boundaries.md](02-architecture/module-boundaries.md)
- [openapi.json](02-architecture/openapi.json)
- [v5-architecture.md](02-architecture/v5-architecture.md)

### 03-finance

- [wallet-and-billing.md](03-finance/wallet-and-billing.md)

### 04-sms-engine

- [result-v1.schema.json](04-sms-engine/result-v1.schema.json)
- [sms-engine-contract.md](04-sms-engine/sms-engine-contract.md)

### 05-ui

- [page-map.md](05-ui/page-map.md)
- [ui-and-ux-standards.md](05-ui/ui-and-ux-standards.md)

### 06-operations

- [capacity-and-performance.md](06-operations/capacity-and-performance.md)
- [delivery-gates-and-evidence.md](06-operations/delivery-gates-and-evidence.md)
- [engineering-workflow.md](06-operations/engineering-workflow.md)
- [writer-lease-workflow.md](06-operations/writer-lease-workflow.md)

### 07-plan

- [p0-01-execution-report.md](07-plan/p0-01-execution-report.md)
- [p0-03-execution-report.md](07-plan/p0-03-execution-report.md)
- [p0-04-execution-report.md](07-plan/p0-04-execution-report.md)
- [p0-05-execution-report.md](07-plan/p0-05-execution-report.md)
- [p0-11-execution-report.md](07-plan/p0-11-execution-report.md)
- [p0-17-execution-report.md](07-plan/p0-17-execution-report.md)
- [p0-local-development-gate-report.md](07-plan/p0-local-development-gate-report.md)
- [p1-01-capacity-report.md](07-plan/p1-01-capacity-report.md)
- [p1-05-local.md](07-plan/p1-05-local.md)
- [p1-06-source.md](07-plan/p1-06-source.md)
- [p1-graphify-evaluation-report.md](07-plan/p1-graphify-evaluation-report.md)
- [p1-ui-review.md](07-plan/p1-ui-review.md)
- [p2-04-outbox-review.md](07-plan/p2-04-outbox-review.md)
- [p2-05-10-panel-review.md](07-plan/p2-05-10-panel-review.md)
- [p2-access-review.md](07-plan/p2-access-review.md)
- [plan-status.json](07-plan/plan-status.json)
- [v5-rebuild-plan.md](07-plan/v5-rebuild-plan.md)
- [zn-r1-panel-review.md](07-plan/zn-r1-panel-review.md)

### 08-analysis

- [historical-and-superseded-material.md](08-analysis/historical-and-superseded-material.md)
- [requirements-extraction-matrix.md](08-analysis/requirements-extraction-matrix.md)

### Start here

- [PHASE_HANDOFF.md](PHASE_HANDOFF.md)
- [PROJECT_MEMORY.md](PROJECT_MEMORY.md)
- [README.md](README.md)

## Consolidation crosswalk (2026-12-25)

The 11 files below were incorporated in related canonical files. Original full text remains available at the pinned pre-consolidation commit; retained ledger receipts and referenced evidence files were not removed. Historical reports may quote the original filenames. Current links resolve to the consolidated sections. No requirements, scope, archive hashes, public-safety rules or approval gates are superseded by this change.

| Original (immutable Git history) | Current section |
|---|---|
| [non-functional-requirements.md](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/01-requirements/non-functional-requirements.md) | [business-requirements.md](01-requirements/business-requirements.md#consolidated-non-functional-requirements) |
| [security-and-access-requirements.md](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/01-requirements/security-and-access-requirements.md) | [business-requirements.md](01-requirements/business-requirements.md#consolidated-security-and-access-requirements) |
| [security-and-privacy.md](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/02-architecture/security-and-privacy.md) | [data-and-integration.md](02-architecture/data-and-integration.md#consolidated-security-and-privacy) |
| [refunds-and-settlement.md](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/03-finance/refunds-and-settlement.md) | [wallet-and-billing.md](03-finance/wallet-and-billing.md#consolidated-refunds-and-settlement) |
| [campaign-and-messaging-rules.md](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/04-sms-engine/campaign-and-messaging-rules.md) | [sms-engine-contract.md](04-sms-engine/sms-engine-contract.md#consolidated-campaign-and-messaging-rules) |
| [inbox-and-monitoring.md](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/04-sms-engine/inbox-and-monitoring.md) | [sms-engine-contract.md](04-sms-engine/sms-engine-contract.md#consolidated-inbox-and-monitoring) |
| [phase-b-protection-and-ci-plan.md](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/06-operations/phase-b-protection-and-ci-plan.md) | [engineering-workflow.md](06-operations/engineering-workflow.md#consolidated-phase-b-protection-and-ci-plan) |
| [p0-local-review.md](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/07-plan/p0-local-review.md) | [p0-local-development-gate-report.md](07-plan/p0-local-development-gate-report.md#consolidated-p0-local-review) |
| [p1-dependency-review.md](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/07-plan/p1-dependency-review.md) | [p1-graphify-evaluation-report.md](07-plan/p1-graphify-evaluation-report.md#consolidated-p1-dependency-review) |
| [p1-local-comparison.md](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/07-plan/p1-local-comparison.md) | [p1-graphify-evaluation-report.md](07-plan/p1-graphify-evaluation-report.md#consolidated-p1-local-comparison) |
| [p1-start-readiness-assessment.md](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/07-plan/p1-start-readiness-assessment.md) | [p1-graphify-evaluation-report.md](07-plan/p1-graphify-evaluation-report.md#consolidated-p1-start-readiness-assessment) |

## Reading discipline

- Product: relevant requirements sections and blocker facts; no full archive load.
- Architect/backend/frontend: role-specific boundaries, contracts and evidence only.
- QA/platform: relevant gate, test and security/rollout sections; independent review and live authorization remain mandatory.
- The complete previous navigation map and long historical summaries are pinned: [map](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/README.md), [memory](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/PROJECT_MEMORY.md), [handoff](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/PHASE_HANDOFF.md). All source/provenance evidence remains in the repository history.
