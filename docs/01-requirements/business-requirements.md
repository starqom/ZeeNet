# Business Requirements

## Purpose and precedence

This document states the current product obligations for ZeeNet V5. It is a refined, public-safe extraction of the owner decisions, retained RC11 requirements, and V5 plan. Where sources disagree, the latest explicit owner decision wins; the resolution is recorded in the [conflicts register](../00-governance/conflicts-register.md). Exact plan prices, gift values, provider rates, and other commercial values are intentionally excluded and remain archive-only.

**Primary sources:** `owner-decisions/DECISIONS_FA_0.1.6.2.md`, `rc11-final/02_ZeeNet_Modules_and_Product_FA.md`, `rc11-final/04_ZeeNet_Domain1_Accounts_Organizations_Contacts_Recipients_FA.md`, `rc11-final/05_ZeeNet_Domain2_Providers_Lines_Tariffs_Pricing_FA.md`.

## Product model and scope

- ZeeNet is a Persian-first web panel for managing SMS contacts, campaigns, sender lines, wallet/finance operations, delivery reports, and inbound messages. Web comes first; Android follows only after web approval; PWA and Windows packaging are later V5 phases (P8-P9), not part of P0.
- The active business model has **two role families only**:
  - **Customer:** owns their account, wallet, contact notebooks/profiles, campaigns, inbox-visible messages, and customer API access.
  - **Admin:** ZeeNet operator with independent, explicitly granted permissions. There is no collaborator/branch hierarchy, no customer organization layer, no subuser layer, and no identity substitution. [ADR-0004](../02-architecture/adr-0004-local-account-boundaries.md) governs authorized administrative access through the customer-panel button. Legacy organization/subuser/Act-As material is superseded (C-03); the meaning of `tenant_id` and account scoping must be finalized before dependent API/event schemas (G-08).
- Product behavior is implemented on the V5 Laravel/Docker/VPS target described in [V5 architecture](../02-architecture/v5-architecture.md). RC11 module catalogs remain useful as domain inventory, not as an approved API contract or stack decision.
- No real customer data, real payment, or real SMS send is used during P0-P10 test work. Synthetic data and simulated providers are mandatory until separate explicit authorization.

## Customer lifecycle and identity gate

Owner-confirmed lifecycle order:

1. Register with mobile number and OTP verification.
2. Enter the free panel.
3. Complete the identity/profile information.
4. Submit identity documents for administrative review.
5. After document approval, financial activity, sending activation, and panel purchase become available according to the approved rules.

Current requirements:

- **Mandatory profile fields:** first name, family name, mobile number, national ID, birth-certificate number, address, birth date and bank card number. Business license and undertaking are optional.
- **Identity documents:** national ID card and birth certificate are required; administrative approval of these documents gates financial activity and sending activation. Mobile/OTP verification proves mobile control only; it is not full identity verification.
- **Mobile number:** verified by OTP; the primary account mobile is immutable in the retained RC11 account rules. OTP codes allow three failed attempts and are short-lived, single-use, rate-limited, and must never be logged.
- **Duplicate identity:** retained RC11 requirements treat national ID as unique even against disabled accounts and prohibit creating a second account for the same identity; any exception is a separate auditable management process. The account is disabled, not hard-deleted, preserving financial and audit history; administrative restore is allowed subject to audit (owner soft-delete/restore rule).
- **Activation gates:** an account with only a verified mobile number must not access operations requiring complete identity/document approval. KYC documents are private files visible only to the owning customer and authorized admins.
- **Open details:** file formats/size limits, document retention, and the exact permission set for document review remain to be finalized (C-11, G-10, G-11). D6/commercial launch approval is still required.

## Wallet, gifts, and commercial activation

- A customer wallet exists independently of the KYC review, so the account can receive and track financial state; spending/sending remains gated by document approval and the other rules in the finance documents. Insufficient credit stops operations; a negative balance is forbidden.
- **Panel purchase:** one-time and tax-free. Exact plan prices are archive-only. The provisional owner default is that a plan upgrade costs the full destination plan price; no prorated difference or upgrade discount exists unless a new owner decision creates one (C-14).
- **Gifts:** a cash gift after a confirmed successful panel purchase applies once per same panel; a free-plan gift applies after identity approval. Base gift values are editable and excluded from public docs. Old RC11 single-offer rules and pre-purchase KYC gift semantics are superseded (C-06). Gifts expire in seven days within one wallet balance. Funding and allocation remain open.
- **Charge tax rule:** for a wallet charge, net credited amount is `floor(payment * 10 / 11)` in integer rial and the difference is recorded as tax. This replaces the older tax-added-on-top position (C-09). Accounting/legal confirmation of invoice presentation and formal tax treatment is still open.
- Detailed wallet, ledger, tariff, reservation, settlement, and refund rules live in [wallet and billing](../03-finance/wallet-and-billing.md) and [refunds and settlement](../03-finance/wallet-and-billing.md#consolidated-refunds-and-settlement).

## Contacts, notebooks, and recipient handling

- Contacts live in ZeeNet's internal PostgreSQL data model. Provider-side address-book/customer features are not used, and the customer never receives provider DB information.
- A contact profile is **shared within the customer account across notebooks** (owner rule; C-05). This supersedes the RC11 model where each notebook held an independent profile for the same number. Custom values belong to the notebook membership. See ADR-0004 for import conflicts (G-09).
- Supported recipient sources are notebooks, file import, and manual entry. Import must validate type/size, preview rows, reject/flag invalid numbers, report per-row acceptance/rejection, and never execute uploaded spreadsheet formulas.
- Phone numbers are canonicalized before dedupe and send. The owner target representation is canonical `+989...` format. Leading zeros in identifiers and UI search inputs must be preserved where the identifier is not a phone number.
- A **duplicate recipient inside one campaign is counted once** (owner rule; C-04). Legacy intentional-duplicate-occurrence rules are superseded, and `PLAN.json` rows P3-08/P6-02 are reconciled in the refined plan snapshot; archived `PLAN.json` is unchanged. A deliberate resend requires a new campaign with fresh pricing/approval unless the owner changes this rule.
- Each campaign freezes a recipient snapshot so later contact edits do not mutate an approved/sent campaign. A variable-bearing SMS with any empty required variable value is rejected.
- Soft delete and administrative restore are allowed; records needed for audit, financial, or delivery history are retained.

## Providers, sender lines, and tariff visibility

- Providers, provider accounts, credentials, routing metadata, and purchase cost/margin are internal ZeeNet operator data. Only authorized ZeeNet admins with the relevant permission may see provider identity or configuration; customers and unauthorized admins must not see provider names, accounts, keys, routing metadata, purchase rates, or profit in UI, API, filters, errors, exports, caches, or notifications. Sender line and the customer-facing sale tariff remain visible where authorized.
- Provider accounts support multiple lines, explicit capability flags, per-account limits, health status, credential rotation, and historical references. Account/provider hard deletion is not allowed; deactivate instead and preserve historical references.
- The initial target provider adapter input is QomSMS REST V3, but the legacy Django adapter is historical. V5 requires a coded, tested adapter behind the replaceable SMS-engine contract; merely configuring a URL/JSON endpoint is not an adapter. Actual provider contract, numeric delivery mapping, rate limits, and batch/idempotency behavior must be established before live use (D6, G-06).
- **Line categories (retained RC11 input):** ordinary advertising, advertising blacklist/service, informational, and ZeeNet special/internal. Categories, ownership (public/shared/dedicated), and billing mode are distinct concepts. Internal ZeeNet lines are never public. Service/blacklist lines require the matching contract and entitlement, not merely UI selection.
- Dedicated line assignment can be free, periodic rental, or contractual sale/transfer, with explicit admin control. Revocation/transfer must stop unsubmitted sends, review pending items, and preserve history; immediate unassign without review is forbidden. `can_send`, `can_receive`, shared use, and inbox ACL are independent, time-bounded permissions.
- During campaign review, an authorized admin may change the sender line, even to a more expensive line, without renewing customer consent. The system must reprice and check sufficient credit before debit, record old/new line, price difference, and actor in audit, and never rewrite the path of an already accepted/sent request. If credit is insufficient, approval/queueing must not proceed.
- **Tariffs:** editable and versioned, with an effective time; ordinary lines use the tariff table, while special-tariff lines may have an integer-rial override. A registered campaign freezes its cost snapshot. Historical price rows are never rewritten. Selling below purchase/completed cost is forbidden, including for senior admins. Only a super-admin-level authorized admin may see purchase cost and margin.
- **Pricing inputs retained from RC11 unless D6 replaces them:** prices are per page/segment; provider fee/coefficient mechanics are versioned and explicit; at least one Persian character selects the Persian tariff group; prefix alone determines operator/tariff class (no live number-portability lookup); rounding is performed once per recipient, upward to integer rial, using decimal arithmetic, never float. Latin/emoji/tariff boundary behavior requires final provider testing. Volume-tier discounts are not an active rule.

## Campaigns, scheduling, and approvals

- **One campaign = one sender line + one send method + up to 30,000 unique recipients** in the initial cap. Arbitrary splitting of a larger list is forbidden. A deliberate resend requires a new campaign and fresh pricing/approval unless the owner changes this rule.
- **Send methods** include one text to multiple numbers, variable text (name/family/allowed fields), private pattern, and eligible sender-line methods. Every campaign records a complete revision; edits create a new immutable revision. Approval or rejection applies to a specific revision; a decision on a stale revision is rejected (HTTP 409 semantics).
- **Registration and reservation:** submitting a campaign reserves the required credit at registration under the then-current cost snapshot. Rejection or a cancellable cancellation releases the reservation. Approval performs atomic repricing/debit/reservation handling, recipient snapshot, and durable outbox creation. Exact mechanics are in the finance documents.
- **Approval queue:** the provisional owner default is that ordinary automatic campaigns go to the admin queue every time; pre-approved patterns may be scheduled directly. This is a provisional default, to be reviewed before commercial launch (C-14). The default approval queue is FIFO by valid revision submission time; the first valid approval decision wins and later decisions receive a conflict. An approval-delay warning defaults to 30 minutes (retained RC11 input).
- **Send window:** normal messages may be sent only 08:00-22:00 Asia/Tehran. A selected time before 08:00 moves to 08:00 the same day; a selected time after 22:00 moves to 08:00 the next day. The exact shifted time must be shown before campaign registration. Patterns may send 24 hours. Whether 22:00 itself is inclusive and final warning copy remain to be confirmed (C-10). All times are displayed in Tehran time and stored in UTC.
- **Dispatch lead:** retained RC11 rule allows a configurable per-provider-account/web-service non-negative lead time (default 7 minutes) for gateway submission and a preflight lead (15 minutes) before contact, while keeping local dispatch. Its interaction with the customer's target time and the 08:00-22:00 window must be confirmed before implementation (G-11).
- **Queue and idempotency:** accepted work is durable, ordered within its approved group, and separated into an urgent OTP/inquiry/financial lane, scheduled/deadline work, and bounded low-priority work. Pause/resume/cancel affect only unsubmitted work. Provider failure pauses the route; automatic provider failover is forbidden; emergency stop halts sends but not inquiry, delivery reporting, or lawful settlement.
- Details of campaign messaging, segment boundaries, polling, and report states are in [campaign and messaging rules](../04-sms-engine/sms-engine-contract.md#consolidated-campaign-and-messaging-rules).

## Delivery, inbox, patterns, and customer API

- Delivery status, financial settlement, and customer publication are separate concerns. A delivery report never creates a new SMS or a second debit. Unknown/pending outcomes are never treated as definitive failure or automatic refund. Customer-visible delivery reports use the approved 15-minute / 5-hour / 24-hour publication schedule and valid corrections; internal polling is separate.
- Billable outcomes per owner decision: delivered to handset, delivered to operator, and not delivered to handset. Other definitive outcomes are refundable; pending/unknown remain unsettled; the provider numeric mapping is unresolved. See [refunds and settlement](../03-finance/wallet-and-billing.md#consolidated-refunds-and-settlement).
- Inbound messages belong to the line owner/ACL in effect for the assignment period; ambiguous late messages enter an admin review queue, not a random customer inbox. Inbound receipt is free to the customer, default polling interval is 1 minute, and provider webhook is used where supported. Reply messages pass through normal pricing/approval rules.
- Patterns are private to the customer; there is no public pattern catalog. Pattern creation is free, direct edits preserve history, and provider capability must be verified. Pattern sends are allowed 24 hours.
- Customer API activation requires an admin-approved request. Each customer may have only one active API key, valid for at most one year; there is no IP allowlist restriction and no special per-request quota beyond general capacity/security limits. Pattern mode is the default; free-text operation requires explicit permission and never bypasses campaigns, caps, pricing, or approval rules. The raw key is never written to logs or persistent reports and must not remain recoverable after issuance. Public API documentation covers public capabilities; authenticated-only features require login.
- Inbox, pattern, API, monitoring, and export rules are detailed in [inbox and monitoring](../04-sms-engine/sms-engine-contract.md#consolidated-inbox-and-monitoring).

## Customer and admin capabilities

| Area | Customer | Authorized admin |
|---|---|---|
| Account/identity | Register, verify mobile, complete profile, upload private documents, view status | Review/reject/approve documents under permission and audit |
| Contacts | Manage notebooks/import/manual recipients, shared profiles, soft delete, restore via admin | Restore deleted records and inspect audit where authorized |
| Providers/lines | See allowed sender lines and sale prices only | Configure providers/accounts/lines/credentials under split permissions; never expose secrets to customers |
| Tariffs | See applicable sale tariff and campaign pre-invoice | Define/version tariffs, overrides, plans, effective dates and costs under permission |
| Campaigns | Compose, pre-invoice, submit, edit into new revision, cancel/pause eligible work, view permitted publication | Approve/reject, change sender line with repricing/audit, inspect queue/trace/internal statuses |
| Finance | Request card-to-card top-up with private receipt, view single wallet page, ledger, invoices/refunds, campaign financial details | Verify payments, manage adjustments/refunds, reconcile; sensitive cost/margin only for super-admin permission |
| Delivery | View allowed report summaries and three-column recipient table | View internal statuses, polling/quarantine, all allowed recipient details, provider data with permission |
| Inbox/patterns/API | View own allowed inbox, reply, create/edit private patterns, request/rotate/revoke API key | Manage line ACL, inspect ambiguous inbound messages, review patterns and API activation |
| Reports/settings | Export own authorized data, saved/scheduled reports, notifications | Manage versioned settings, alerts, announcements, maintenance, archives, exports and monitoring |

## Explicit non-goals and open decisions

- No product implementation, Laravel installation, Docker service deployment, agent installation, or live integration is authorized by this requirements document.
- No real payment, real bank integration, real SMS send, real customer data, or live provider call is allowed before its own gate and written authorization.
- No claims of legal, tax, accounting, or regulatory compliance are made here. Open items are tracked in [gaps and missing items](../00-governance/gaps-and-missing-items.md), especially G-02 (D6), G-03 (D7), G-06 (provider contract), G-07 (plan amendments), G-08 (tenant/scope), G-09 (shared contact profile), G-10 (legal/accounting), and G-11 (operational parameters).

## Consolidated Non-Functional Requirements

<a id="consolidated-non-functional-requirements"></a>

Retained requirements; all original authority boundaries remain unchanged.  [Original version before consolidation](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/01-requirements/non-functional-requirements.md).

### Purpose and sources

This document states cross-cutting quality attributes for ZeeNet V5: reliability, performance, scalability, observability, maintainability, deployment, localization, and operational constraints. Capacity design detail is canonical in [capacity and performance](../06-operations/capacity-and-performance.md).

**Primary sources:** `owner-decisions/docs_addendum/Capacity_FA.md`, `rc11-final/01_ZeeNet_Infrastructure_and_VibeCoding_FA.md` (retained engineering/quality principles only; its Django/cPanel runtime is historical).

### Reliability and data integrity

- **PostgreSQL is the authoritative store.** Redis provides cache/rate limiting and Laravel queue/Horizon support for internal jobs, but it is never the only source of accepted work, financial truth, ledger state, or delivery history. Durable outbox/inbox records in PostgreSQL survive Redis or worker failure.
- **No lost accepted work.** Once an API call returns acceptance, the corresponding business effect, durable work record, and outbox entry must already be committed. A failure after acceptance must be recoverable by replay/reconciliation without duplicate financial effect.
- **Idempotency and dedupe.** Sensitive requests and asynchronous events carry stable IDs/idempotency keys. Duplicate submissions, concurrent approvals, repeated webhooks, duplicate/out-of-order delivery reports, and worker restarts must produce at most one valid economic effect. Same idempotency key with different input is rejected.
- **No blind retry.** After an external provider call has started, a timeout or connection loss is an `UNKNOWN` outcome; do not retry until reconciled or proven idempotent by the provider contract. Leases have short validity, renewal, and fencing; lease expiry is not permission to resend.
- **Failure isolation.** Provider failure pauses only the affected route/account capability; inquiry/reporting/settlement for prior sends continues. There is no automatic failover to another provider/account. Emergency stop halts sending, not lawful polling or settlement.
- **Recovery.** Redis failure or restart, worker/process crash, network interruption, provider failure, DB recovery, and instance replacement must be testable with no missing accepted work and no duplicate financial/outbound effect. After DB recovery, stop egress, invalidate old processor generations, reconcile, and quarantine unknown items before resuming.
- **Proposed recovery objectives (not yet approved):** at most 5 minutes of data loss and 2 hours for technical recovery are planning inputs only (P10-07); approved RPO/RTO, backup encryption/key management, and restore evidence are open (G-11, G-13). Backups must be daily/weekly/quarterly/pre-release as planned, stored encrypted off-VPS, and restore-tested. Automatic database rollback is forbidden; restore follows a controlled procedure.
- **Data lifecycle:** financial records are append-only/immutable and kept permanently; corrections are separate compensating entries. Covered non-financial items may be archived after six months only after verified encrypted archive receipt; open dossiers and permanent financial records are never purged. Exact retention remains subject to privacy/legal approval.

### Performance and capacity

- **No fabricated numbers or blanket capacity promises.** All throughput, latency, resource, and cost figures must come from reproducible measurements on identical hardware, dataset, workload, version, and duration.
- **Design-lab target:** `2,000,000` input requests/second is a distributed design-lab target from `Capacity_FA.md`. It is not a VPS capability claim, production SLO, or SMS/HTTP delivery rate. `30,000` recipients in one campaign correspond to one API request plus up to `30,000` potential delivery tasks; SMS sending rate is distinct from HTTP request rate.
- **Bounded resources:** define CPU/RAM/IO/network/disk budgets from real hardware; bound container/worker counts, DB connections, request size, timeouts, connection pools, retries with jitter, batch sizes, and export/report batches. Use cursor pagination, not unbounded offsets/exports.
- **Database discipline:** create PostgreSQL indexes from actual queries, `EXPLAIN`, and query counts; partition only after measured growth; avoid N+1 queries; keep transactions short; never hold a DB lock across network I/O. Sharding is only considered after proven need and must keep an account and its financial records in the same shard with reconciliation before movement.
- **Scalability order:** scale stateless app/worker processes first; then separate data services; add read replicas/partitioning only after observing a real bottleneck. Delayed reports may read replicas only if lag is visible; financial/billing paths use authoritative data.
- **Capacity path and stop conditions:** follow the staged ingress, service, data, queue, and recovery rules in [capacity and performance](../06-operations/capacity-and-performance.md). Stop on first duplicate financial effect, cross-account/tenant leak, lost accepted work, budget overrun, or rejected hard limit; record cause and corrective version before resuming.
- **Measurement metrics:** per relevant phase record CPU-seconds per 1,000 successful operations, peak RSS (MB), I/O bytes per operation, DB growth/transactions, p95/p99 latency, queue lag, RPS, SMS/s, DLR/s, error rates, and cost per period/million successful operations. Compare only on identical hardware/dataset/workload/version/duration.
- **Load-test safety:** test data is synthetic and isolated; no live provider sends or real payments. k6 and metrics run in separate profiles, not as mandatory overhead on small dev/VPS environments. Heavy tests are prohibited on shared hosting; the legacy Passenger/shared-host section of `Capacity_FA.md` survives only for resource math and no-heavy-testing constraints.
- **Local warm-path target, binding corrective rule, and 2026-12-22 local candidate (2026-12-22):** the pre-P2-05 investigation measured baseline warm `/api/v1/health` at 1821.43 / 2009.14 / 2529.10 ms mean / median / P95 over the Windows bind-mount test stack, versus 7.17 / 6.12 / 16.08 ms in an experimental container-filesystem candidate (all tested endpoint P95 values <= 36.16 ms). The local target for this investigation is warm `/api/v1/health` below 200 ms; it is not a production SLO, VPS claim, or concurrent-load result (SLO/alert thresholds remain G-11). Runtime PHP code and `vendor` must be served from an immutable image (or a Linux named volume in local dev with an explicit sync/rebuild path), not Windows host bind mounts. Production images must be built with `composer install --no-dev --optimize-autoloader`. If config/route caches are enabled, they must be generated per container at entrypoint/runtime into a writable runtime layer or tmpfs using runtime environment/secrets, fail-closed, readable by `www-data`, with restrictive cache permissions and never baked with secret values into an image layer. The config cache contains plaintext application/database/Redis secrets, must be excluded from backups/core dumps, and regenerated on secret rotation; before enabling `config:cache`, request-time `env()` calls must move to `config()` or real process environment. Route cache (no closure route actions) is environment-independent. Local-dev named volumes must keep OPcache timestamp validation enabled; production may disable OPcache timestamp validation only with immutable-image container recreation (new PHP-FPM master, not only graceful reload) on deploy. Timeouts or dynamic health caching must not be used to hide latency. The owner-authorized 2026-12-22 local candidate now implements these rules (versioned panel image, no PHP runtime host code/vendor mounts, optimized classmap, guarded per-container caches mode `700 www-data:www-data` in tmpfs, production OPcache, and bounded readiness timeouts/retries) and passed local isolated-test validation: final `final-2c9c0f21-final` run warm health median 6.27 ms / P95 23.07 ms and a bounded 8-concurrency read-only sample (160 requests, 8 sessions, 44.8 req/s, zero errors, P95 296.56 ms). These are local synthetic measurements only; Nginx static `web/dist` bind mounts are assessed separately, live deployment is not performed, and VPS/capacity/cost evidence remains open under PERF-05/G-04. Evidence, rejected options, open actions, and specialist review are in [capacity and performance](../06-operations/capacity-and-performance.md#2026-12-22-zn-r1-performance-implementation-and-validation-local-candidate).

### Observability and auditability

- Expose versioned health and readiness endpoints whose status reflects real dependencies (PostgreSQL, Redis, queue/processor, engine connectivity where applicable) with bounded retry and timeouts. Do not report healthy when required dependencies are unavailable.
- Structured logs include correlation/request IDs, actor, action, outcome, and timing where appropriate, with rotation and retention. Logs are PII-free and secret-free; message bodies, OTPs, tokens, KYC data, payment receipts, and credentials must not be logged.
- Metrics cover request latency/error rates, queue lag, oldest job age, worker/processor health, provider connection/credit/auth errors, unknown/quarantined counts, DLR lag, resource usage, and export/backup jobs. Alerts distinguish severity and are tested with simulated faults; alert delivery itself must not leak confidential data.
- Audit trails record sensitive administrative actions: identity review, provider/credential change, tariff/plan/override publication, payment verification, wallet adjustment/refund, campaign approval/rejection/line change, permission change, export/download/restore, settings/announcements, and emergency stop. Each entry includes actor, time, reason, version, target, and safe before/after values (never secrets).
- Internal and external monitoring are independent; an optional external service may be configured by authorized admins. Monitoring integrations must not become a single point of failure for sending, polling, or financial processing.

### Security, privacy, and compliance quality

- Security and access requirements are canonical in [security and access requirements](../01-requirements/business-requirements.md#consolidated-security-and-access-requirements); architecture controls are in [security and privacy architecture](../02-architecture/data-and-integration.md#consolidated-security-and-privacy).
- Deny-by-default authorization, input validation, output encoding, CSRF for cookie sessions, webhook signature/replay protection, rate limits, PII redaction, dependency/image scanning, and secret rotation are engineering release criteria, not optional hardening.
- Test environments never connect to production or use real data/payment/SMS. Production deployment is separately authorized at P11. Legal/accounting/tax/privacy compliance is not claimed; approval is an open gate (G-10).
- Dependency and supply-chain quality: Composer/npm/container lockfiles are reviewed and tracked; exact versions/digests are pinned; banned versions are excluded; install scripts are reviewed; images are minimal multi-stage builds; CI builds from a fixed commit and scans before deployment.

### Maintainability and engineering quality

- **Stack:** Laravel 13.x on PHP >= 8.3 (stable supported version pinned during P0), PHP-FPM + Nginx first; PostgreSQL; Redis; Docker Compose on a VPS. Octane is considered only after CPU/RAM/latency comparison and worker-state safety. No Python product service; Python is limited to team/analysis tools and non-PHP contract-test fixtures.
- **Modular monolith:** one Laravel codebase with explicit module boundaries (domain/application/infrastructure/presentation or equivalent), interfaces/contracts, architecture tests forbidding direct cross-module table reads/writes, and a small shared kernel. Ownership of identity, contacts, providers/lines, tariffs, wallet/ledger, campaigns, engine protocol, DLR/inbox, API/patterns, reporting/operations is explicit and versioned.
- **SMS engine replaceability:** shared language-neutral durable protocol (JSON schema/transport) with contract tests and a non-PHP fixture consumer; PHP serialization or Laravel Queue internals are not the integration contract. Rust migration is a future option, not part of the current delivery.
- **Quality gates:** targeted tests per phase (unit, integration, contract, architecture, feature/UI, security-negative, backup/restore, capacity); Laravel PHPUnit/Pest; PHP/TypeScript lint and build; API schema validation; browser tests; independent QA/police reviews where required. Test evidence is tied to a fixed revision and matched logs/hashes; no self-approval.
- **Migrations and releases:** expand/contract migrations compatible with the prior app version; no automatic DB downgrade. Immutable images/digests; release lock; versioned health; rollback to a previously healthy image; build/deploy timestamps. The target of at most 3 minutes for deploying a pre-built change is an aim, not a guarantee.
- **Documentation and traceability:** public docs use refined public-safe content with archive-relative source citations. Requirements/status derive from the single authoritative ledger `docs/07-plan/plan-status.json` and its generated dashboard; do not duplicate raw private documents or stale status snapshots.

### Localization, accessibility, and UI quality

- Persian RTL is the primary interface language. All dates/times display in Jalali/Tehran time (24-hour), while storage is UTC; all operational amounts display in integer rial and API transport uses exact decimal integer strings, never float/JavaScript `Number`.
- Normal SMS scheduling uses the Asia/Tehran 08:00-22:00 window, with the owner-defined before/after shifts and explicit warning; patterns may send 24 hours. Exact boundary semantics and warning text remain open (C-10).
- UI must preserve the pinned upstream template shell and accessibility: keyboard operation, focus return/escape for modals, touch targets (44px for independent controls), readable zoom/large text, screen-reader labels, and no whole-page horizontal overflow at 320-400 CSS px. Tables keep single-line rows with independent horizontal scroll.
- PRD/UI-F01..F08 rules are canonical in [UI and UX standards](../05-ui/ui-and-ux-standards.md). No dark-mode acceptance is claimed without an owner ruling (C-16).

### Operational and documentation constraints

- **P0 scope:** P0-01/P0-02 documentation does not install Laravel, create Docker services, build agents, seed the UI template, write product code, call providers, or process payments. `P0-LDG-01` was accepted 2026-12-19 after owner approval and independent read-only review PASS; P1 entered in local Docker scope with all 14 P1 rows pending and no receipts at entry; P1-01 and later P1 rows were accepted only with their own ledger receipts (current counts live only in `plan-status.json`).
- **Host-dependent work (deferred):** VPS provisioning, real deployment, restore/rollback, and staging proof move to the pre-official-release stage; second-device handoff is suspended until the next developer joins (P0-12..P0-16, P0-18; G-04). Rows remain pending, are not skipped or simulated, and do not block local development or `P0-LDG-01`.
- **D6/D7/UI-BASE-01 gates:** D6 remains `release-ready=false`; formal D7/GF-05 remains incomplete (the owner's 2026-12-20 local-comparison amendment permitted bounded local implementation after safety checks and independent review without granting formal D7); UI-BASE-01 template provenance was verified at P0-17 and P1 seeding/dependency rows were subsequently accepted with their own ledger receipts. D6/D7/external provider access do not block local P0 development or `P0-LDG-01`, but remain required for their deferred gates; P1 entered local Docker scope on 2026-12-19 with all P1 rows pending at entry; P1-01 and later P1 rows were accepted only with their own ledger receipts (current counts live only in `plan-status.json`). See [delivery gates and evidence](../06-operations/delivery-gates-and-evidence.md).
- **Public repository:** apply the [publication checklist](../00-governance/repository-visibility.md#publication-checklist) throughout development.
- **Evidence discipline:** a requirement is not accepted because a document exists. Acceptance requires the plan row's required evidence, matched revision/hash/log, independent review, and supervisor/governance approval recorded through the V5 machine gate.

## Consolidated Security and Access Requirements

<a id="consolidated-security-and-access-requirements"></a>

Retained requirements; all original authority boundaries remain unchanged.  [Original version before consolidation](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/01-requirements/security-and-access-requirements.md).

### Purpose and sources

This document defines the security, identity, authorization, privacy, and abuse-control obligations for ZeeNet V5. Implementation architecture is described in [security and privacy architecture](../02-architecture/data-and-integration.md#consolidated-security-and-privacy); this page states what must be true and what evidence is required. Nothing here is implemented in the P0-01 baseline.

**Primary sources:** `owner-decisions/DECISIONS_FA_0.1.6.2.md`, `rc11-final/01_ZeeNet_Infrastructure_and_VibeCoding_FA.md`, `rc11-final/04_ZeeNet_Domain1_Accounts_Organizations_Contacts_Recipients_FA.md`, `rc11-final/05_ZeeNet_Domain2_Providers_Lines_Tariffs_Pricing_FA.md`, `rc11-final/07_ZeeNet_Domain4_Wallet_Refunds_Payments_FA.md`.

### Security principles

- **Deny by default, allow explicitly.** Every route, API operation, background job, file download, export, report, setting, and event consumer checks authentication, permission, and account/scope ownership on the server. Hidden UI or filtered dropdowns are not authorization.
- **Least privilege and separation of duties.** Admin permissions are independent grants (for example: view provider, create account, change settings, manage credentials, verify payment, approve campaign, correct delivery/wallet, view sensitive reports). High-risk actions require additional controls such as re-authentication, second approval, or audit.
- **Defense in depth.** Enforce scope and permission in the API/application layer, in query constraints, in file/export delivery, and in the database where appropriate. Never rely on a single client-side or middleware check.
- **Fail closed.** Missing provider mapping, unknown delivery status, ambiguous financial operation, unrecognized webhook, missing credential, unavailable Redis/DB, or failed backup verification must not silently grant access, resend, settle, refund, or disclose data.
- **Synthetic data only until authorized.** Real identity documents, customer/recipient data, payment receipts, real numbers, real provider credentials, and live sends are forbidden in development and tests until a separate written authorization.

### Identity and authentication

- Customer registration follows the owner flow: mobile number plus OTP, entry to the free panel, mandatory profile completion, private document upload, and administrative review. Mandatory fields are first name, family name, mobile, national ID, birth-certificate number, address, and birth date; business license and undertaking are optional.
- Mobile/OTP verification is separate from full identity verification. Operations that require full identity/document approval must check that state server-side, not just the mobile-verified flag.
- OTP and one-time codes must be unpredictable, short-lived, single-use, rate-limited per number/session/source, invalidated after use or expiry, and never returned in logs, URLs outside controlled flows, or error messages. Retained RC11 rules require expiry/reuse/attempt-limit tests (P3-02).
- Account lifecycle: no hard delete; primary mobile is immutable under retained RC11 rules; national ID uniqueness persists even against disabled accounts; administrative disable/restore is audited. Soft delete/restore of operational records is distinct from identity status.
- Administrative login requires strong authentication, including MFA/2FA and personal credentials/keys where required by `EXEC-02` and P0-05. Sensitive credential changes (provider API key or endpoint) require fresh re-authentication and, where specified, senior-admin confirmation. Repository/team access requirements are defined separately in the [repository access policy](../00-governance/repository-access-policy.md).
- Session handling: session fixation/rotation on login, secure cookie attributes, CSRF protection for cookie-based sessions, logout invalidation, role-change/session revocation, and bounded inactivity/timeout policy. Exact inactivity durations remain open (G-11).
- Password/token storage uses modern one-way hashing or encryption as appropriate; secrets are never stored in source, logs, receipts, or public docs.

### Authorization model

- Active roles are **customer** and **admin** only. Admin permissions are independent and revocable. There is no customer organization/subuser/collaborator/branch/Act-As layer in the current model; legacy RC11 permissions for those concepts are superseded (C-03).
- A customer may access only their own account resources: wallet, ledger, contact profiles/notebooks, recipient snapshots, campaigns, sender-line entitlements visible to them, delivery reports, inbox items allowed by line ACL, patterns, API keys, exports, and notifications. Direct object references to another customer's ID must be rejected as not found/forbidden without leakage.
- An admin may act only within granted permissions and scope. The following are separate, auditable capabilities:
  - view/edit providers, accounts, lines, capabilities, and health;
  - manage provider credentials (with re-authentication; second approval for API key/endpoint changes);
  - define/version tariffs, plans, overrides, and effective dates;
  - review KYC documents;
  - approve/reject campaign revisions and change sender lines with repricing;
  - verify card-to-card payments, adjust wallet/ledger entries, and manage refunds;
  - view full recipient numbers, inspect internal delivery states, resolve quarantine/unknown items;
  - view provider purchase cost/margin (super-admin-level permission only);
  - manage settings, announcements, alerts, archives, exports, and audit logs.
- `tenant_id` is used in the V5 event contract, but the exact account/tenant boundary and admin scope definitions after organization removal are not yet finalized (G-08). Until resolved, no schema, API, or event contract may assume legacy organization/subuser semantics.
- Permission changes take effect on existing sessions/tokens according to a defined revocation policy. A revoked role must not retain access through cached pages, open WebSocket/polling responses, saved filters, signed export links, or downloaded files.

### Sensitive data and confidentiality

| Data class | Examples | Required handling |
|---|---|---|
| Public | Refined docs, public API documentation, approved UI copy | Public-safe only; no source secrets or commercial values |
| Internal | Versioned settings, aggregate metrics, non-sensitive configuration | Authenticated staff access; no public exposure |
| Confidential | Contact profiles, recipient numbers, message text, campaign snapshots, inbox messages, KYC documents, wallet/ledger/payment records, receipts, custom fields, audit trails | Encrypt in transit and at rest; strict owner/admin permission; field-level projection; no PII in logs; private file storage; retention/backup controls |
| Restricted | Provider credentials/API keys, webhook secrets, signing keys, provider purchase cost/margin, raw private source archive, security tokens | Vault/secret store or encrypted secret handling outside Git; need-to-know; masking; rotation; never in logs, errors, exports, prompts, or test fixtures |

Additional mandatory controls:

- **Provider secrecy:** provider name, account identity, API key, routing metadata, purchase cost, and margin must never reach customers or unauthorized admins through UI, API, filters, search, sort options, errors, exports, caches, notifications, nested objects, or inference. Server-side projection is required before serialization. Only authorized admins may see provider data; only super-admin-level permission sees purchase cost/margin. The customer sees the sender line and sale tariff.
- **Recipient privacy:** full recipient numbers are shown only to the owning customer with the required permission, or to a system admin with explicit sensitive-data permission and audit. Public approval queues and trace views remain masked. Anyone without permission sees masked values or no value.
- **KYC and payment files:** private storage outside the web root, validated type/size/content, served only through authorized application endpoints or short-lived scoped access, never indexable or publicly guessable. Receipts and invoices are visible only to the owning customer and authorized admins. KYC retention and encryption/key management are open (G-10, G-13).
- **Financial integrity:** sensitive financial operations carry an idempotency key bound to account, operation, and canonical input hash. Same key with different input is rejected. Duplicate, concurrent, replayed, or late events must create at most one financial effect. Corrections are separate compensating entries; ledger rows are never edited or deleted.
- **Data in logs and monitoring:** structured logs exclude secrets, OTP codes, passwords, full API keys, full KYC/payment contents, and unnecessary PII. Use correlation/request IDs and redaction. Log rotation and retention are required; raw logs are not committed or fed to external tools.

### Web, API, and integration security

- All external traffic uses valid TLS. Only the ingress (Nginx) is public; PostgreSQL, Redis, internal workers, and the SMS engine are not exposed publicly.
- Input validation is performed server-side for type, length, format, range, business invariants, and allowed state transitions. Use parameterized queries/ORM protections; no string-built SQL. Output encoding and CSP/security headers must prevent script injection; message content is displayed as plain text, never active HTML.
- CSRF protection is mandatory wherever cookie-based sessions are used. Token-based APIs are used only where justified by the threat model; tokens have bounded lifetime, revocation, and scope. CORS is deny-by-default outside the configured application origin.
- Rate limiting and abuse controls apply to login, OTP, registration, password reset, payment requests, campaign submission, API requests, exports, file uploads, provider tests, and inbound webhooks. Customer API keys are one active key per customer, valid at most one year, with no special IP allowlist requirement; general capacity and security limits still apply.
- Webhooks/callbacks require source authentication (signature or official method), timestamp/replay protection, idempotent processing, schema validation, and strict separation from customer-authenticated endpoints. Unknown/duplicate/out-of-order callbacks are recorded without duplicate side effects.
- Provider API endpoints and any outbound URL are restricted to approved HTTPS destinations using allowlists and SSRF protections (no arbitrary URL fetching, no internal metadata/localhost access). Provider connection tests occur before activation; real test SMS requires explicit admin request and budget/authorization.
- File uploads: validate extension/MIME/content, enforce size limits, store outside web root, randomize storage names, reject executable/active content, scan where supported, and never execute spreadsheet formulas. Exports must prevent CSV/Excel formula injection and preserve data precision (rial/date/leading zeros).
- Export/report access: authorization is checked when generating, publishing, and every time a file is downloaded. Revoking a role or link immediately prevents access. Large exports run through bounded background jobs; links are private, expiring, and non-enumerable. Inbox exports are Excel-only.
- No database or Redis port is published publicly in Compose. Provider and internal service credentials are injected through runtime secrets/env, never baked into images or committed. Images use minimal runtime dependencies without development tools.

### Infrastructure, supply chain, and deployment security

- **Repository visibility:** the repository is currently public by owner decision, with refined public-safe material only. ADR-0003 applies across all phases. Raw private sources, exact commercial values, secrets, real customer data, private screenshots, backups, and local volumes must never be committed while public.
- **Secret management:** `.env` files, credentials, private keys, tokens, database dumps, local Docker volumes, and generated logs/artifacts are ignored by `.gitignore`. Secret scanning, mock-secret negative tests, and checks rejecting unsafe builds are required (P0-09). Real secrets live outside Git with rotation and least privilege.
- **Access to GitHub/CI/VPS:** least privilege, MFA/personal keys, no shared author accounts, deploy permission separate from author permission, minimal runner access, no long-lived credentials in public repos, and branch protection/fast-forward-only workflow as defined by V5 governance. The five-developer repository access model, view-only outside-shift rule, and server-side enforcement targets are in the [repository access policy](../00-governance/repository-access-policy.md); operational writer-lease commands are in the [writer-lease workflow](../06-operations/writer-lease-workflow.md).
- **CI/CD:** build/test/scan from a fixed commit with locks; produce immutable image/asset digests and SHA; deploy staging only after test receipt and release authorization; never copy development dependencies, secrets, or agent tools to VPS. Production release is manual and separately authorized (P11).
- **Dependencies and images:** lock Composer, npm/pnpm, and container dependencies; scan them; pin exact versions/digests; explicitly exclude banned `vite 7.1.11`, `vite 7.3.7`, and `axios 1.12.2` (direct and transitive) and other security-blocked versions. No unreviewed auto-install scripts.
- **Database and backup security:** PostgreSQL and Redis bind only to the private network; backups are encrypted off-VPS; restore is tested; Redis is never the sole source of financial/queue truth. Database migrations are expand/contract with no automatic destructive rollback.
- **Secrets in prompts/tools:** no real secrets or private data may be sent to Graphify, external models, issue trackers, screenshots, or logs. Graphify input/output/cache is local and sanitized (GF-03).

### Privacy and retention requirements

- Collect only data needed for the approved flow. KYC, contact, payment, message, delivery, and audit data have separate purposes and access scopes; do not reuse KYC data for marketing or provider address books.
- Recipient and message data are visible only within authorized campaign/line scope; no provider-side customer/contact database is used. Inbound ownership follows the line's assignment history and ACL; ambiguous late messages go to an admin review queue.
- Raw screenshots for UI evidence are stored only in ignored local directories (`.zeenet/local/ui/`) and are never committed, sent externally, or included in public docs. Only sanitized review reports may be shared.
- Retention/archival rules must be approved before production: six-month archive of covered items with encrypted local archive and receipt verification, permanent financial/open records, backup retention, log retention, and legal/KYC retention. No cleanup may run without verifying the archive copy. Exact durations are open (G-11, G-13).
- Data-subject/legal obligations, encryption/key management standards, and incident-notification duties need legal/security approval before commercial launch; this baseline makes no compliance claim (G-10, G-13).

### Threat-to-control checklist

| Threat | Required controls | Verification direction |
|---|---|---|
| IDOR / cross-account data leak | Server-side scope checks on every query, file, export, report, inbox, and event; non-enumerable IDs; negative tests | P2, P3, P5, P7, P10 negative tests |
| Privilege escalation / stale role | Independent permissions, deny-by-default, session/token/saved-view invalidation, re-auth for sensitive changes | Role-change and revoked-link tests |
| Provider identity/cost leak | Server-side projection, field allowlist, no provider filters/options/errors for customers, super-admin cost permission | P4-07 and P10 negative tests |
| Duplicate or lost financial effect | Idempotency keys + input hash, unique economic effect IDs, durable outbox/attempt, zero duplicate tests, immutable ledger | P5, P6, P10 fault tests |
| Blind resend / ambiguous delivery | Persist attempt before call; timeout = UNKNOWN; inquiry/reconcile before retry; no automatic failover | Engine contract and P6/P10 fault tests |
| Webhook forgery/replay | Signature/source verification, timestamp/replay window, idempotent inbox, schema validation | Contract and negative tests |
| SSRF / provider endpoint abuse | Fixed HTTPS allowlist, URL validation, network egress controls, deny internal addresses | P4 integration tests |
| Malicious upload / export injection | Type/size validation, private storage, safe rendering, formula neutralization, download authorization | P3, P5, P7 tests |
| Secret exposure | Ignored env/secrets, secret scanning, masked display, re-auth, rotation, no logs/images/Git | P0-09 negative tests and scans |
| Supply-chain compromise | Lockfiles, reviewed install scripts, pinned versions/digests, banned-version checks, dependency/image scans | P0-11, P1-07, P10 |
| Abuse / denial of service | Rate limits, admission/backpressure, bounded queues/resources, OTP lane protection, 429/503 semantics | Capacity and security tests |
| Backup/data loss | Encrypted off-VPS backups, tested restores, Redis non-authoritative, reconciliation after recovery | P0-14, P10-06/07 |

### Open security decisions and non-claims

- Open: G-02 D6/interfaces, G-06 provider mapping/contracts, G-08 tenant/admin scope, G-10 legal/accounting/privacy, G-11 security parameters, G-13 backup/key-management/evidence, G-16 independent review.
- This baseline contains no product security implementation or product test result. P0-05's local writer-lease fixture and read-only GitHub state snapshot are governance/tooling evidence only; the P0-05 row remains pending without real second-member viewer or unauthorized-push rejection evidence. Second-device/Phase B evidence is suspended/deferred by the owner's 2026-12-19 sequencing decision ([ADR-0002](../02-architecture/adr-0002-local-docker-development-first.md)) and does not block local development or `P0-LDG-01`; `P0-LDG-01` was accepted 2026-12-19 and P1 entered local Docker scope with all 14 P1 rows pending and no receipts at entry; P1-01 and later P1 rows were accepted only with their own ledger receipts (current counts live only in `plan-status.json`). No statement here should be reported as a passed product security control, compliance certification, or plan-row acceptance evidence.
