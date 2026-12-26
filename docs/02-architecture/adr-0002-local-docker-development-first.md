# ADR-0002: Local-Docker Development First with Deferred Release Gates

**2026-12-26 amendment:** local Docker → local core → shared panel → identity and contacts. [P11](../07-plan/v5-rebuild-plan.md) owns the registry, external environments, team onboarding and device transfer. No scope expansion beyond P3.

| Field | Value |
|---|---|
| ADR ID | `ADR-0002` |
| Status | Owner sequencing decision recorded 2026-12-19; `P0-LDG-01` owner-approved and independently accepted 2026-12-19 (PASS); P1 entered in local Docker scope with all P1 rows pending at entry; subsequent P1 acceptances recorded only with their own ledger receipts; current counts live only in `plan-status.json` |
| Date | 2026-12-19 |
| Amends | [ADR-0001](adr-0001-v5-platform-architecture.md) sequencing and gate timing only; the Laravel/PostgreSQL/Redis/Docker/VPS target remains unchanged |
| Supersedes | None |
| Authority | Explicit owner instruction recorded 2026-12-19; this ADR does not claim any test or gate acceptance |

## Context

ADR-0001 records the target architecture and the original P0/P1 sequencing. Under that sequence, real VPS provisioning, staging deployment, restore/failure tests, and a real two-device handoff were treated as P0 prerequisites before P1. The owner has now changed the development sequence:

1. Project development continues on local Docker until the final stage.
2. VPS provisioning and real deployment testing move to the stage before official release.
3. The second-device test is suspended until the next developer joins.
4. External dependencies must not block local development progress.
5. Roadmap, ADR, acceptance gates, and checklist must reflect this structure.
6. No unperformed test may be reported as accepted.
7. An independent local-development readiness gate must be defined for P0.
8. P1 starts only after owner approval and independent acceptance of that gate.
9. Valid changes are published to `main`.

This is a sequencing decision, not a waiver of architecture, security, privacy, or evidence rules. Real VPS, GitHub, provider, and second-device evidence remains required at the deferred gates and is not replaced by local fixtures.

## Decision

### 1. Local Docker is the primary development environment

- Development, integration, UI, synthetic-data, recovery, and release-pipeline work run on each member's local Docker Desktop/WSL2 environment.
- Local PostgreSQL/Redis data is independent, synthetic-only, and never committed or auto-synced.
- Local evidence may satisfy a row only when the row's required evidence explicitly permits local scope. A local fixture never proves a real VPS, GitHub server-side enforcement, a second device, or a live external provider.

### 2. VPS deployment tests move to pre-official-release

- P0-12 through P0-16, P0-18, P1-14, and the host-dependent parts of P10 are deferred external gates.
- They remain pending with no receipt until a real VPS, registry/CI path where required, and real deployment/restore/failure evidence exist.
- They are **not** blockers for the local development readiness gate or for starting local P1 work after that gate is accepted.
- The dashboard VPS version card remains literal `Unknown` until a real deployment is observed.

### 3. Second-device evidence is suspended

- P0-05 viewer/unauthorized-push evidence, the multi-device parts of P0-06/P0-07, and P0-18 remain pending until the next developer joins with their own account and device.
- No local clone, simulated account, or fixture may be presented as second-member or second-device evidence.

### 4. External dependencies do not block local development

- External provider contracts, live SMS/payment access, GitHub Phase B settings, organization/ruleset changes, and VPS availability do not block local synthetic development.
- Existing gates remain explicit: D6 is still unresolved for commercial work; formal D7 Graphify remains required for formal closure and production (the owner's 2026-12-20 local-comparison amendment later allowed bounded local P1-05..P1-13 implementation/acceptance without granting D7); UI-BASE-01 provenance is accepted and P1 seeding/install rows were subsequently accepted with their own receipts; [ADR-0003](adr-0003-public-repository.md) supersedes the visibility deadline.
- Deferral changes the order of work, not the acceptance criteria of the deferred rows.

### 5. P0 local development readiness gate: `P0-LDG-01`

The gate is defined in [P0 local development readiness gate report](../07-plan/p0-local-development-gate-report.md). Its status is stored in [`plan-status.json`](../07-plan/plan-status.json) under `development_gate`; no parallel status file is created.

Gate criteria:

1. The repository is synchronized with `origin/main`, the worktree is clean, and publication is valid and secret-free.
2. The P0-03 toolchain and P0-04 local Docker test stack are available and healthy.
3. The local immutable-image release pipeline and manifest verification are usable (P0-11 local scope).
4. Local shift lifecycle, stop/end-shift, and unexpected-stop recovery checks pass (P0-06/P0-07 local scope).
5. Local watcher and safety-scanner checks pass (P0-08/P0-09 local scope).
6. Local synthetic PostgreSQL backup/restore, Redis protection/snapshot/restore, restart persistence, controlled release failure, and rollback checks pass (P0-14/P0-16 local scope).
7. The Persian A4 dashboard derives counts and active step from the single `plan-status.json` source and shows the gate and deferred external scope without duplicate status data (P0-10).
8. Deferred external gates are documented, no unperformed test is marked accepted, and owner approval plus independent acceptance review are recorded (owner approval recorded 2026-12-19; independent read-only review PASS recorded 2026-12-19 at revision `eee1def1b369412b40bb2e12db991f4146936220`).

The first seven criteria have local candidate evidence only. The owner explicitly approved `P0-LDG-01` for local development on 2026-12-19, and an independent read-only reviewer returned PASS on 2026-12-19; the gate is `accepted` for local Docker/test scope. Local candidate checks did not change any plan row to `accepted`.

### 6. P1 start rule

P1 work may start only after:

- owner approval of `P0-LDG-01` (recorded 2026-12-19), and
- an independent acceptance PASS verdict recorded in the gate report and `plan-status.json` (recorded 2026-12-19 at revision `eee1def1b369412b40bb2e12db991f4146936220`).

Both conditions were satisfied and P1 entered in local Docker scope on 2026-12-19 with `active_phase = "P1"` and all 14 P1 rows pending without receipts at entry; P1-01 and later P1 rows were accepted only with their own ledger receipts (current counts only in `plan-status.json`). Formal D7/GF-05 remains open (the bounded local-comparison amendment is recorded in G-03), UI-BASE-01 seeding/dependency rows were subsequently accepted with their own receipts, and synthetic data only / no live provider or production access remain in force. P1-14 staging publication remains deferred to pre-official-release.

### 7. Evidence discipline

- No test is accepted because a document exists, because a command was planned, or because a local fixture approximates a real environment.
- Every status change requires the required evidence, a matching revision/hash or transcript, and independent approval.
- Deferred rows remain `pending`; they are not marked `blocked` as a permanent plan status or silently skipped.

## Consequences

- **Positive:** local development can proceed without waiting for VPS, GitHub organization/ruleset changes, second-developer onboarding, or live provider access; the local gate makes the boundary explicit; external evidence remains auditable and deferred rather than fabricated.
- **Costs and risks:** local-only evidence cannot prove production deployment, host recovery, server-side push rejection, or multi-device handoff. Deferred gates must be scheduled before official release. A local gate acceptance must not be reused as acceptance for deferred rows.
- **P1 readiness:** `P0-LDG-01` was accepted 2026-12-19 after owner approval and independent review PASS; P1 entered in local Docker scope with all P1 rows pending and no receipts at entry; P1-01 and later P1 rows were accepted only with their own ledger receipts. This ADR does not waive formal D7 or any P1 gate; the bounded local-comparison amendment is recorded separately in G-03.

## Non-claims

This ADR records a sequencing decision and a gate definition only. The owner approved `P0-LDG-01` for local development on 2026-12-19, and independent review accepted the gate on 2026-12-19; acceptance permits P1 to begin in local Docker scope only. It does not change any plan row to `accepted`, install Laravel/Graphify, seed the UI template, apply GitHub/CI settings, publish an image, deploy to a VPS, test a second device, or contact any external provider. All deferred external gates remain pending.
