# V5 Architecture

## Status and authority

This is the target architecture for ZeeNet V5. It is a design baseline, **not an implementation or deployment claim**. Local Laravel/PostgreSQL/Redis/React services, the P2-03 panel auth path, and the P2-04 native outbox transport now exist under local-only evidence; VPS/production deployment and P3+ business modules remain absent; current row status lives only in `plan-status.json`. The architecture decision is recorded and accepted in [ADR-0001](adr-0001-v5-platform-architecture.md) (P0-02, 2026-12-18). Sequencing is amended by [ADR-0002](adr-0002-local-docker-development-first.md): local Docker is the development environment through the final stage; VPS/staging and second-device evidence are deferred, and P1 entered in local Docker scope on 2026-12-19 after owner approval and independent acceptance of `P0-LDG-01` (at entry all P1 rows pending, no receipts; P1-01 and later P1 rows were accepted only with their own ledger receipts, current counts only in `plan-status.json`).

Architecture authority order: current owner decisions, then `v5-kit/REBUILD_FA.md` and `v5-kit/PLAN.json`, then retained RC11 requirements where not superseded. The old Django/DRF/cPanel/Passenger runtime is superseded (C-01) and retained only as historical/provenance material. Repository visibility is currently **public for refined public-safe material only** under ADR-0003 (C-02; see [repository visibility](../00-governance/repository-visibility.md)).

**Primary sources:** `owner-decisions/DECISIONS.md`, `owner-decisions/docs_addendum/09_Template_First_FA.md`, `v5-kit/REBUILD_FA.md`.

## Target architecture at a glance

| Concern | V5 target |
|---|---|
| Backend | Laravel 13.x, PHP >= 8.3 (stable supported patch pinned with evidence), modular monolith |
| Web serving | PHP-FPM + Nginx first; Octane only after measured comparison and worker-state safety |
| Web UI | Real `satnaing/shadcn-admin` v2.2.1 source at commit `0217f8cb73af66f3cbf4141d5e0d00e1c5c30434`, React/TypeScript/Vite/TanStack and its existing components; Persian RTL localization on top of the genuine app |
| Primary database | PostgreSQL: authoritative store, schema/migrations, ledger, outbox/inbox, recipient snapshots, events |
| Cache/queues | Redis: cache/rate limiter and Laravel queue/Horizon support; never the sole source of truth or financial correctness |
| SMS engine | Separate container/processor with a versioned, language-neutral durable contract; replaceable later by Rust without changing API/ledger/UI |
| Runtime packaging | Docker Compose on local Docker during development; VPS at the deferred pre-official-release stage |
| Environments | Per-member independent local Docker dev/test; shared staging on VPS deferred to pre-official-release; production separately authorized at P11 |
| Product roles | Customer and admin only; independent admin permissions; no collaborator/branch/Act-As layer |

## Compose service topology

The target Compose stack is composed of these logical services. P0-04 provides only the minimal infrastructure baseline for `nginx`, `app` (PHP-FPM runtime), `postgres`, and `redis`; worker/engine services and the Laravel product stack remain later work:

| Service | Role | Key constraints |
|---|---|---|
| `nginx` | TLS/serving ingress and built frontend assets | Only public ingress; valid TLS; forwards to PHP-FPM; no database/Redis exposure |
| `app` | Laravel PHP-FPM application | Runtime image only; resource limits; health/readiness reflects PostgreSQL/Redis and required dependencies |
| `sms-worker` | SMS engine processor/adapters | Separate container/process from Laravel business workers; owns provider adapters, rate limits, lease/attempt, send, DLR polling/receive, retry/reconcile, health |
| `horizon` / Laravel worker | Internal Laravel/Horizon jobs | Separate process/container; jobs/relay only, not the cross-language engine contract |
| `scheduler` | Single scheduler instance | Scheduled/relay work; prevents duplicate scheduling; exact singleton/lease policy must be tested |
| `postgres` | Authoritative database | Private network only; persistent volume; backup/restore procedure; no public port |
| `redis` | Cache and queue support | Private network only; cache and queue profiles/instances separated or isolated to avoid eviction deleting jobs; not authoritative |
| migration job | One-shot schema/migration task | Release-controlled, expand/contract compatible; failure stops release |
| optional test profile | k6/metrics or load tools | Separate profile; not mandatory overhead on small dev/VPS environments |
| optional monitoring | Prometheus/Grafana or equivalent | Added only when needed or on a separate environment; not a default burden on small dev/VPS |

`app` and worker services may share a built image where practical, but must run as separate processes/containers with independent resource limits. PostgreSQL and Redis must never be published publicly. P0-04 now provides the minimal four-service Compose baseline under `infra/`; the full Laravel application stack, separate worker services, and deployment remain later rows and gates.

## Modular monolith boundaries

A single Laravel codebase is divided into explicit modules with domain/application/infrastructure/presentation boundaries (or a simpler equivalent approved by the architect). Boundaries are enforced by interfaces/contracts and architecture tests, not just folder layout. Circular dependencies and direct reads/writes of another module's tables are forbidden. A small shared kernel is allowed.

Domain ownership inputs (final names/schemas remain for P2 design; proposed table/endpoint names in historical artifacts are not final):

- Identity, sessions, OTP/MFA, KYC state and documents
- Account/scope and admin permissions (`tenant_id` meaning to be finalized, G-08)
- Contacts, notebooks, shared profiles, import and recipient snapshots
- Providers, accounts, credentials, capabilities, sender lines, assignments/ACL
- Tariffs, plans, overrides, effective versions, pricing/policy snapshots
- Wallet, ledger, payments/receipts, reservations, settlement, refunds
- Campaigns, revisions, approvals, scheduling/outbox
- SMS engine protocol, attempts, provider outcomes, DLR/reconciliation
- Inbox, patterns, customer API keys
- Reporting/exports, settings, notifications, monitoring/audit

Financial operations have one ledger owner. The API/UI never writes financial state directly; only the owning module commits ledger transactions.

## SMS engine boundary

The SMS engine is a **replaceable, language-neutral contract**, not merely a Laravel job class. Its full contract is in [SMS engine contract](../04-sms-engine/sms-engine-contract.md). Architectural essentials:

- Laravel business owns users, permissions, tariffs, reserve/debit/refund decisions, campaigns, recipient snapshots, commercial state, and commits acceptance before returning success.
- The engine owns provider adapters, rate limits, leases, attempt execution, send calls, DLR/inbound polling or callback handling, retry/reconciliation, and health.
- PostgreSQL holds durable outbox/inbox/state/events shared through a versioned JSON protocol with fields such as `id`, `schema_version`, `type`, `tenant_id`, `correlation_id`, `created_at`, plus allowlisted minimal payload (no secrets or extra data).
- Claim uses lease + fencing token; an attempt ID is persisted before any provider call; timeout after call start is `UNKNOWN`; no DB lock is held across network I/O; no blind retry; no automatic provider failover.
- PHP/Laravel serialization or queue internals are not the cross-language contract. A non-PHP fixture consumer (for example a test-only Python tool) and contract tests belong to P2.
- Rust is not required now. Future migration requires one active engine per shard, fencing of prior generations, drain/quarantine of `UNKNOWN`, shadow mode without real sends, canary only with authorization, compatible rollback, and never simultaneous PHP+Rust sending for the same message.

## Frontend architecture and template-first rule

- The active UI is the **real upstream shadcn-admin application** pinned at `v2.2.1`, commit `0217f8cb73af66f3cbf4141d5e0d00e1c5c30434`, not a rebuilt lookalike. The shell, navigation, header, routes, forms, and components come from that source. Removing ZeeNet-specific content must reveal the recognizable upstream application.
- Preserve upstream license/attribution files and tokens. Do not create a parallel sidebar/header/theme/design system/iframe shell, and do not replace the app with screenshots, CSS overlays, or display-only unused components.
- P0-17 only verifies the upstream source provenance/commit/license using a local Git clone/approved mirror and the template inspection tool; seeding `web/` is a P1 action after P0/P1 preconditions. See [UI and UX standards](../05-ui/ui-and-ux-standards.md) and [delivery gates and evidence](../06-operations/delivery-gates-and-evidence.md).
- The UI consumes Laravel APIs; no browser code accesses PostgreSQL, Redis, provider credentials, or internal engine state directly. All privacy projection, pricing, authorization, and financial rules are enforced server-side.

## Data and integration architecture

The canonical detail is in [data and integration](data-and-integration.md). At the architecture level:

- PostgreSQL is the only authoritative store for money, accepted work, recipient snapshots, provider outcomes, and audit-critical state. Redis and in-memory caches can be discarded without losing accepted work or creating duplicate effects.
- Every sensitive write uses idempotency and transactional consistency: business rule + ledger/reservation + outbox written in one short PostgreSQL transaction; acceptance returned only after commit; external I/O occurs outside that transaction.
- Recipient snapshots freeze campaign recipient data, final message variables, pricing/policy versions, and cost at the appropriate registration/approval boundary so later edits do not mutate an accepted campaign.
- Events are versioned, minimal-payload, UTC timestamps, integer/decimal-string rials, and authenticated between processes. Consumer inboxes dedupe repeated/out-of-order events. No private data crosses into public logs or external AI tools.
- Expand/contract migrations keep the prior version operational during rollout. Automatic database rollback is forbidden; backups are off-VPS, encrypted, and restore-tested.

## Network, security, and trust boundaries

- Public ingress terminates TLS and exposes only required HTTP(S) routes. Nginx serves built static assets and forwards application requests to PHP-FPM.
- PostgreSQL, Redis, workers, scheduler, and SMS worker/processors reside on private Docker networks with no public ports. Outbound provider calls use approved HTTPS destinations with allowlists/SSRF protection.
- Secrets and credentials are injected at runtime from outside Git; images contain no secrets or dev dependencies. Code runs as non-root where practical; resource limits and health/readiness checks are defined per service.
- Trust boundaries and privacy controls are detailed in [security and privacy architecture](data-and-integration.md#consolidated-security-and-privacy) and [security and access requirements](../01-requirements/business-requirements.md#consolidated-security-and-access-requirements).

## Environments and deployment flow

| Environment | Location/data | Rules |
|---|---|---|
| Local dev/test | Each member's Docker Desktop/WSL2 with independent PostgreSQL/Redis volumes | Synthetic fixtures only; volumes never auto-synced or committed; no real data/secrets |
| Shared test/staging | VPS (deferred) | Only at the pre-official-release stage after host provisioning and test receipt; synthetic data only; stable environment after first machine shutdown; never local developer volumes on server. Not a local P1 prerequisite. |
| Production | Separate VPS/environment, P11 only | Separate written owner authorization; tests never connect to it; manual deploy; no automatic zn deploy path |

Deployment rules:

0. Local Docker development and the `P0-LDG-01` gate do not depend on VPS, registry, CI, or second-device availability. VPS deployment and second-device handoff are deferred to pre-official-release and the next developer respectively.
1. CI builds/tests/scans from a fixed commit with locked dependencies; artifact/image is immutable with digest/SHA.
2. Staging deployment occurs only after test receipt and release authorization for that exact artifact. Pushing files is not deployment. Deploy permission is separate from author permission; runner access is minimal.
3. VPS receives only runtime image, required runtime files, and volumes, never dev dependencies, source secrets, or agent tools.
4. Versioned health endpoint reports the exact SHA/artifact and dependency state. Release lock prevents concurrent deploys. Image rollback to the prior healthy version is supported; automatic DB rollback is not.
5. Record build/deploy timestamps. The 3-minute target applies only to a pre-built change and is not a guarantee.

## Constraints and non-goals for the current phase

- **P0 scope:** P0 does not authorize Laravel installation, product code, agent builds, template seeding, or provider calls. `P0-LDG-01` was accepted 2026-12-19 and P1 entered in local Docker scope with all 14 P1 rows pending and no receipts at entry; P1-01 and later P1 rows were accepted only with their own ledger receipts. Formal D7/GF-05 remains open (bounded local-comparison amendment in G-03), and UI-BASE-01 provenance was verified with P1-06/P1-07 receipts in the ledger. P0-04 contributes only the minimal Docker Compose infrastructure baseline under `infra/`.
- **Gates:** D6 commercial contracts remain `release-ready=false`; formal D7 Graphify/GF-05 remains required for formal closure/production (the 2026-12-20 local-comparison amendment allowed bounded local implementation without granting D7); UI-BASE-01 template provenance is verified read-only (P0-17) and P1 seeding/install rows were later accepted with their own receipts; host/VPS and second-device evidence are deferred (G-02, G-03, G-04, G-05).
- **Historical stack:** Django/DRF, cPanel, Passenger, FTPS, old cron runner, old hosting profiles, and historical runtime documentation are not part of the active architecture. No connections to the old host are authorized.
- **Public repository:** enforce public-safety checks across phases (ADR-0003).
