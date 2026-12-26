# ADR-0001: V5 Platform Architecture — Laravel, PostgreSQL, Redis, Docker Compose on VPS

| Field | Value |
|---|---|
| ADR ID | `ADR-0001` |
| Status | Accepted — P0-02 independent review PASS 2026-12-18; implementation not started |
| Date | 2026-12-18 |
| Plan row | `P0-02` (`zn-conductor`) — finalize architecture ADR; define the new plan generation and zero progress baseline |
| Decision owner | ZeeNet owner; plan generation `laravel-docker-vps-01` |
| Supersedes | Django/DRF, cPanel, Passenger, FTPS, and old hosting assumptions for active V5 work (C-01) |
| Amended by | [ADR-0002](adr-0002-local-docker-development-first.md) — local-Docker-first sequencing (2026-12-19); target architecture unchanged |
| Related | [V5 architecture](v5-architecture.md), [data and integration](data-and-integration.md), [security and privacy](data-and-integration.md#consolidated-security-and-privacy), [SMS engine contract](../04-sms-engine/sms-engine-contract.md), [delivery gates and evidence](../06-operations/delivery-gates-and-evidence.md), [plan status](../07-plan/plan-status.json) |

**Primary sources:** `owner-decisions/DECISIONS.md`, `owner-decisions/DECISIONS_FA_0.1.6.2.md`, `owner-decisions/EXEC-02.md`, `owner-decisions/docs_addendum/09_Template_First_FA.md`, `owner-decisions/docs_addendum/Capacity_FA.md`, `owner-decisions/docs_addendum/Graphify_FA.md`, `v5-kit/OpenCode_Rebuild_FA.txt`, `v5-kit/PLAN.json`, `v5-kit/REBUILD_FA.md`.

## Context

ZeeNet V5 replaces the historical Django/DRF/cPanel/Passenger architecture with a public-safe, reproducible target suitable for a VPS and a staged rebuild. The repository is public by owner decision now for refined public-safe material only under ADR-0003. Product code, Laravel, Docker services, agents, template seeding, and live provider/payment operations are not authorized in P0-01 or P0-02.

The architecture must keep financial correctness in PostgreSQL, keep Redis non-authoritative, use the genuine upstream `satnaing/shadcn-admin` source in full, and define an SMS-engine boundary that can later be replaced by a Rust engine without changing API, ledger, or UI behavior. The P0/P1 boundary, open gates, and evidence separation must be explicit so documentation is never mistaken for implementation or legacy acceptance evidence.

### Sequencing amendment (2026-12-19)

[ADR-0002](adr-0002-local-docker-development-first.md) amends sequencing only. Development runs on local Docker through the final stage; real VPS provisioning/deployment, restore/failure testing, and staging publication move to the pre-official-release stage; second-device testing is suspended until the next developer joins; external dependencies do not block local development. The P0 local-development readiness gate `P0-LDG-01` must be approved by the owner and independently accepted before P1 starts; both were recorded 2026-12-19 and P1 entered in local Docker scope; at entry all P1 rows were pending, and later P1 acceptances are recorded only in `plan-status.json` with their own receipts. Architecture, security, privacy, and evidence rules in this ADR remain in force.

## Decision

### 1. Application runtime and modular monolith

- Build the product as a **Laravel 13.x / PHP >= 8.3 modular monolith** with **PHP-FPM + Nginx first**. Pin a stable supported patch with evidence. Octane is considered only after measured comparison and worker-state safety evidence.
- Organize the codebase into explicit domain/application/infrastructure/presentation modules with enforced interfaces and dependency rules. No circular dependencies or direct table writes across module boundaries.
- One ledger owner commits financial transactions. API/UI code never writes financial state directly and never bypasses module contracts.
- Module boundaries cover identity/KYC, account/admin permissions, contacts/recipient snapshots, providers/lines, tariffs/pricing, wallet/ledger, campaigns/approvals, SMS-engine protocol, inbox/patterns/API keys, reporting/settings/notifications, and audit.
- Django/DRF product services, Python product services, cPanel, Passenger, and old cron/FTPS deployment paths are not part of the active architecture.

### 2. Authoritative data and Redis

- **PostgreSQL** is the single authoritative store for accounts, identity/KYC state, contacts/notebooks, recipient snapshots, campaigns, approvals, wallets, ledger, reservations, refunds, outbox/inbox, provider outcomes, and audit-critical state.
- **Redis** provides cache, rate limiting, and Laravel queue/Horizon support only. Redis is never the sole source of truth; losing or evicting Redis state must not lose accepted work, create duplicate financial effects, or change authoritative status.
- Separate Redis profiles/instances where needed so cache eviction does not delete queue jobs or accepted work. Durable work is committed to PostgreSQL before success is returned.
- Financial and state-changing writes use idempotency, transactional consistency, and durable outbox records; external network I/O is never performed while a database transaction or lock is held.

### 3. Docker Compose on a VPS

Package the target stack with Docker Compose services:

- `nginx`: TLS/serving ingress and built frontend assets; only public ingress, valid TLS, no database or Redis exposure.
- `app`: Laravel PHP-FPM application under resource limits.
- `horizon` / Laravel worker: internal Laravel/Horizon jobs and relay only, not the cross-language engine contract.
- `sms-worker`: separate SMS-engine processor/adapters with provider adapters, rate limits, leases/attempts, DLR/inbound handling, retry/reconciliation, and engine health.
- `scheduler`: a single scheduler instance with tested singleton/lease policy.
- `postgres`: authoritative database on a private network with persistent volumes, off-VPS encrypted backups, no public port.
- `redis`: cache and queue support on a private network with persistent/isolated profiles as required, no public port.
- migration job: one-shot, release-controlled, expand/contract-compatible fail-closed migration task.
- Optional test/monitoring profiles: enabled only when needed; not mandatory overhead on small development or VPS environments.

Starting, smoke-testing, or deploying this stack is P0-04/later work, not part of this documentation-only ADR.

### 4. SMS engine boundary and future Rust replaceability

- Run the SMS engine as a separate container/processor with a versioned, language-neutral durable contract.
- Laravel owns users, permissions, tariffs, reserve/debit/refund decisions, campaigns, recipient snapshots, commercial state, and commits acceptance before returning success.
- The engine owns provider adapters, capability discovery, rate limits, leases, attempt execution, provider calls, DLR/inbound polling or callback handling, retry/reconciliation, and engine health. It never owns ledger, balance, pricing, or final financial settlement.
- Use durable PostgreSQL outbox/inbox/events with minimal allowlisted payloads: `id`, `schema_version`, `type`, `tenant_id` (semantics pending G-08), `correlation_id`, `created_at`, and required recipient/attempt/idempotency/fencing fields. No secrets, credentials, raw KYC data, or excess customer data cross the boundary.
- Claim/renew/complete uses a time-bounded lease with a monotonic fencing token. Persist a unique attempt ID before any provider call. Timeout or connection loss after call start is `UNKNOWN`; no blind retry, no automatic provider failover, and no database lock across network I/O. Repeated, duplicate, late, or out-of-order DLR/events are deduped without duplicate financial effects.
- PHP/Laravel serialization and queue internals are not the cross-language contract. A non-PHP fixture consumer and contract tests belong to P2.
- Rust is not required now and is not part of this phase. Future migration requires one active engine per shard/partition, fencing of prior generations, drain/quarantine of `UNKNOWN` and in-flight attempts, shadow mode without real sends, canary only with explicit authorization, compatible rollback, and never simultaneous PHP and Rust sending for the same message.

### 5. Frontend source requirement

- Use the **complete real upstream `satnaing/shadcn-admin` v2.2.1 source** pinned at commit `0217f8cb73af66f3cbf4141d5e0d00e1c5c30434` as the React/TypeScript/Vite/TanStack base.
- Do not rebuild a lookalike, parallel shell, screenshot shell, iframe wrapper, or partial component copy. Preserve upstream license/attribution files and tokens and localize to Persian RTL on top of the real source.
- Banned direct/transitive versions: `vite 7.1.11`, `vite 7.3.7`, `axios 1.12.2`.
- P0-17 verifies upstream provenance, license, commit/tree, and source-base integrity before UI work; seeding `web/` is a P1 action with its own receipt, dependency review, and independent approval. No seeding or UI work is part of P0-02.
- The UI consumes Laravel APIs only; browser code never accesses PostgreSQL, Redis, provider credentials, or internal engine state directly. Pricing, authorization, privacy projection, and financial rules are server-side.

### 6. Environments, release, and recovery

- **Local dev/test:** each member's Docker Desktop/WSL2 environment uses independent PostgreSQL/Redis volumes and synthetic data only; local volumes are never committed or auto-synced.
- **Shared staging (deferred):** runs on a provisioned VPS only at the pre-official-release stage, after host evidence and test receipt; staging uses synthetic data only and is stable across member machine shutdowns. It is not a P0 or local-P1 prerequisite.
- **Production:** separate environment requiring explicit written owner authorization at P11; tests and CI never connect to production. No real sends, payments, or customer data without specific authorization.
- CI builds immutable artifacts from a fixed commit with locked dependencies. Pushing code is not deployment. Local Docker development does not wait for CI, registry, or VPS availability. Staging deploy uses a release authorization and release lock at the deferred pre-official-release stage; VPS receives only the runtime image, required runtime files, and volumes, never source secrets, development dependencies, or agent tools.
- The versioned health endpoint reports the exact artifact/commit and dependency state. Image rollback to the prior healthy version is supported; automatic database rollback is forbidden. Migrations use expand/contract compatibility and are tested before release.
- Backups are off-VPS, encrypted, and restore-tested. Do not claim an RPO/RTO, retention period, or encryption design as approved until owner/security evidence exists.

### 7. Security, privacy, and trust boundaries

- TLS terminates at public ingress only; PostgreSQL, Redis, workers, scheduler, and SMS engine remain on private networks with no public ports.
- Secrets are injected at runtime from outside Git; images contain no secrets. Code runs as non-root where practical with resource limits and health/readiness checks.
- Authorization is deny-by-default with explicit permissions/scopes and audit. Sensitive records and KYC documents are private to the owning customer and authorized admins only.
- Repository commits exclude raw private sources, exact commercial values, gift values, provider cost/margin data, credentials, real customer/KYC/payment data, backups, raw screenshots, and local volumes. Public visibility is limited to refined public-safe material across phases.
- Provider numeric delivery mapping, tax/accounting details, tenant/account scope, and other open gates remain unresolved; fail closed or quarantine to manual review rather than inventing defaults.

### 8. Plan generation and evidence separation

- The V5 generation is `laravel-docker-vps-01` (`zeenet-plan-v5`) against the archive-only `v5-kit/PLAN.json` (SHA-256 `658bef83843654ef2a9e6d3c32eca537ff51cf03c1a25ec398490014bc80fefe`).
- The generation begins at **118 pending rows / 0 accepted** with a zero legacy-progress baseline. Receipt-backed acceptance is recorded only in the refined [`plan-status.json`](../07-plan/plan-status.json); the raw archive plan is not mutated.
- All RC11 receipts, checkmarks, scores, operation approvals, verification JSON, and probes are historical only and never count toward V5 acceptance. At P0-02 acceptance time, only `P0-01` and `P0-02` had accepted receipts; later rows, including `P0-03`, may be accepted only after their required evidence and independent review are recorded, with current receipts and counts in [`plan-status.json`](../07-plan/plan-status.json).
- The ten amended plan rows are reconciled only in the refined snapshot (`amendment_status: applied-in-refined-snapshot`); archived `v5-kit/PLAN.json` remains unchanged. Dependency rows are reviewed separately without adding amendment rows.

## P0-02 required-evidence record

| Required evidence element | Recorded artifact | Status |
|---|---|---|
| Plan version and zero baseline | `generation: laravel-docker-vps-01`, source plan `v5-kit/PLAN.json` with SHA-256 `658bef83843654ef2a9e6d3c32eca537ff51cf03c1a25ec398490014bc80fefe`, initial baseline 118 pending / 0 accepted; current counts only in [`plan-status.json`](../07-plan/plan-status.json) | Accepted evidence — independently verified |
| Owner decision and conflict reconciliation | Authority order and ten reconciled amendment rows in [conflicts register](../00-governance/conflicts-register.md) and refined snapshot; dependency review recorded; archive untouched | Accepted evidence — independently verified |
| P0/P1 scope | P0 only through this ADR and P0 evidence; P1 starts only after the complete P0 gate is accepted; no product code, Laravel install, Compose services, agents, template seeding, or live calls in P0-02 | Accepted evidence — independently verified |
| D6, D7, and UI-BASE-01 gates | D6 unresolved (`release-ready=false`, reconstructed 159-operation OpenAPI is not approved); Formal D7 Graphify remains incomplete for formal closure/production: owner-approved `graphifyy 0.9.118` installed offline with real GF-01..GF-04 local evidence PASS, GF-05 blocked on a second member, no `.zeenet/reports/Graphify.json`; the bounded local-comparison amendment allowed local P1-05..P1-13 implementation and acceptance without granting D7; UI-BASE-01 pinned source provenance verified read-only and accepted (P0-17), with P1 seeding/dependency rows later accepted | Accepted evidence — independently verified |
| Legacy-receipt separation | Historical RC11 evidence, checkmarks, receipts, scores, operation approvals, verification files, and old architecture are archive-only or historical; none is used as V5 acceptance evidence; `.gitignore` and public-safety rules protect the public baseline | Accepted evidence — independently verified |

The P0/P1 scope row above records the P0-02 acceptance position. ADR-0002 later amended timing only: local Docker is the development environment, P1 starts after `P0-LDG-01` (accepted 2026-12-19; P1 entered in local scope with all P1 rows pending at entry; P1-01 and later P1 rows were accepted only with their own ledger receipts, current counts only in `plan-status.json`), and VPS/second-device evidence is deferred.

## P0/P1 scope and open gates

| Gate/scope | Recorded position |
|---|---|
| P0 scope | Documentation, architecture ADR, reproducible local Docker environment, local readiness gate `P0-LDG-01`, access/evidence rules, and deferred host/staging prerequisites; no product code. |
| P1 scope | Entered in local Docker scope after owner approval and independent acceptance of `P0-LDG-01` (2026-12-19): local Laravel/PostgreSQL/Redis foundation, D7 Graphify evidence before product code, and pinned `shadcn-admin` seeding/provenance. `P1-01` is accepted 2026-12-20 for the bounded local Docker test-profile capacity measurement only after independent review PASS; real local GF-01..GF-04 evidence was included in that review PASS, GF-05 remains blocked, no `.zeenet/reports/Graphify.json` exists, and later P1 rows were accepted only with their own ledger receipts; staging deployment is deferred to pre-official-release. |
| D6 commercial/API contract | Unresolved; reconstructed 159-operation catalog/OpenAPI remains `release-ready=false`, not approved. Required before commercial implementation from P3 onward and before live provider use. |
| D7 Graphify | Formal D7 is mandatory for formal closure and production scope; `graphifyy 0.9.118` was owner-approved and installed offline in an isolated Git-ignored environment; GF-01..GF-04 real local evidence PASS, GF-05/`H01`-`H06` benchmark is blocked on an independent second member, and `.zeenet/reports/Graphify.json` is absent. The owner's 2026-12-20 local-comparison amendment allowed bounded local implementation and acceptance of P1-05..P1-13 without granting D7. D7 is not complete. |
| UI-BASE-01 | Exact upstream source/commit/license was verified read-only at P0-17 before UI work; the pinned source must be used in full, and seeding/dependency review was P1 work subsequently completed and accepted under P1-06/P1-07 with their own ledger receipts. The pre-install read-only review identified compatible `vite 7.3.8`/`axios 1.22.0` candidates with no install or lock edit; see the [P1 dependency review](../07-plan/p1-graphify-evaluation-report.md#consolidated-p1-dependency-review). |
| Host/VPS and second device | Deferred external gates: P0-12..P0-16 and host-dependent P10/P11 work move to pre-official-release; P0-18 and second-device/member evidence are suspended until the next developer joins. They do not block local development or `P0-LDG-01`; rows remain pending with no receipt. |
| Public repository | [ADR-0003](adr-0003-public-repository.md) supersedes the visibility deadline. Public-safety checks remain mandatory. |
| Other open inputs | Tenant/account scope (G-08), shared contact-profile semantics (G-09), legal/accounting/tax (G-10), operational parameters (G-11), provider contract/numeric mapping (G-06), and legacy skill/role replacement (G-14). |

## Consequences and risks

- **Positive:** one authoritative transactional store and explicit module boundaries protect money and audit state; Redis can be discarded or replaced without losing accepted work; the SMS engine can later move to Rust without changing API, ledger, or UI; the real upstream UI source avoids lookalike reimplementation; Docker Compose on a VPS makes local and staging behavior reproducible.
- **Costs and constraints:** explicit contracts, migrations, outbox/inbox, idempotency, and tests are required; PHP-FPM is the first serving target; automatic database rollback is forbidden; real VPS and second-device evidence is deferred to pre-official-release/next developer and does not block local `P0-LDG-01`; Graphify and UI provenance gates delay product code until satisfied.
- **Risks:** provider numeric mapping, tenant scope, and tax/accounting rules remain open and can block dependent work; a public repository requires continuous public-safety scanning under ADR-0003; SMS-engine replaceability must be proven with non-PHP contract fixtures and fencing tests before any Rust migration.

## Review and acceptance evidence

- **Current status:** **Accepted** on 2026-12-18 after independent review PASS with no defects. The acceptance receipt is recorded in [`plan-status.json`](../07-plan/plan-status.json). Acceptance covers the P0-02 ADR/documentation evidence only and authorizes no P1 work or product code.
- **Independent review:** a separate read-only reviewer inspected ADR-0001 against every required architecture and P0-02 evidence element and checked consistency with the accepted P0-01 state. Verdict: **PASS**, defects: none. The reviewer reran the validator (`ok: true`; at review 29 repository files, 67 archive/source entries, 118 plan rows with 1 accepted / 117 pending, 342 links, 92 ignore / 32 keep cases, 0 errors or warnings), verified source-register/matrix citations for SRC-001..SRC-009, checked public-safety scans and `git diff --check`, and confirmed no out-of-scope product or P0-03 work.
- **P0-02 close-out snapshot:** the P0-02 acceptance receipt and then-current counts (`2` accepted / `116` pending) were recorded after the review PASS; final validation reruns covered the post-review receipt/documentation updates. Later acceptances and current counts live in [`plan-status.json`](../07-plan/plan-status.json). Residual external gates remain open as listed above and are not cleared by this acceptance.

## Non-claims

This ADR is an architecture decision record, not an implementation or deployment. It does not claim Laravel, PostgreSQL, Redis, Docker services, migrations, queues, UI source, Graphify, provider integrations, live SMS, payments, or production readiness exist. It does not itself accept P0-03 or later rows (separate acceptance is recorded in [`plan-status.json`](../07-plan/plan-status.json)), authorize P1 product code, or relax D6, D7, UI-BASE-01, publication safeguards, or production gates. [ADR-0002](adr-0002-local-docker-development-first.md) amends sequencing only; `P0-LDG-01` was accepted 2026-12-19 and P1 entered in local Docker scope (at entry all P1 rows pending; subsequent P1 acceptances are recorded only in `plan-status.json`, each with its own ledger receipt), while deferred VPS/second-device evidence remains required at its gates.
