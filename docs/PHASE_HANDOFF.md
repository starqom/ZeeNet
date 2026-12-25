# ZeeNet V5 — current handoff

2026-12-25 UTC; [ledger](07-plan/plan-status.json) is the only status source. Last verified public main before this documentation candidate: `ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6` (PR #1). Re-read live main/lease/ledger at each shift. [Prior full historical handoff](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/PHASE_HANDOFF.md).

## Current status

- Engineering upgrade published on main. [CI run 51688664551](https://github.com/starqom/ZeeNet/actions/runs/51688664551): Static, Backend and Frontend PASS, Release Artifact PASS; Deploy SKIPPED. Verified production readiness is false. No actual host or live deployment changed. Owner-authorized docs consolidation preserves 118-row ledger, contracts and evidence. No status edit.
- Dated ledger snapshot 118 total / 27 accepted / 91 pending, P2 10/10 locally tested; P3 rows pending and no P3 start command in this documentation round. P4+ prohibited without specific authorization. Check live ledger rather than snapshot counts.
- Last historical local live evidence: `59e1508` at localhost:8282, not verified or mutated in this round; [deployment and performance record](06-operations/capacity-and-performance.md). [P2 access](07-plan/p2-access-review.md), [outbox](07-plan/p2-04-outbox-review.md), [panel](07-plan/p2-05-10-panel-review.md) are the accepted local evidence, not proof of real login, SMS, capacity or production.

## Next authorized work

1. Inspect current main, clean checkout and shared lease. Use `python -B tools/zn_context.py --task governance --role platform` for current governance or exact authorized row for product. Reacquire before writes. Do not bypass main protection or force push.
2. Validate and publish only through guarded, independently reviewed changes. Check [engineering workflow](06-operations/engineering-workflow.md), including exact-head native gates and production readiness. CI is active; mandatory Phase B checks require actual GitHub administration, trusted lease-guard pilot, and an eligible independent review. Do not claim that controls are mandatory until read back.
3. Monitoring and deployment require verified target, protected environment, approved host hook and rollback evidence. The specialist candidate adds six generated native OpenCode profiles and deterministic local migration: run tools/zn_agents.py check/audit/migrate only after the reviewed revision is local; apply is explicit and reversible. Global overrides and actual local runtime still require verification. Do not start P3/real production work without explicit separate authorization.
4. [Gaps register](00-governance/gaps-and-missing-items.md) owns D6/D7, external member/VPS, capacity and other deferred gates. Report Persian PASS/FAIL/HOLD/NOT RUN and exact revision; release lease at end.

For technical details read the current [map](README.md), [memory](PROJECT_MEMORY.md) and relevant canonical section only. Historical full pre-consolidation records remain at the pinned commit.
