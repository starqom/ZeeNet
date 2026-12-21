# Inbox and Monitoring

## Purpose and sources

This document covers inbound message ownership and inbox behavior, private patterns, customer API access, operational monitoring/alerting, reports/exports, versioned settings, and archive handling. Delivery/polling core rules are in [campaign and messaging rules](campaign-and-messaging-rules.md); engine internals are in [SMS engine contract](sms-engine-contract.md).

**Primary sources:** `rc11-final/02_ZeeNet_Modules_and_Product_FA.md`, `rc11-final/03_ZeeNet_SMS_Engine_and_Monitoring_Core_FA.md`, `rc11-final/08_ZeeNet_Domain5_Integration_Operations_Product_FA.md`. These RC11 sources contain retained operational rules plus superseded organization/Django details; current owner decisions and V5 govern.

## Inbound messages and inbox ACL

- ZeeNet stores inbound messages in its internal PostgreSQL database. Provider-side address-book/customer features are not used as ZeeNet's inbox source of truth.
- **Ingestion:** inbound messages are obtained by configurable periodic polling (default 1 minute) and/or provider webhook/callback where officially supported and verified. Receipt is free to customers. Duplicate provider messages must not create duplicate inbox rows; late messages are recorded with provider timestamps and ingest metadata.
- **Ownership:** a message belongs to the customer/line holder whose assignment and `can_receive`/inbox ACL were effective for the relevant period. Multiple holders of a line do not automatically see the entire inbox; `can_send`, `can_receive`, `can_share`, and inbox ACL are independent. Line revocation/reassignment stops future access except where historical assignment/ACL legitimately applies.
- **Ambiguous/late/unknown ownership:** goes to an admin review/quarantine queue, not an arbitrary new customer inbox. Admins resolve ownership with audit and a recorded reason.
- **Customer inbox UI:** list, unread/read state, unread counter, blocked messages, add-sender-to-contacts, soft delete, and authorized restore. Messages whose sender is blocked remain hidden without notification to the customer unless the applicable rule/consent permits; admin restore requires permission. Notifications include in-panel unread counter and optional push/other channels per settings; no push is claimed before implementation (P8/P9).
- **Reply:** customer reply from inbox passes through the ordinary pricing, recipient/credit, campaign/queue, and approval path. It is not a bypass for sending rules; inbox reply is not automatically free or unrestricted. Reply content/sender is recorded with links to the resulting campaign/revision.
- **Privacy/visibility:** inbox content is confidential; search/filter/export is scoped and permission-checked. Inbox exports are **Excel-only** per retained operational rule. Attachments (if ever supported) would require separate approval/security design; current sources do not authorize arbitrary inbound attachments.
- **Retention/archive:** soft-deleted/old inbox items remain recoverable per retention policy. Covered items may be moved to a verified encrypted archive after six months; items under dispute/open review are retained. Cleanup is forbidden until archive receipt is verified and permissions/audit preserved.

## Private patterns

- **Private-only:** every pattern belongs to its customer; there is no public pattern catalog. Another customer must not view, use, infer, or enumerate another customer's pattern. Admin access is permission-gated and audited for support/review.
- **Creation:** creating a pattern is free. Pattern text/variables and metadata are stored against the owning customer; provider capability for the line/account must be checked before use.
- **Editing/history:** direct editing is allowed under owner rules and creates a versioned history. Sending/approval references a specific immutable pattern version; later edits do not retroactively change accepted/sent campaigns.
- **Variables:** variable definitions must be valid and every required variable must have a value before send; unresolved variables are rejected. Pattern snapshot includes resolved message/pricing/policy.
- **Approval/schedule:** patterns may send 24 hours. Under the provisional owner default, pre-approved patterns may be scheduled directly; ordinary automatic campaigns still go to admin approval every time (C-14). Pattern status/provider capability must be checked; pre-approval is not a bypass of caps, credit, line eligibility, or provider limits.
- **Pattern creation flow:** customer submits a pattern version; admin review/approval where required; provider capability verification; reject/return reason recorded; access and history audit. Plan P7-03 tests cross-customer access denial and version/line binding.

## Customer API

- **Activation:** customer requests API activation; an authorized admin approves. No API credential is issued without approval. Public API documentation covers public endpoints/capabilities; customer-specific features require authenticated access.
- **Key lifecycle:** one active API key per customer; validity at most one year; expiry, rotation, and revocation are controlled. After rotation/revocation the old key is rejected. Raw key must not remain in logs, reports, or persistent recoverable storage after issuance; display/issue flow must be designed accordingly (P7-04).
- **Network/quota rules (retained RC11 ADR inputs):** no IP-allowlist restriction is imposed by default; there is no special dedicated per-request quota beyond general capacity/security limits. Rate limits, admission control, and abuse protection still apply.
- **Capability mode:** pattern-based sending is the default API mode. Free-text sending requires explicit permission; granting free-text permission never bypasses campaign/approval rules, 30,000-recipient cap, pricing/credit reservation, send window, line entitlement, or ACL. Pattern default and free-text permission must be enforced server-side, not just documented.
- **Synchronous path:** customer API urgent send/status paths use the urgent lane and do not wait for a local cron/bulk queue; ambiguous provider outcomes remain unknown and never trigger blind retry. API responses expose only authorized fields (never provider identity/cost/internal routing).
- **Request/report logs:** log request ID, customer/key ID, endpoint, status, timing, and safe metadata without secrets or full message/recipient data beyond approved audit need. Customer can see own usage/reports; admin reports are permission-scoped.

## Monitoring and alerting

- **Independence:** internal monitoring and external monitoring are independent. An optional external service may be chosen/configured by authorized admins; monitoring must not be a single point of failure for sending, inquiry, or finance.
- **Domains to monitor:** queue lag/oldest job age; worker/scheduler/engine liveness; provider/account connectivity, auth errors, credit thresholds, error/latency rates; send throughput and DLR lag; unknown/ambiguous/quarantined counts; financial/ledger/outbox mismatches; inbound polling health; backup/restore job status; resource thresholds; failed login/OTP abuse; exports/archive jobs.
- **Alert channels:** approved administrative messaging channels (retained inputs include Bale and Eitaa as defaults; other channels such as Telegram only if approved/configured). Alert dispatches use synthetic destinations in tests; no real external messages in P0-P10 unless separately authorized. Alert content minimizes sensitive details (no OTPs, API keys, full KYC/payment data, or provider secrets).
- **Operator workflow:** alerts/incidents record owner, cause, start/resolution times, affected scope, actions, and link to corrective revision. Emergency stop/send pause, provider route pause, and service shutdown are explicit actions; stopping sends must not stop lawful inquiry, reporting, or settlement. Provider health probes must not send SMS.
- **Monitoring UI:** queue/provider/health/mismatch/event views with permissions; recording responsible person, cause, emergency stop, and remediation. Simulated disruption tests must capture alert start/resolution (P7-06/P7-07). Real external provider/send remains forbidden before authorization.

## Reports, saved filters, and exports

- Report/dashboard presentation is role-scoped; stats, counts, charts, rows, and exports come from the same authorized filter/scope definition. Cards/aggregates are computed by the server over the whole current permitted scope/filter, not just the visible page.
- Saved filters and scheduled reports are scoped by user/account/table/role/generation; changing scope/filter resets stale results; no cross-role/cross-account inference via counts, autocomplete, ordering, or error messages.
- **Async private exports:** Excel/PDF generation runs as a bounded background job; authorization is checked at job creation, publication, and every download. Links/files are private, expiring, non-enumerable, and invalidated when the role/link is revoked. Large exports are bounded to protect capacity. Logs/audit record who exported which dataset/filter and when.
- **Spreadsheet safety:** prevent CSV/Excel formula injection (for example, never execute cell content as formulas), preserve leading zeros/text identifiers, and export rial/date values with numeric precision matching display rules. Inbox exports are Excel-only. PDF/Excel templates must not leak unauthorized provider/purchase-cost fields.
- Sensitive reports (payments, ledger, provider accounts) enforce super-admin/cost permissions and private receipt ACL. No sensitive bank data or purchase/profit values in unauthorized exports.

## Versioned settings, announcements, maintenance

- Settings are versioned and effective-dated, with distinct permission levels, history, and audit. Settings cover tariffs/plans (finance owns values), branding (final logo later), system messages, targeted announcements, terms/privacy acceptance versions, alert channels, maintenance mode, and operational parameters.
- **Terms acceptance:** registration requires accepting terms/privacy before account creation; version, time, and identity of acceptance must be recorded. Changing terms creates a new version and appropriate re-acceptance flow as approved.
- **Branding:** light UI direction with Vazirmatn/blue-purple sample per owner; final logo and exact brand assets arrive later and require approval. No external unlicensed assets/fonts.
- **Maintenance mode:** must be selective/scoped. It must not disrupt urgent financial operations, lawful inquiry/DLR, or settlement for existing accepted work unless an explicit emergency procedure says otherwise. Emergency send stop is separate from maintenance mode.
- Announcements/targeting use authorized audiences; no sensitive provider/cost/recipient data in messages or logs. Notifications respect permission/ACL and do not leak via push/email content.

## Archive and audit

- Six-month archive of covered items uses an encrypted local/private archive with a receive/verification receipt. No cleanup/deletion happens before archive receipt is verified; permanent financial records, audit records, and open dossiers remain. Exact retention/encryption policy requires approval (G-10, G-11, G-13).
- Audit records for inbox restore/ACL changes, pattern edits/approvals, API key issuance/rotation/revocation, exports/downloads, monitoring actions/emergency stops, settings/terms changes, and archives are append-only and permission-scoped.

## Open items and readiness constraints

- G-02 D6 and G-06 provider contract: official inbound method (poll/webhook/SMPP), numeric status mapping, provider capabilities, rate/limits, auth details, and test access remain unresolved.
- G-08 account/tenant/admin scope; G-09 contact fields; G-10 legal/privacy/retention; G-11 polling/alert/rate/export/archive parameters; G-13 backup/encryption/incident runbook.
- G-03 formal D7/GF-05 remains incomplete (the owner's 2026-12-20 local-comparison amendment allowed bounded local implementation without granting D7); G-04 VPS/host and fault-test evidence unavailable; no real provider/SMS/customer/payment activity is authorized.
