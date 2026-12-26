# Data and Integration

## Purpose and current status

This document describes the target V5 data ownership, durable messaging, API/integration boundaries, and data lifecycle. For implemented migrations, diagnostics and the first event contract see [local module boundaries](module-boundaries.md). Event transport and export jobs remain design targets. Names in historical RC11 ERD/OpenAPI/registry artifacts are design inputs, not final table or endpoint names.

**Primary sources:** `v5-kit/REBUILD_FA.md`, `rc11-final/01_ZeeNet_Infrastructure_and_VibeCoding_FA.md`, `rc11-final/02_ZeeNet_Modules_and_Product_FA.md`, `rc11-final/08_ZeeNet_Domain5_Integration_Operations_Product_FA.md`, `rc11-final/Available_Catalog_RC11.json`, `rc11-final/OpenAPI_Design_RC8.json`, `rc11-final/Registry_Design_RC11.json`, `rc11-final/operation-index.json`.

The reconstructed `OpenAPI_Design_RC8.json` contains 159 operations and is **not original, not approved, and release-ready=false** (SRC-032). The reconstructed catalogs/registries/operation index (SRC-021, SRC-039, SRC-049) and historical ERD/architecture (SRC-025, SRC-019) provide domain vocabulary only; D6 remains unresolved (G-02). No product implementation may begin from those files as if they were an approved contract.

## Data ownership map

Final module/table names are decided in P2. Ownership and invariants are fixed inputs:

| Domain | Owns | Key invariants and boundaries |
|---|---|---|
| Identity and access | Accounts, sessions, OTP/MFA factors, KYC status and document metadata, admin permissions, audit events | Customer/admin roles only; permissions independent; no collaborator/branch/Act-As layers; KYC documents private; no hard delete |
| Account scope | Account/tenant boundary, user-account linkage, admin scopes | `tenant_id` semantics after legacy organization removal must be finalized (G-08); every scoped record/query/file/event uses the same boundary |
| Contacts and recipients | Shared contact profiles, notebooks, import batches, recipient snapshots | Profile shared across notebooks (C-05); canonical numbers; duplicate recipient once per campaign (C-04); snapshot immutable for a campaign; empty required variables rejected |
| Providers and lines | Providers, provider accounts, encrypted credentials, capabilities, health, sender lines, assignments, line ACL | Provider data internal; credentials masked/re-auth/rotation; no auto failover; line `can_send`/`can_receive`/share/ACL independent and time-bounded; historical ownership preserved |
| Tariffs and pricing | Tariff versions, plans/assignments, integer-rial overrides, fees/coefficients, effective dates, price/policy snapshots | Versioned/effective-dated; historical rows immutable; no sale below cost; campaign snapshot fixes cost/policy for its lifetime; rial integer no float; exact values in secured operator config only |
| Wallet and ledger | Wallets, balances/projections, ledger entries, idempotency records, reservations, settlements, refunds, adjustments | One immutable ledger owner; no negative customer balance; every economic effect has a unique ID; corrections are separate entries; duplicate/concurrent/replayed operations produce one effect; returns go to original cash/gift source |
| Payments and invoices | Card-to-card requests, declared/actual amounts, private receipts, verification, invoices, tax records | Receipts private; declared vs actual vs net credit distinct; charge net/tax rule versioned; panel purchase one-time/tax-free; verification duplicate-safe; legal/accounting details open |
| Campaigns and approvals | Campaigns, immutable revisions, recipient snapshots, approval decisions, queue/order metadata | One line, one send method, max 30,000 unique recipients; first valid decision wins; stale revision rejected; atomic repricing/debit/outbox at approval; sender-line change no re-consent |
| SMS engine state | Durable commands, leases/fencing, attempts, provider submit/receipt records, DLR/inbound events, quarantine/reconciliation, engine health | Attempt persisted before external call; timeout after call start = `UNKNOWN`; no blind retry/auto failover; payload allowlist; no secrets in events; engine owns provider adapters |
| Delivery reporting | Valid DLR/state transitions, last valid report timestamps, publication views, recipient outcome projections | Reports never send SMS or debit; unknown is not definitive failure; valid reports do not regress; duplicates/out-of-order handled; customer publication 15m/5h/24h |
| Inbox and patterns | Inbound messages, ownership/ACL, read state, private patterns/revisions, replies | Ownership based on assignment period and ACL; ambiguous late items to admin queue; patterns private-only; replies priced/approved normally |
| Customer API | API applications, active key metadata/verification material, expiry/revocation, request logs without secrets | One active key per customer; max one-year validity; raw key never logged/recoverably stored after issuance; pattern default, free-text permission bounded |
| Reports, exports, settings, ops | Saved filters, report definitions, private export jobs/files, versioned settings, announcements, alerts, archives, audit | Same filter/scope produces matching stats/count/export; authorization rechecked at generation, publication, and every download; no formula injection; Inbox export Excel-only; archive receipt verified before cleanup |

## Data rules

### Time, money, numbers, and text

- Store timestamps in UTC; display in `Asia/Tehran` (Jalali, 24-hour). Date-only fields retain their local-day meaning. Campaign scheduling uses the owner send-window rules and explicit shifted-time warning.
- Store/transport operational rial amounts as exact integer values or decimal strings in APIs, never floats or JavaScript numbers. Pricing components use decimal arithmetic and round once per recipient upward to integer rial unless a specific owner rule says otherwise (charge tax uses floor as defined in [wallet and billing](../03-finance/wallet-and-billing.md)).
- Normalize phone numbers to canonical form before dedupe; preserve leading zeros/LTR representation for identifiers that are not phone numbers. Persian/Arabic/Latin digits normalize for matching where appropriate without silently modifying stored evidence.
- Message text is plain text, never active HTML. Variable values are expanded before final length/segment evaluation; Persian boundary is 63 characters plus newline plus the opt-out token `لغو11` after expansion; Latin/emoji boundary awaits provider testing. No silent truncation.
- Every table/entity has a clear identity strategy. Internal surrogate IDs are not authorization; ownership/scope checks always run server-side.

### Snapshots and immutability

- **Campaign snapshot:** recipient list uniquely deduped, final message text/variables, sender line, send method, cost components, tariff/pricing version, refund-policy snapshot, schedule/time basis, and revision identity. Later edits to contacts, tariffs, policies, or line assignment do not mutate a submitted/accepted snapshot. Editing a campaign creates a new revision.
- **Tariff/policy versions:** effective-dated and never rewritten. A reprice caused by an admin sender-line change is recorded as an explicit audit event on the affected pending revision; already accepted/sent paths are not altered.
- **Financial ledger:** append-only. Corrections/reversals/adjustments are separate linked entries. No update/delete of posted ledger effects. Balance can be derived or safely projected, but ledger is the authority.
- **Immutable events/audit:** append-only entries include actor, time, correlation, version, target, reason, and safe before/after values (no secrets). Retention/legal holds apply.

### Soft delete and restore

Operational records support soft delete and authorized admin restore where specified (contacts, notebooks, patterns/inbox items as applicable). Deleted records must not appear in normal active lists or sends, while references from campaigns, ledger, delivery, and audit remain resolvable. Restore is permission-gated and audited. Identity disable/restore is distinct and retains history.

### Retention and archive

- Permanent: financial ledger, settlement/refund records, invoices/receipts metadata, audit of sensitive actions, and records required for open disputes/unknowns.
- Proposed/plan-level: six-month archive of covered items to an encrypted local archive with receipt verification; no purge before archive verification. Logs are rotated with retention. Backup retention and KYC retention require legal/security approval (G-10, G-11, G-13).
- Raw screenshots, local volumes, temporary exports, and backups never enter Git.

## Durable messaging and transactional outbox

The following rules apply to all asynchronous work and are mandatory for the SMS engine contract ([SMS engine contract](../04-sms-engine/sms-engine-contract.md)):

1. **Accept after commit.** In one short PostgreSQL transaction, validate permissions/capacity/idempotency, write the business state change, ledger/reservation entries, durable work record, and outbox event. Return success only after commit. Never hold a transaction open across network I/O.
2. **Idempotency.** Sensitive request keys are bound to account/scope + operation + canonical input hash. Same key + same input returns the existing result; same key + different input is rejected. Unique constraints and transactional checks enforce this under concurrency.
3. **Outbox/inbox.** A dispatcher publishes durable work after commit. Consumers record processed event IDs in an inbox so duplicate delivery is harmless. Redis/Horizon may wake PHP jobs, but durability comes from PostgreSQL. Redis failure must not lose accepted work.
4. **Leases and fencing.** Workers claim durable work with a time-bounded lease and monotonically increasing ownership/fencing token validated at completion. Only the current valid owner may append results. Lease expiry is not permission to resend an external call.
5. **Attempt before call.** The engine persists a unique attempt ID/state before calling a provider. A timeout/connection loss after call start becomes `UNKNOWN`; no blind retry. Reconcile/inquire or use provider-proven idempotency before any retry or re-route. An automatic provider failover is forbidden.
6. **Separate lanes.** Urgent OTP/inquiry/financial work has a guaranteed share/lane that does not wait behind scheduled bulk or low-priority exports/archives/imports. Normal campaigns are ordered within approved groups; do not start the next batch in a group until an ordering conflict is resolved and sequential start is proven. `SKIP LOCKED` alone does not guarantee ordering.
7. **Event envelope.** Versioned events carry at least `id`, `schema_version`, `type`, `account_id` (ADR-0004), `correlation_id`, and `created_at`, plus an allowlisted minimal payload. Include recipient/event ID, idempotency key, and attempt/fencing tokens where required. Use JSON with UTC timestamps and exact integer/decimal-string rates; no PHP object serialization, secrets, or extra private data.
8. **Provider adapters and callbacks.** Each provider has a coded/tested adapter with capability discovery, send/batch (if supported), poll/receive, DLR, and health checks that do not send. Webhooks are verified, replay-protected, and idempotent. Unknown provider codes go to manual review/quarantine; no numeric defaults are invented.
9. **Future engine migration.** One active engine per shard/partition; fencing invalidates the previous generation; drain/quarantine `UNKNOWN` before cutover; shadow mode performs no real send; canary only with authorization; compatible rollback; never PHP and Rust sending the same message simultaneously. A non-PHP fixture consumer proves the contract is independent of PHP internals.

## API and integration boundaries

- **Client boundary:** customers and admins use the web app (and later PWA/Windows/Android clients) against Laravel APIs. UI never accesses PostgreSQL, Redis, provider credentials, or engine internal tables. Authorization and privacy projection happen server-side before serialization.
- **Internal engine boundary:** Laravel and the SMS engine exchange versioned durable messages and minimal events as above. The Laravel Queue wire format is internal to PHP jobs, not the cross-language contract.
- **Provider boundary:** provider APIs use HTTPS allowlists/SSRF controls, separate sandbox/live configuration where available, tested capabilities/limits, credential re-auth/masking, and no customer-visible provider metadata. Exact provider HTTP/SMPP contract and numeric DLR mapping are D6/G-06 open items.
- **Inbound webhook/callback boundary:** source-authenticated, replay-protected, schema-validated, idempotent; payloads may be stored as minimal safe provider evidence, not exposed to customers. Inbound messages become inbox records according to historical assignment/ACL.
- **Customer API:** one active key per customer, max one-year validity, no special IP allowlist requirement, general security/capacity limits still apply. Pattern mode is default; free-text mode requires explicit permission and obeys the same campaign/pricing/approval/limits. Public documentation covers public capabilities; authenticated features require login.
- **External payment/bank integrations:** no live integration or real payment is authorized now. Card-to-card is manual/synthetic-test flow with private receipts and admin verification. External provider enablement requires separate authorization.
- **Reporting/export boundary:** all list/report queries are server-side scoped, filtered, sorted, and paginated (cursor where appropriate). The same authorized filter/scope produces consistent counts, summary cards, rows, and export. Exports run as private background jobs with authorization rechecked on generation, publication, and each download; links expire/revoke; files prevent formula injection. Inbox exports are Excel-only.
- **API governance:** proposed/legacy reconstructed endpoints are not approved. D6 must resolve operation-level contracts before commercial implementation. Version schemas; validate requests/responses; test negative authorization; use idempotency keys on sensitive writes; return non-leaking errors and correlation IDs.

## Migration and historical data

- No database currently exists for V5 and no legacy data is being migrated in this baseline. If legacy data migration is later approved, first produce a source-to-target field mapping, ownership/retention decision, and cutover/reconciliation plan; never connect to the old host or delete legacy data without authorization.
- Expand/contract migrations keep old and new code compatible during rollout. Avoid destructive changes until the old version is drained. Rollback restores the prior image; automatic DB downgrade is forbidden. Backups are taken before release and restore is tested off-VPS.
- Old Django/DRF runtime artifacts, 159 reconstructed operations, 110 historical ADRs, old ERD, and link graphs are historical only (see [historical and superseded material](../08-analysis/historical-and-superseded-material.md)); none is a migration shortcut or acceptance evidence.

## Open data and integration items

- G-02 D6 commercial contract and approve each operation/provider interface (`release-ready=false`).
- G-06 provider capability/rate/timeout/idempotency/status mapping and GRPC/HTTP/inbound method.
- G-08 `tenant_id` and account/admin scope semantics after organization removal.
- G-09 shared contact-profile fields, notebook membership, custom fields, import conflicts.
- G-10 legal/accounting/tax/invoice/KYC retention.
- G-11 retention/logging/session/rate/upload/dispatch parameters.
- G-13 encryption/key management/backup/DR evidence.

## Consolidated Security and Privacy Architecture

<a id="consolidated-security-and-privacy"></a>

Retained requirements; all original authority boundaries remain unchanged.  [Original version before consolidation](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/02-architecture/security-and-privacy.md).

### Purpose and scope

This document describes the target trust boundaries, data classification, privacy architecture, and test-data constraints for ZeeNet V5. It complements [security and access requirements](../01-requirements/business-requirements.md#consolidated-security-and-access-requirements) (obligations) and [data and integration](data-and-integration.md) (data ownership). It is a design baseline; P0-04 provides only the minimal Compose network, resource-limit, and file-secret baseline under `infra/`, while application security controls, production hardening, and the rest of this design remain unimplemented and unverified until their later gates.

**Primary source:** `owner-decisions/docs_addendum/Capacity_FA.md` (privacy/test constraints, stop conditions, and recovery boundaries). Related controls are refined in the security requirements and V5 architecture documents.

### Trust boundaries and zones

| Zone | Components | Trust and exposure |
|---|---|---|
| Public edge | Browser/PWA/mobile clients, Nginx ingress, TLS endpoint | Untrusted input; only HTTP(S) ingress exposed; valid TLS required |
| Application zone | Laravel `app`, Horizon/worker, scheduler, internal APIs | Authenticated/authorized business logic; private network only; no direct public DB/Redis access |
| Engine zone | SMS worker/processors and provider adapters | Private network; holds provider runtime secrets; communicates with provider via approved HTTPS/SMPP destinations; shares only versioned, minimal durable protocol with Laravel |
| Data zone | PostgreSQL, Redis, volumes, backups | Private network; PostgreSQL authoritative; encrypted off-VPS backups; no public port; Redis never sole truth |
| External zone | SMS providers, customer API callers, monitoring channels | Treated as untrusted; verified webhooks, allowlisted egress, minimal payloads, no customer/provider credentials leakage |
| Engineering zone | Git repositories, CI runners, local Docker, Graphify/tooling, load generators | Repository public currently but refined-only (ADR-0003); no real data/secrets; least-privilege runner/VPS access; local-only AI/graph processing |

Trust boundary rules:

- Only Nginx is reachable from outside. PostgreSQL, Redis, workers, scheduler, and engine internals have no public ports.
- Requests crossing from public edge to application are authenticated and authorized server-side; the UI is never a trust anchor.
- Laravel represents the financial/commercial authority; the engine represents provider execution authority. Neither may bypass the other's ownership through direct writes. The future Rust engine must be able to consume the contract without PHP, without direct ledger access.
- Secrets and provider credentials never cross into the public browser/client zone or appear in events/logs. Customer-facing projections exclude provider identity and internal cost.
- Local development/test networks are separate per member and never shared/committed. Local Docker is the development environment through the final stage; staging is a controlled shared environment on a VPS at the deferred pre-official-release stage; production is isolated and separately authorized. Second-device testing is suspended until the next developer joins and does not block local development or `P0-LDG-01`.

### Data classification and handling

| Class | Examples | Storage/transport | Access and display | Logging/export/test |
|---|---|---|---|---|
| Public | Refined docs, public API documentation, approved UI strings | Git/edge cache | Anyone | Public-safe only; no raw private quotes or commercial values |
| Internal | Non-sensitive config, aggregate metrics, schema docs | Private app/DB/ops | Authenticated staff per permission | Logs/export only after redaction/approval |
| Confidential | Contact/recipient numbers, message text, campaign snapshots, inbox messages, KYC/profile data, wallet/ledger/payment records, receipts, custom fields, reports, audit trails | Encrypted in transit/at rest; private files outside web root | Owner or authorized admin with least privilege; field-level server projection | No PII/secrets in logs; private exports only; synthetic data in tests; raw UI screenshots local-only |
| Restricted | Provider credentials/API keys, webhook/signing secrets, purchase cost/margin, raw private archive, security tokens, backups | Secret store/encrypted secret handling outside Git; restricted backups | Need-to-know; super-admin permission for cost/margin; credentials re-auth/dual approval where required | Never in Git, logs, prompts, external tools, events, exports, or public docs |

Additional rules:

- Provider identity/account/metadata/purchase cost/margin is **operator-secret**. Customers and unauthorized admins must not infer it from UI, API, filters, errors, cached responses, options, notifications, reports, exports, or nested fields. Server-side serialization uses explicit allowlists, not blacklist hiding.
- Full recipient numbers are available only to the owning customer with the required permission and to authorized system admins; masked values appear in public approval/trace queues. Audit access to full numbers.
- KYC/payment files are private, validated (type/size/content), served through authorized endpoints or scoped short-lived access, and never publicly indexed. Receipts/invoices belong only to the owning customer and authorized admins.
- Raw UI screenshots (six required PNGs and additional state folders) stay in ignored local paths (`.zeenet/local/ui/`). Only sanitized reports/digests may be shared. Raw images never enter Git, host, or external messages.
- Raw private archive sources remain archive-only outside Git. Public docs cite archive-relative paths and hashes, never raw contents or commercial values.

### Privacy-by-design controls

1. **Minimization:** collect/retain only data needed for identity, contact delivery, finance, audit, and legal obligations. Do not copy KYC/contact data into provider-side customer/address-book features or unrelated analytics.
2. **Purpose limitation:** data collected for KYC, delivery, finance, or inbox is used only for those approved operations. Exports/reports expose only the fields needed by the permitted role.
3. **Scope enforcement:** every query, file, export, report, filter option, dashboard card, event, cache entry, and notification is bound to account/tenant scope and permissions. Account/tenant scope after removal of legacy organization/subuser models must be defined before schema/API finalization (G-08).
4. **Recipient ownership:** inbound messages belong to the line holder/ACL effective for the assignment period. Multiple line holders do not automatically see all inbox contents. Ambiguous late messages go to an admin quarantine/review queue, not a new customer inbox.
5. **Privacy projection before serialization:** APIs return role-specific DTOs; hidden provider/recipient/financial fields are absent from responses, counts, search/sort options, error details, and exports when unauthorized. Frontend hiding is not a control.
6. **Retention and deletion:** soft delete/admin restore preserves referential/audit integrity. Permanent financial/ledger/audit records are never purged with ordinary cleanup. Covered non-financial items may be archived after six months only with encrypted archive receipt verification. Exact retention and KYC deletion/legal-hold rules await legal/security approval (G-10, G-11).
7. **Data subject/legal compliance:** no compliance claim is made. Privacy notice/terms acceptance versioning, lawful basis, data-subject process, breach notification, and cross-border constraints require owner/legal approval before commercial launch.

### Secrets and credential architecture

- `.env`, API keys, passwords, tokens, private keys, database dumps, backups, local volumes, and logs are excluded by `.gitignore` and scans. Public repository contents are limited to refined public-safe material.
- Provider credentials are encrypted at rest in the approved secret store/handling mechanism, masked on display, never fully re-displayed after save, and excluded from logs/reports/events/exports. Adding/replacing/revoking credentials requires re-authentication; API key/endpoint changes require additional senior-admin confirmation (retained RC11 `05` rules).
- Rotation/revocation: provider credentials, customer API keys, webhook secrets, session tokens, and CI/VPS credentials support rotation and revocation. One active customer API key per customer, max one-year validity; revoked/expired keys are rejected. Provider connection tests occur before activation; real test SMS needs explicit authorization.
- CI/VPS use least-privilege identities, personal keys/MFA, deploy permissions separated from author permissions, minimal runner access, and no dev tools/secrets on VPS runtime. Images are built from locked dependencies and digests; secrets injected only at runtime.
- Key management, encryption algorithms, rotation periods, and hardware/software KMS choices are open (G-13) and require security/architecture approval before production.

### Application and API privacy controls

- **Deny-by-default authorization:** API/DB/query/file/export scopes; tests must include direct-object-reference attempts across accounts, stale roles, revoked links, and nested/filter/search leakage.
- **Replay/duplicate protection:** webhook signatures/timestamps, idempotency keys, inbox dedupe, unique economic-effect IDs, attempt dedupe, and unknown quarantine. A duplicate, late, or out-of-order delivery event must never duplicate an SMS, debit, refund, or notification effect.
- **No provider failover/leak:** engine routes are explicit; failure pauses the route and probes without sending; no automatic failover. Provider names/accounts/routing/cost remain masked/excluded from customer surfaces.
- **Safe content/files:** message text rendered plain; upload validation/scanning and non-executable storage; spreadsheet formula injection controlled; API errors/correlation IDs do not echo secrets, stack traces, or unauthorized data.
- **Session/token security:** secure cookies, CSRF where cookie sessions are used, HttpOnly/SameSite attributes, session rotation/logout invalidation, bounded inactivity, and role-change/token revocation. Exact lifetimes remain open (G-11).
- **Rate limiting/abuse protection:** login/OTP/payment/campaign/API/export/upload endpoints have limits; urgent OTP/financial lanes get guaranteed capacity; saturation before financial reservation/debit returns controlled 503 with Retry-After where possible; public rate limit returns 429. Limits are tuned from measured capacity.

### Capacity, AI, and testing privacy

- **Synthetic data only:** until separate written authorization, all P0-P10 tests use synthetic accounts, numbers, messages, documents, receipts, payments, and provider adapters. No real customer/recipient/KYC/payment data or real sends.
- **Test isolation:** local Docker volumes are per member and never auto-synced/committed; shared test data exists only on staging VPS with access controls; production is never connected to tests. Load-test artifacts and metrics are in separate profiles.
- **Local AI/Graphify privacy:** Graphify and any AI tools run on the development machine, never on the VPS. Input is limited to reviewed source copies/public guides with real data, secrets, env/logs/KYC/backups/user data stripped. Output/cache/log remain local; no external model transfer is permitted for Graphify evidence. GF-03 requires evidence that sensitive data was stripped from input/output/cache/log and no external transfer occurred. Raw files are not sent to external tools/issues/screenshots.
- **Raw screenshots local:** required UI evidence PNGs stay local/ignored; only sanitized digests/reports are shareable. No fake/generated screenshots or similarity numbers.
- **Stop conditions as privacy/safety controls:** stop capacity/fault tests on first cross-account/tenant data leak, duplicate financial effect, lost accepted work, budget overrun, or rejected hard limit; record cause and corrective version before resuming. After DB recovery, stop egress, invalidate prior processor generations, reconcile, and quarantine unknowns before resuming sends.

### Monitoring, audit, and incident handling

- Audit sensitive actions with actor, timestamp, reason, target, version, and safe before/after values; never secrets. Audit records are append-only and access-controlled.
- Monitor provider/account health, auth/credit errors, queue lag, unknown/quarantine growth, delivery/financial mismatches, failed logins/OTP abuse, export/download anomalies, backup failures, and resource thresholds. Alerts avoid confidential content.
- Incident response: pause affected routes/accounts, preserve evidence, stop egress on suspected DB corruption/recovery, quarantine ambiguous items, notify owner/security role per approved procedure, reconcile ledger/outbox, and record corrective version. Exact incident roles/notification timelines are open (G-13).
- Internal and external monitoring are independent; optional external services are configured by authorized admins and must not leak private data or become a single point of failure.
- Backups are encrypted off-VPS, restore-tested, and access-controlled. Redis is not a backup source for financial truth. Proposed RPO/RTO are unapproved planning inputs (5 minutes data / 2 hours technical recovery); see [capacity and performance](../06-operations/capacity-and-performance.md).

### Threat-to-architecture controls

| Risk | Architectural control | Open evidence |
|---|---|---|
| Cross-account/tenant leak | Scope in API/DB/files/exports, per-role projections, negative tests, non-enumerable IDs | G-08 scope definition; P2/P3/P5/P7/P10 tests |
| Provider/cost disclosure | Separate internal provider domain, explicit DTOs, server-side field allowlists, super-admin cost permission | P4-07, P10 negative tests |
| Secret exposure | Runtime injection, no Git/secrets, masking, re-auth, scans, minimal runner/VPS access | P0-09, G-13 |
| Duplicate financial/send effect | PostgreSQL outbox/ledger/idempotency, attempt/lease/fencing, DLR dedupe, unknown quarantine | P2/P5/P6/P10 fault/contract tests |
| Race/failover risk | Explicit route changes, no auto failover, ordering rules, no blind retry | Engine contract tests, LB-A01..A06 |
| SSRF/webhook abuse | HTTPS allowlist, private-network egress restrictions, signature/replay controls | G-06 contract tests |
| Data loss | Encrypted off-VPS backup, tested restore, durable PostgreSQL, Redis non-authoritative | G-13, P10-06/07 |
| Tool/AI data leak | Local sanitized Graphify inputs/outputs, raw screenshots local-only, synthetic data | GF-03, P0-09, UI-BASE-01 |
| Compliance failure | Legal/accounting/privacy review before commercial launch | G-10, G-13 |

### Open items and non-claims

Open architecture/security/privacy items: G-02 (D6), G-06 (provider contract/mapping), G-08 (tenant/scope), G-10 (legal/accounting/privacy), G-11 (parameters/retention), G-13 (encryption, KMS, backup/recovery, incident response). No security certification, privacy compliance, penetration-test pass, or acceptance claim is made by this baseline.
