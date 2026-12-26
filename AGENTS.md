# ZeeNet V5 — AI Agent Working Agreement

## Current owner amendment (2026-12-26)

The [ZN-R1 amendment](docs/07-plan/v5-rebuild-plan.md) supersedes older scope statements below. Local P0–P3 completion is authorized. P4 is not. Independent technical review, lease, five strict checks and PR-only integration are mandatory. Human second-member approval and external hosting belong to P11. Only the owner performs real SMS probes. Protect existing data and credentials. Local 8282 deployment requires verified backup, restore, rollback and successful gates.

## Historical engineering round (2026-12-25)

The owner authorized the engineering-method upgrade (six specialist roles, CI quality gates, server-side PR publication, targeted context, TDD, monitoring and release automation), without running Codex or Docker for this round. The engineering-method changes were published through PR #1; documentation consolidation is separately owner-authorized and does not authorize P3/P4 or a product-stack migration. See [engineering workflow](docs/06-operations/engineering-workflow.md). Historical decisions and receipts remain in project memory and the handoff.

## Start here (read narrowly)

1. Read the current [authority](docs/00-governance/authority-and-change-control.md) and this file; use `python -B tools/zn_context.py --task P2-01 --role architect` with the actual authorized row/role. For governance outside a row use `--task governance`.
2. Read only the returned canonical documents and role-specific section hints, applicable ledger row, latest relevant handoff section and changed code. Do not copy entire archives or rerun successful same-revision checks without cause.
3. Before any write verify current main SHA, clean baseline, scope and an active [writer lease](docs/06-operations/writer-lease-workflow.md). The only plan status source is [plan-status.json](docs/07-plan/plan-status.json); do not change status without real evidence and independent review.

## Six specialist roles (plus the commander)

| Role | Scope |
|---|---|
| `zn-product` | Product, requirements, research and acceptance criteria |
| `zn-architect` | Architecture, data, contracts and performance design |
| `zn-backend` | Laravel, PostgreSQL, Redis and backend implementation |
| `zn-frontend` | React/shadcn-admin, RTL, UX and frontend implementation |
| `zn-qa` | Tests, security checks and independent code review; no self-approval |
| `zn-platform` | GitHub, CI/CD, governance, safety, monitoring and release |

Commander assigns only necessary work, serially when agent work is used, carries concise handoff evidence, and performs ordinary deterministic work with scripts rather than model calls. Reviewer must be independent of change author; no synthetic reviewer/session/test claims. Six canonical GitHub profiles in [agent definitions](.github/agents) generate the six project-local OpenCode subagents in [.opencode/agents](.opencode/agents). Run `python -B tools/zn_agents.py check` for drift and `audit` before migrating old local files; global/runtime discovery remains a separate check. Read-only roles have edit/shell denied and writer roles ask for authorization in OpenCode. Do not use blanket auto-approval. Only the commander coordinates roles; subagents may not launch nested agents.

## Non-negotiable rules

- No tracked write without a valid lease, no force push, no stale base or bypass. The owner-authorized engineering candidate is limited to an isolated branch/PR using the same lease schema, expiry recovery, parent and expected-ref checks through GitHub APIs; never write main directly from this route. During Phase B rollout preserve the current official watcher for local checks; for PR candidates use its `--push-mode none` and the guarded PR workflow. Server-side checks remain pending until independently verified; do not activate protection before a green pilot and an eligible reviewer.
- Existing P0–P3 scope, P2 prerequisites, explicit P3/P4 permission, public-safe repository rules and owner-only live/provider/financial authorization remain binding. No secrets, real customer data, real SMS or commercial actions in tests. Synthetic credentials are generated outside the repository.
- Every behavior change starts from an acceptance test that fails for the intended missing behavior (RED), then minimal implementation (GREEN), then refactor with regression tests. Record actual red/green runs in the PR. The TDD gate verifies changed test pairing; independent review verifies real evidence. No edited assertion solely to conceal a defect.
- Run affected tests, contract checks, safety scan and independent review before requesting merge. GitHub CI uses native isolated services; PR code workflows have read-only tokens, no deployment secrets. The trusted base-only lease workflow may write only check metadata; never run PR-controlled code in that context. Never count Git push as deployment.
- Keep delivery receipts and status in the canonical ledger. Use PASS/FAIL/BLOCKED/NOT RUN/HOLD honestly. External gates (second member, VPS, D6, D7/GF-05, real provider, PERF-05, Horizon) stay open until real evidence. Authorized local work does not waive them.
- Report to the owner in Persian, with exact commit, actual checks, limitations and next action. Update [memory](docs/PROJECT_MEMORY.md) and [handoff](docs/PHASE_HANDOFF.md) only at real checkpoints. Historical reports are snapshots.

## Verification

`python -B tools/zn_quality.py --base <base-sha>` runs native static/ledger/TDD checks. Existing backend/browser/contracts/frontend/lint/template checks and immutable release procedures remain applicable; CI complements rather than fabricates their evidence. See [delivery gates](docs/06-operations/delivery-gates-and-evidence.md).

## Scope

No production cutover, permission change, real SMS, or merge is implied by candidate creation. For deployments use a protected, separately approved target and a verified release artifact; monitor only read-only health endpoints.
