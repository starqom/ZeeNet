# Security and Access Requirements

## Purpose and sources

This document defines the security, identity, authorization, privacy, and abuse-control obligations for ZeeNet V5. Implementation architecture is described in [security and privacy architecture](../02-architecture/security-and-privacy.md); this page states what must be true and what evidence is required. Nothing here is implemented in the P0-01 baseline.

**Primary sources:** `owner-decisions/DECISIONS_FA_0.1.6.2.md`, `rc11-final/01_ZeeNet_Infrastructure_and_VibeCoding_FA.md`, `rc11-final/04_ZeeNet_Domain1_Accounts_Organizations_Contacts_Recipients_FA.md`, `rc11-final/05_ZeeNet_Domain2_Providers_Lines_Tariffs_Pricing_FA.md`, `rc11-final/07_ZeeNet_Domain4_Wallet_Refunds_Payments_FA.md`.

## Security principles

- **Deny by default, allow explicitly.** Every route, API operation, background job, file download, export, report, setting, and event consumer checks authentication, permission, and account/scope ownership on the server. Hidden UI or filtered dropdowns are not authorization.
- **Least privilege and separation of duties.** Admin permissions are independent grants (for example: view provider, create account, change settings, manage credentials, verify payment, approve campaign, correct delivery/wallet, view sensitive reports). High-risk actions require additional controls such as re-authentication, second approval, or audit.
- **Defense in depth.** Enforce scope and permission in the API/application layer, in query constraints, in file/export delivery, and in the database where appropriate. Never rely on a single client-side or middleware check.
- **Fail closed.** Missing provider mapping, unknown delivery status, ambiguous financial operation, unrecognized webhook, missing credential, unavailable Redis/DB, or failed backup verification must not silently grant access, resend, settle, refund, or disclose data.
- **Synthetic data only until authorized.** Real identity documents, customer/recipient data, payment receipts, real numbers, real provider credentials, and live sends are forbidden in development and tests until a separate written authorization.

## Identity and authentication

- Customer registration follows the owner flow: mobile number plus OTP, entry to the free panel, mandatory profile completion, private document upload, and administrative review. Mandatory fields are first name, family name, mobile, national ID, birth-certificate number, address, and birth date; business license and undertaking are optional.
- Mobile/OTP verification is separate from full identity verification. Operations that require full identity/document approval must check that state server-side, not just the mobile-verified flag.
- OTP and one-time codes must be unpredictable, short-lived, single-use, rate-limited per number/session/source, invalidated after use or expiry, and never returned in logs, URLs outside controlled flows, or error messages. Retained RC11 rules require expiry/reuse/attempt-limit tests (P3-02).
- Account lifecycle: no hard delete; primary mobile is immutable under retained RC11 rules; national ID uniqueness persists even against disabled accounts; administrative disable/restore is audited. Soft delete/restore of operational records is distinct from identity status.
- Administrative login requires strong authentication, including MFA/2FA and personal credentials/keys where required by `EXEC-02` and P0-05. Sensitive credential changes (provider API key or endpoint) require fresh re-authentication and, where specified, senior-admin confirmation. Repository/team access requirements are defined separately in the [repository access policy](../00-governance/repository-access-policy.md).
- Session handling: session fixation/rotation on login, secure cookie attributes, CSRF protection for cookie-based sessions, logout invalidation, role-change/session revocation, and bounded inactivity/timeout policy. Exact inactivity durations remain open (G-11).
- Password/token storage uses modern one-way hashing or encryption as appropriate; secrets are never stored in source, logs, receipts, or public docs.

## Authorization model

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

## Sensitive data and confidentiality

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

## Web, API, and integration security

- All external traffic uses valid TLS. Only the ingress (Nginx) is public; PostgreSQL, Redis, internal workers, and the SMS engine are not exposed publicly.
- Input validation is performed server-side for type, length, format, range, business invariants, and allowed state transitions. Use parameterized queries/ORM protections; no string-built SQL. Output encoding and CSP/security headers must prevent script injection; message content is displayed as plain text, never active HTML.
- CSRF protection is mandatory wherever cookie-based sessions are used. Token-based APIs are used only where justified by the threat model; tokens have bounded lifetime, revocation, and scope. CORS is deny-by-default outside the configured application origin.
- Rate limiting and abuse controls apply to login, OTP, registration, password reset, payment requests, campaign submission, API requests, exports, file uploads, provider tests, and inbound webhooks. Customer API keys are one active key per customer, valid at most one year, with no special IP allowlist requirement; general capacity and security limits still apply.
- Webhooks/callbacks require source authentication (signature or official method), timestamp/replay protection, idempotent processing, schema validation, and strict separation from customer-authenticated endpoints. Unknown/duplicate/out-of-order callbacks are recorded without duplicate side effects.
- Provider API endpoints and any outbound URL are restricted to approved HTTPS destinations using allowlists and SSRF protections (no arbitrary URL fetching, no internal metadata/localhost access). Provider connection tests occur before activation; real test SMS requires explicit admin request and budget/authorization.
- File uploads: validate extension/MIME/content, enforce size limits, store outside web root, randomize storage names, reject executable/active content, scan where supported, and never execute spreadsheet formulas. Exports must prevent CSV/Excel formula injection and preserve data precision (rial/date/leading zeros).
- Export/report access: authorization is checked when generating, publishing, and every time a file is downloaded. Revoking a role or link immediately prevents access. Large exports run through bounded background jobs; links are private, expiring, and non-enumerable. Inbox exports are Excel-only.
- No database or Redis port is published publicly in Compose. Provider and internal service credentials are injected through runtime secrets/env, never baked into images or committed. Images use minimal runtime dependencies without development tools.

## Infrastructure, supply chain, and deployment security

- **Repository visibility:** the repository is currently public by owner decision, with refined public-safe material only. It must become private before P4 under `EXEC-02`. Raw private sources, exact commercial values, secrets, real customer data, private screenshots, backups, and local volumes must never be committed while public.
- **Secret management:** `.env` files, credentials, private keys, tokens, database dumps, local Docker volumes, and generated logs/artifacts are ignored by `.gitignore`. Secret scanning, mock-secret negative tests, and checks rejecting unsafe builds are required (P0-09). Real secrets live outside Git with rotation and least privilege.
- **Access to GitHub/CI/VPS:** least privilege, MFA/personal keys, no shared author accounts, deploy permission separate from author permission, minimal runner access, no long-lived credentials in public repos, and branch protection/fast-forward-only workflow as defined by V5 governance. The five-developer repository access model, view-only outside-shift rule, and server-side enforcement targets are in the [repository access policy](../00-governance/repository-access-policy.md); operational writer-lease commands are in the [writer-lease workflow](../06-operations/writer-lease-workflow.md).
- **CI/CD:** build/test/scan from a fixed commit with locks; produce immutable image/asset digests and SHA; deploy staging only after test receipt and release authorization; never copy development dependencies, secrets, or agent tools to VPS. Production release is manual and separately authorized (P11).
- **Dependencies and images:** lock Composer, npm/pnpm, and container dependencies; scan them; pin exact versions/digests; explicitly exclude banned `vite 7.1.11`, `vite 7.3.7`, and `axios 1.12.2` (direct and transitive) and other security-blocked versions. No unreviewed auto-install scripts.
- **Database and backup security:** PostgreSQL and Redis bind only to the private network; backups are encrypted off-VPS; restore is tested; Redis is never the sole source of financial/queue truth. Database migrations are expand/contract with no automatic destructive rollback.
- **Secrets in prompts/tools:** no real secrets or private data may be sent to Graphify, external models, issue trackers, screenshots, or logs. Graphify input/output/cache is local and sanitized (GF-03).

## Privacy and retention requirements

- Collect only data needed for the approved flow. KYC, contact, payment, message, delivery, and audit data have separate purposes and access scopes; do not reuse KYC data for marketing or provider address books.
- Recipient and message data are visible only within authorized campaign/line scope; no provider-side customer/contact database is used. Inbound ownership follows the line's assignment history and ACL; ambiguous late messages go to an admin review queue.
- Raw screenshots for UI evidence are stored only in ignored local directories (`.zeenet/local/ui/`) and are never committed, sent externally, or included in public docs. Only sanitized review reports may be shared.
- Retention/archival rules must be approved before production: six-month archive of covered items with encrypted local archive and receipt verification, permanent financial/open records, backup retention, log retention, and legal/KYC retention. No cleanup may run without verifying the archive copy. Exact durations are open (G-11, G-13).
- Data-subject/legal obligations, encryption/key management standards, and incident-notification duties need legal/security approval before commercial launch; this baseline makes no compliance claim (G-10, G-13).

## Threat-to-control checklist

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

## Open security decisions and non-claims

- Open: G-02 D6/interfaces, G-06 provider mapping/contracts, G-08 tenant/admin scope, G-10 legal/accounting/privacy, G-11 security parameters, G-13 backup/key-management/evidence, G-15 private-before-P4, G-16 independent review.
- This baseline contains no product security implementation or product test result. P0-05's local writer-lease fixture and read-only GitHub state snapshot are governance/tooling evidence only; the P0-05 row remains pending without real second-member viewer or unauthorized-push rejection evidence. Second-device/Phase B evidence is suspended/deferred by the owner's 2026-12-19 sequencing decision ([ADR-0002](../02-architecture/adr-0002-local-docker-development-first.md)) and does not block local development or `P0-LDG-01`; `P0-LDG-01` was accepted 2026-12-19 and P1 entered local Docker scope with all 14 P1 rows pending and no receipts at entry; P1-01 was accepted 2026-12-20 for bounded local capacity measurement only after independent review, leaving 13 P1 rows pending. No statement here should be reported as a passed product security control, compliance certification, or plan-row acceptance evidence.
