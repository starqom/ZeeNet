# Security and Privacy Architecture

## Purpose and scope

This document describes the target trust boundaries, data classification, privacy architecture, and test-data constraints for ZeeNet V5. It complements [security and access requirements](../01-requirements/security-and-access-requirements.md) (obligations) and [data and integration](data-and-integration.md) (data ownership). It is a design baseline; P0-04 provides only the minimal Compose network, resource-limit, and file-secret baseline under `infra/`, while application security controls, production hardening, and the rest of this design remain unimplemented and unverified until their later gates.

**Primary source:** `owner-decisions/docs_addendum/Capacity_FA.md` (privacy/test constraints, stop conditions, and recovery boundaries). Related controls are refined in the security requirements and V5 architecture documents.

## Trust boundaries and zones

| Zone | Components | Trust and exposure |
|---|---|---|
| Public edge | Browser/PWA/mobile clients, Nginx ingress, TLS endpoint | Untrusted input; only HTTP(S) ingress exposed; valid TLS required |
| Application zone | Laravel `app`, Horizon/worker, scheduler, internal APIs | Authenticated/authorized business logic; private network only; no direct public DB/Redis access |
| Engine zone | SMS worker/processors and provider adapters | Private network; holds provider runtime secrets; communicates with provider via approved HTTPS/SMPP destinations; shares only versioned, minimal durable protocol with Laravel |
| Data zone | PostgreSQL, Redis, volumes, backups | Private network; PostgreSQL authoritative; encrypted off-VPS backups; no public port; Redis never sole truth |
| External zone | SMS providers, customer API callers, monitoring channels | Treated as untrusted; verified webhooks, allowlisted egress, minimal payloads, no customer/provider credentials leakage |
| Engineering zone | Git repositories, CI runners, local Docker, Graphify/tooling, load generators | Repository public currently but refined-only (private before P4); no real data/secrets; least-privilege runner/VPS access; local-only AI/graph processing |

Trust boundary rules:

- Only Nginx is reachable from outside. PostgreSQL, Redis, workers, scheduler, and engine internals have no public ports.
- Requests crossing from public edge to application are authenticated and authorized server-side; the UI is never a trust anchor.
- Laravel represents the financial/commercial authority; the engine represents provider execution authority. Neither may bypass the other's ownership through direct writes. The future Rust engine must be able to consume the contract without PHP, without direct ledger access.
- Secrets and provider credentials never cross into the public browser/client zone or appear in events/logs. Customer-facing projections exclude provider identity and internal cost.
- Local development/test networks are separate per member and never shared/committed. Local Docker is the development environment through the final stage; staging is a controlled shared environment on a VPS at the deferred pre-official-release stage; production is isolated and separately authorized. Second-device testing is suspended until the next developer joins and does not block local development or `P0-LDG-01`.

## Data classification and handling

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

## Privacy-by-design controls

1. **Minimization:** collect/retain only data needed for identity, contact delivery, finance, audit, and legal obligations. Do not copy KYC/contact data into provider-side customer/address-book features or unrelated analytics.
2. **Purpose limitation:** data collected for KYC, delivery, finance, or inbox is used only for those approved operations. Exports/reports expose only the fields needed by the permitted role.
3. **Scope enforcement:** every query, file, export, report, filter option, dashboard card, event, cache entry, and notification is bound to account/tenant scope and permissions. Account/tenant scope after removal of legacy organization/subuser models must be defined before schema/API finalization (G-08).
4. **Recipient ownership:** inbound messages belong to the line holder/ACL effective for the assignment period. Multiple line holders do not automatically see all inbox contents. Ambiguous late messages go to an admin quarantine/review queue, not a new customer inbox.
5. **Privacy projection before serialization:** APIs return role-specific DTOs; hidden provider/recipient/financial fields are absent from responses, counts, search/sort options, error details, and exports when unauthorized. Frontend hiding is not a control.
6. **Retention and deletion:** soft delete/admin restore preserves referential/audit integrity. Permanent financial/ledger/audit records are never purged with ordinary cleanup. Covered non-financial items may be archived after six months only with encrypted archive receipt verification. Exact retention and KYC deletion/legal-hold rules await legal/security approval (G-10, G-11).
7. **Data subject/legal compliance:** no compliance claim is made. Privacy notice/terms acceptance versioning, lawful basis, data-subject process, breach notification, and cross-border constraints require owner/legal approval before commercial launch.

## Secrets and credential architecture

- `.env`, API keys, passwords, tokens, private keys, database dumps, backups, local volumes, and logs are excluded by `.gitignore` and scans. Public repository contents are limited to refined public-safe material.
- Provider credentials are encrypted at rest in the approved secret store/handling mechanism, masked on display, never fully re-displayed after save, and excluded from logs/reports/events/exports. Adding/replacing/revoking credentials requires re-authentication; API key/endpoint changes require additional senior-admin confirmation (retained RC11 `05` rules).
- Rotation/revocation: provider credentials, customer API keys, webhook secrets, session tokens, and CI/VPS credentials support rotation and revocation. One active customer API key per customer, max one-year validity; revoked/expired keys are rejected. Provider connection tests occur before activation; real test SMS needs explicit authorization.
- CI/VPS use least-privilege identities, personal keys/MFA, deploy permissions separated from author permissions, minimal runner access, and no dev tools/secrets on VPS runtime. Images are built from locked dependencies and digests; secrets injected only at runtime.
- Key management, encryption algorithms, rotation periods, and hardware/software KMS choices are open (G-13) and require security/architecture approval before production.

## Application and API privacy controls

- **Deny-by-default authorization:** API/DB/query/file/export scopes; tests must include direct-object-reference attempts across accounts, stale roles, revoked links, and nested/filter/search leakage.
- **Replay/duplicate protection:** webhook signatures/timestamps, idempotency keys, inbox dedupe, unique economic-effect IDs, attempt dedupe, and unknown quarantine. A duplicate, late, or out-of-order delivery event must never duplicate an SMS, debit, refund, or notification effect.
- **No provider failover/leak:** engine routes are explicit; failure pauses the route and probes without sending; no automatic failover. Provider names/accounts/routing/cost remain masked/excluded from customer surfaces.
- **Safe content/files:** message text rendered plain; upload validation/scanning and non-executable storage; spreadsheet formula injection controlled; API errors/correlation IDs do not echo secrets, stack traces, or unauthorized data.
- **Session/token security:** secure cookies, CSRF where cookie sessions are used, HttpOnly/SameSite attributes, session rotation/logout invalidation, bounded inactivity, and role-change/token revocation. Exact lifetimes remain open (G-11).
- **Rate limiting/abuse protection:** login/OTP/payment/campaign/API/export/upload endpoints have limits; urgent OTP/financial lanes get guaranteed capacity; saturation before financial reservation/debit returns controlled 503 with Retry-After where possible; public rate limit returns 429. Limits are tuned from measured capacity.

## Capacity, AI, and testing privacy

- **Synthetic data only:** until separate written authorization, all P0-P10 tests use synthetic accounts, numbers, messages, documents, receipts, payments, and provider adapters. No real customer/recipient/KYC/payment data or real sends.
- **Test isolation:** local Docker volumes are per member and never auto-synced/committed; shared test data exists only on staging VPS with access controls; production is never connected to tests. Load-test artifacts and metrics are in separate profiles.
- **Local AI/Graphify privacy:** Graphify and any AI tools run on the development machine, never on the VPS. Input is limited to reviewed source copies/public guides with real data, secrets, env/logs/KYC/backups/user data stripped. Output/cache/log remain local; no external model transfer is permitted for Graphify evidence. GF-03 requires evidence that sensitive data was stripped from input/output/cache/log and no external transfer occurred. Raw files are not sent to external tools/issues/screenshots.
- **Raw screenshots local:** required UI evidence PNGs stay local/ignored; only sanitized digests/reports are shareable. No fake/generated screenshots or similarity numbers.
- **Stop conditions as privacy/safety controls:** stop capacity/fault tests on first cross-account/tenant data leak, duplicate financial effect, lost accepted work, budget overrun, or rejected hard limit; record cause and corrective version before resuming. After DB recovery, stop egress, invalidate prior processor generations, reconcile, and quarantine unknowns before resuming sends.

## Monitoring, audit, and incident handling

- Audit sensitive actions with actor, timestamp, reason, target, version, and safe before/after values; never secrets. Audit records are append-only and access-controlled.
- Monitor provider/account health, auth/credit errors, queue lag, unknown/quarantine growth, delivery/financial mismatches, failed logins/OTP abuse, export/download anomalies, backup failures, and resource thresholds. Alerts avoid confidential content.
- Incident response: pause affected routes/accounts, preserve evidence, stop egress on suspected DB corruption/recovery, quarantine ambiguous items, notify owner/security role per approved procedure, reconcile ledger/outbox, and record corrective version. Exact incident roles/notification timelines are open (G-13).
- Internal and external monitoring are independent; optional external services are configured by authorized admins and must not leak private data or become a single point of failure.
- Backups are encrypted off-VPS, restore-tested, and access-controlled. Redis is not a backup source for financial truth. Proposed RPO/RTO are unapproved planning inputs (5 minutes data / 2 hours technical recovery); see [capacity and performance](../06-operations/capacity-and-performance.md).

## Threat-to-architecture controls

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

## Open items and non-claims

Open architecture/security/privacy items: G-02 (D6), G-06 (provider contract/mapping), G-08 (tenant/scope), G-10 (legal/accounting/privacy), G-11 (parameters/retention), G-13 (encryption, KMS, backup/recovery, incident response), G-15 (private-before-P4). No security certification, privacy compliance, penetration-test pass, or acceptance claim is made by this baseline.
