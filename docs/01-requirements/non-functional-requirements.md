# Non-Functional Requirements

## Purpose and sources

This document states cross-cutting quality attributes for ZeeNet V5: reliability, performance, scalability, observability, maintainability, deployment, localization, and operational constraints. Capacity design detail is canonical in [capacity and performance](../06-operations/capacity-and-performance.md).

**Primary sources:** `owner-decisions/docs_addendum/Capacity_FA.md`, `rc11-final/01_ZeeNet_Infrastructure_and_VibeCoding_FA.md` (retained engineering/quality principles only; its Django/cPanel runtime is historical).

## Reliability and data integrity

- **PostgreSQL is the authoritative store.** Redis provides cache/rate limiting and Laravel queue/Horizon support for internal jobs, but it is never the only source of accepted work, financial truth, ledger state, or delivery history. Durable outbox/inbox records in PostgreSQL survive Redis or worker failure.
- **No lost accepted work.** Once an API call returns acceptance, the corresponding business effect, durable work record, and outbox entry must already be committed. A failure after acceptance must be recoverable by replay/reconciliation without duplicate financial effect.
- **Idempotency and dedupe.** Sensitive requests and asynchronous events carry stable IDs/idempotency keys. Duplicate submissions, concurrent approvals, repeated webhooks, duplicate/out-of-order delivery reports, and worker restarts must produce at most one valid economic effect. Same idempotency key with different input is rejected.
- **No blind retry.** After an external provider call has started, a timeout or connection loss is an `UNKNOWN` outcome; do not retry until reconciled or proven idempotent by the provider contract. Leases have short validity, renewal, and fencing; lease expiry is not permission to resend.
- **Failure isolation.** Provider failure pauses only the affected route/account capability; inquiry/reporting/settlement for prior sends continues. There is no automatic failover to another provider/account. Emergency stop halts sending, not lawful polling or settlement.
- **Recovery.** Redis failure or restart, worker/process crash, network interruption, provider failure, DB recovery, and instance replacement must be testable with no missing accepted work and no duplicate financial/outbound effect. After DB recovery, stop egress, invalidate old processor generations, reconcile, and quarantine unknown items before resuming.
- **Proposed recovery objectives (not yet approved):** at most 5 minutes of data loss and 2 hours for technical recovery are planning inputs only (P10-07); approved RPO/RTO, backup encryption/key management, and restore evidence are open (G-11, G-13). Backups must be daily/weekly/quarterly/pre-release as planned, stored encrypted off-VPS, and restore-tested. Automatic database rollback is forbidden; restore follows a controlled procedure.
- **Data lifecycle:** financial records are append-only/immutable and kept permanently; corrections are separate compensating entries. Covered non-financial items may be archived after six months only after verified encrypted archive receipt; open dossiers and permanent financial records are never purged. Exact retention remains subject to privacy/legal approval.

## Performance and capacity

- **No fabricated numbers or blanket capacity promises.** All throughput, latency, resource, and cost figures must come from reproducible measurements on identical hardware, dataset, workload, version, and duration.
- **Design-lab target:** `2,000,000` input requests/second is a distributed design-lab target from `Capacity_FA.md`. It is not a VPS capability claim, production SLO, or SMS/HTTP delivery rate. `30,000` recipients in one campaign correspond to one API request plus up to `30,000` potential delivery tasks; SMS sending rate is distinct from HTTP request rate.
- **Bounded resources:** define CPU/RAM/IO/network/disk budgets from real hardware; bound container/worker counts, DB connections, request size, timeouts, connection pools, retries with jitter, batch sizes, and export/report batches. Use cursor pagination, not unbounded offsets/exports.
- **Database discipline:** create PostgreSQL indexes from actual queries, `EXPLAIN`, and query counts; partition only after measured growth; avoid N+1 queries; keep transactions short; never hold a DB lock across network I/O. Sharding is only considered after proven need and must keep an account and its financial records in the same shard with reconciliation before movement.
- **Scalability order:** scale stateless app/worker processes first; then separate data services; add read replicas/partitioning only after observing a real bottleneck. Delayed reports may read replicas only if lag is visible; financial/billing paths use authoritative data.
- **Capacity path and stop conditions:** follow the staged ingress, service, data, queue, and recovery rules in [capacity and performance](../06-operations/capacity-and-performance.md). Stop on first duplicate financial effect, cross-account/tenant leak, lost accepted work, budget overrun, or rejected hard limit; record cause and corrective version before resuming.
- **Measurement metrics:** per relevant phase record CPU-seconds per 1,000 successful operations, peak RSS (MB), I/O bytes per operation, DB growth/transactions, p95/p99 latency, queue lag, RPS, SMS/s, DLR/s, error rates, and cost per period/million successful operations. Compare only on identical hardware/dataset/workload/version/duration.
- **Load-test safety:** test data is synthetic and isolated; no live provider sends or real payments. k6 and metrics run in separate profiles, not as mandatory overhead on small dev/VPS environments. Heavy tests are prohibited on shared hosting; the legacy Passenger/shared-host section of `Capacity_FA.md` survives only for resource math and no-heavy-testing constraints.

## Observability and auditability

- Expose versioned health and readiness endpoints whose status reflects real dependencies (PostgreSQL, Redis, queue/processor, engine connectivity where applicable) with bounded retry and timeouts. Do not report healthy when required dependencies are unavailable.
- Structured logs include correlation/request IDs, actor, action, outcome, and timing where appropriate, with rotation and retention. Logs are PII-free and secret-free; message bodies, OTPs, tokens, KYC data, payment receipts, and credentials must not be logged.
- Metrics cover request latency/error rates, queue lag, oldest job age, worker/processor health, provider connection/credit/auth errors, unknown/quarantined counts, DLR lag, resource usage, and export/backup jobs. Alerts distinguish severity and are tested with simulated faults; alert delivery itself must not leak confidential data.
- Audit trails record sensitive administrative actions: identity review, provider/credential change, tariff/plan/override publication, payment verification, wallet adjustment/refund, campaign approval/rejection/line change, permission change, export/download/restore, settings/announcements, and emergency stop. Each entry includes actor, time, reason, version, target, and safe before/after values (never secrets).
- Internal and external monitoring are independent; an optional external service may be configured by authorized admins. Monitoring integrations must not become a single point of failure for sending, polling, or financial processing.

## Security, privacy, and compliance quality

- Security and access requirements are canonical in [security and access requirements](../01-requirements/security-and-access-requirements.md); architecture controls are in [security and privacy architecture](../02-architecture/security-and-privacy.md).
- Deny-by-default authorization, input validation, output encoding, CSRF for cookie sessions, webhook signature/replay protection, rate limits, PII redaction, dependency/image scanning, and secret rotation are engineering release criteria, not optional hardening.
- Test environments never connect to production or use real data/payment/SMS. Production deployment is separately authorized at P11. Legal/accounting/tax/privacy compliance is not claimed; approval is an open gate (G-10).
- Dependency and supply-chain quality: Composer/npm/container lockfiles are reviewed and tracked; exact versions/digests are pinned; banned versions are excluded; install scripts are reviewed; images are minimal multi-stage builds; CI builds from a fixed commit and scans before deployment.

## Maintainability and engineering quality

- **Stack:** Laravel 13.x on PHP >= 8.3 (stable supported version pinned during P0), PHP-FPM + Nginx first; PostgreSQL; Redis; Docker Compose on a VPS. Octane is considered only after CPU/RAM/latency comparison and worker-state safety. No Python product service; Python is limited to team/analysis tools and non-PHP contract-test fixtures.
- **Modular monolith:** one Laravel codebase with explicit module boundaries (domain/application/infrastructure/presentation or equivalent), interfaces/contracts, architecture tests forbidding direct cross-module table reads/writes, and a small shared kernel. Ownership of identity, contacts, providers/lines, tariffs, wallet/ledger, campaigns, engine protocol, DLR/inbox, API/patterns, reporting/operations is explicit and versioned.
- **SMS engine replaceability:** shared language-neutral durable protocol (JSON schema/transport) with contract tests and a non-PHP fixture consumer; PHP serialization or Laravel Queue internals are not the integration contract. Rust migration is a future option, not part of the current delivery.
- **Quality gates:** targeted tests per phase (unit, integration, contract, architecture, feature/UI, security-negative, backup/restore, capacity); Laravel PHPUnit/Pest; PHP/TypeScript lint and build; API schema validation; browser tests; independent QA/police reviews where required. Test evidence is tied to a fixed revision and matched logs/hashes; no self-approval.
- **Migrations and releases:** expand/contract migrations compatible with the prior app version; no automatic DB downgrade. Immutable images/digests; release lock; versioned health; rollback to a previously healthy image; build/deploy timestamps. The target of at most 3 minutes for deploying a pre-built change is an aim, not a guarantee.
- **Documentation and traceability:** public docs use refined public-safe content with archive-relative source citations. Requirements/status derive from a single plan source and state directory; do not duplicate raw private documents or stale status snapshots.

## Localization, accessibility, and UI quality

- Persian RTL is the primary interface language. All dates/times display in Jalali/Tehran time (24-hour), while storage is UTC; all operational amounts display in integer rial and API transport uses exact decimal integer strings, never float/JavaScript `Number`.
- Normal SMS scheduling uses the Asia/Tehran 08:00-22:00 window, with the owner-defined before/after shifts and explicit warning; patterns may send 24 hours. Exact boundary semantics and warning text remain open (C-10).
- UI must preserve the pinned upstream template shell and accessibility: keyboard operation, focus return/escape for modals, touch targets (44px for independent controls), readable zoom/large text, screen-reader labels, and no whole-page horizontal overflow at 320-400 CSS px. Tables keep single-line rows with independent horizontal scroll.
- PRD/UI-F01..F08 rules are canonical in [UI and UX standards](../05-ui/ui-and-ux-standards.md). No dark-mode acceptance is claimed without an owner ruling (C-16).

## Operational and documentation constraints

- **P0 scope:** P0-01/P0-02 documentation does not install Laravel, create Docker services, build agents, seed the UI template, write product code, call providers, or process payments. `P0-LDG-01` was accepted 2026-12-19 after owner approval and independent read-only review PASS; P1 entered in local Docker scope with all 14 P1 rows pending and no receipts at entry; P1-01 was accepted 2026-12-20 for bounded local capacity measurement only after independent review, leaving 13 P1 rows pending.
- **Host-dependent work (deferred):** VPS provisioning, real deployment, restore/rollback, and staging proof move to the pre-official-release stage; second-device handoff is suspended until the next developer joins (P0-12..P0-16, P0-18; G-04). Rows remain pending, are not skipped or simulated, and do not block local development or `P0-LDG-01`.
- **D6/D7/UI-BASE-01 gates:** D6 remains `release-ready=false`; D7 Graphify must be installed/run with real GF-01..GF-05 evidence before product code; UI-BASE-01 template provenance must be verified before seeding. D6/D7/external provider access do not block local P0 development or `P0-LDG-01`, but remain required for their deferred gates; P1 entered local Docker scope on 2026-12-19 with all P1 rows pending at entry; P1-01 was accepted 2026-12-20 for bounded local capacity measurement only after independent review, leaving 13 P1 rows pending. See [delivery gates and evidence](../06-operations/delivery-gates-and-evidence.md).
- **Public repository:** apply the [publication checklist](../00-governance/repository-visibility.md#publication-checklist) throughout development.
- **Evidence discipline:** a requirement is not accepted because a document exists. Acceptance requires the plan row's required evidence, matched revision/hash/log, independent review, and supervisor/governance approval recorded through the V5 machine gate.
