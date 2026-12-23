# ZeeNet V5 — AI Agent Working Agreement

This is the current working agreement for AI agents in the public ZeeNet V5 working repository. It is a new V5 memory document, **not** the missing historical `rc11-final/AGENTS.md` recorded as G-01 in the [gaps register](docs/00-governance/gaps-and-missing-items.md); that archive-provenance gap remains open. This file grants no authority beyond the owner's actual instructions and repository controls.

## Read before acting

1. [Authority and change control](docs/00-governance/authority-and-change-control.md) and [delivery gates and evidence](docs/06-operations/delivery-gates-and-evidence.md).
2. The applicable row in [`docs/07-plan/plan-status.json`](docs/07-plan/plan-status.json), including its `task`, `evidence_required`, `status`, `receipt`, and `compliance_note`.
3. [Project memory](docs/PROJECT_MEMORY.md) and the latest [phase handoff](docs/PHASE_HANDOFF.md).
4. [ADR-0004 local account boundaries](docs/02-architecture/adr-0004-local-account-boundaries.md), [module boundaries](docs/02-architecture/module-boundaries.md), and the [writer lease workflow](docs/06-operations/writer-lease-workflow.md) before any write.

## Non-negotiable rules

- **Single status source.** `docs/07-plan/plan-status.json` is the only authoritative ledger for row status, receipts, counts, phase order, and percentages. The Persian dashboard at `.zeenet/local/dashboard/index.html` is generated from it. Do not create or maintain a parallel status/checklist source. Snapshot numbers in prose are context only; re-read the ledger before acting.
- **Persian owner reporting and honest evidence.** Report to the owner in Persian. Never claim a test, review, or live action that was not actually run. Use PASS, FAIL, BLOCKED, NOT RUN, and HOLD only for what they mean. A static code/document review, an exit-zero wrapper, a mocked provider test, a queued request, and a real delivered SMS are different levels of evidence. A Git push is not a deployment.
- **Author and writer boundaries.** Under the base agreement Codex is the sole product-code author; OpenCode performs read-only testing and independent review and may maintain `AGENTS.md`, `docs/PROJECT_MEMORY.md`, and `docs/PHASE_HANDOFF.md` when the owner permits it. For the owner-authorized P2-03/P2-04 candidate round recorded on 2026-12-21, the owner explicitly permits the lease-holding OpenCode session to author/fix product code, tests, docs, `plan-status.json`, and the generated dashboard for that candidate, while independent reviewers remain read-only and publication proceeds only through the official watcher. For the owner-authorized 2026-12-23 local live deployment, the lease-holding OpenCode session performed the private backup/restore drill, official live cutover, non-destructive verification/benchmark, and docs/memory/handoff updates; `plan-status.json`, the ZN-R1 roadmap, and P2-05 were not changed. For the owner-authorized 2026-12-23 P2-05..P2-10 round, the lease-holding OpenCode session authored/fixed product code, tests, docs, review metadata, `plan-status.json`, and the generated dashboard for the candidate while independent specialist reviewers remained read-only; publication proceeds only through the official watcher. No two writers may edit the same checkout concurrently. Follow the shared lease protocol through `tools/zn_lease.py` (or `tools/zn_lease.sh`): acquire before tracked edits, guard before push, publish only through the official watcher, and release at the end. Never bypass a conflict, expiry, or guard failure.
- **Phase scope.** Work is limited to P0 through P3. Do not start P4 or later without a new explicit owner instruction. Do not start P3 work until the owner explicitly commands it and P2 prerequisites are satisfied. No commercial payments, bulk sending, public deployment, or real customer data processing is authorized by local development work.
- **Public repository safety.** Never read, copy, log, or commit secrets, real tokens, cookies, one-time keys, setup keys, live env files, private archives, real mobile numbers, bank-card numbers, KYC documents, customer data, raw logs, or backups. Use synthetic local fixtures only. Provider tokens are entered only by the owner in the product UI. Run the safety scan before publication. Never add broad scanner exceptions.
- **No fabricated acceptance.** A plan row moves to `accepted` only with its required evidence, real tests on the reviewed revision, and independent review/approval. Use `compliance_note` and `receipt` according to the existing schema; do not invent new statuses or fields. If writing is not authorized, keep the proposed change in the report as "not recorded in the file" until a valid writer applies it.
- **Deferred external gates stay visible.** VPS/staging work, second-device/member evidence, D6 commercial contracts, D7/GF-05, and real provider capability details are tracked in the gaps register. They do not block local Docker development, but they must not be simulated or counted as passed.

## Current snapshot discipline

The 2026-12-23 P2-05..P2-10 round began from published repository base `a4828a9dadcf52723a70e91f5bdb727cef468198` with `main` equal to `origin/main`; the accepted candidate is to be published on top of that base only through the official watcher after frozen-tree gates. P2-05 through P2-10 are accepted in `docs/07-plan/plan-status.json` for the tested local panel path only (navigation/settings, integer-rial inputs, Jalali pickers, generic table/filter/persistence, five server-computed stat cards, details modal/actions, isolated three-column recipient exception); the accepted tree does not claim real owner login/SMS, live mutation, Horizon/`ext-pcntl`, fresh-volume migration, VPS/staging, or PERF-05/capacity evidence. The local live stack on `localhost:8282` remains deployed from `59e1508253ae4c275b0891ce026479c3eac63080` (backup + isolated legacy restore drill PASS, additive migrations applied, existing data/secrets/volumes/Redis original key preserved, health/UI/opcache checks PASS, before/after read-only performance recorded) and was not mutated in this round. That is a snapshot; verify `git status -sb`, `git rev-parse HEAD origin/main`, the lease status, and the ledger at the start of every session. All P3 rows remain pending and P3 requires a new explicit owner command; P4 or later is prohibited without a new explicit owner instruction. The ZN-R1 roadmap and PERF-05 remain unclaimed.

## Verification and publication commands

Use the isolated predeclared checks from the repository root:

```text
python -B .zeenet/local/opencode/check.py backend
python -B .zeenet/local/opencode/check.py browser
python -B .zeenet/local/opencode/check.py contracts
python -B .zeenet/local/opencode/check.py frontend
python -B .zeenet/local/opencode/check.py lint
python -B .zeenet/local/opencode/check.py template
python -B .zeenet/local/opencode/check.py police
python -B .zeenet/local/opencode/check.py diff
python -B tools/zn_ops.py scan --all
python -B tools/zn_ops.py watch --once
python -B tools/zn_ops.py dashboard
```

The check wrapper records run metadata under `.zeenet/local/opencode/runs/`. Do not rerun a gate without a reason, and do not treat an earlier run at another revision as evidence for changed code. Live and test stacks are separate Compose projects: live on `127.0.0.1:8282` and isolated test on `127.0.0.1:18080`; never perform real provider calls or alter owner secrets during automated tests.

## Specialist roles

The owner's workflow defines a commander (the main OpenCode session) plus 14 specialist child roles: `zn-analyst`, `zn-architect`, `zn-backend`, `zn-database`, `zn-devops`, `zn-efficiency`, `zn-frontend`, `zn-frontend-qa`, `zn-governance`, `zn-police`, `zn-product-manager`, `zn-prompt`, `zn-qa`, and `zn-reviewer`. Call them for their assigned verification tasks with narrow scope and record their real session results, limitations, and evidence paths. Static analysis roles do not substitute for executed tests, and the reviewer must not be the author of the change under review. Launch specialist agents **one at a time, serially**: wait for each child session's result before starting the next, and never launch parallel subagents, so the shared usage quota is not exhausted.

## Memory maintenance

Update [project memory](docs/PROJECT_MEMORY.md) and the [phase handoff](docs/PHASE_HANDOFF.md) at safe checkpoints and at real phase boundaries, keeping decisions, verified facts, stale-document contradictions, blockers, and the continuation point accurate. Keep status counts only as dated snapshots linked to the sole ledger. Never put secrets or private data in memory files, reports, or commits.
