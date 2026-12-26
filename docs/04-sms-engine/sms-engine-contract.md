# SMS Engine Contract

## Owner OTP delivery (2026-12-26)

Only QmSms REST v3 is supported. Use sms/pattern-send with JSON-string message per v3. Object encoding remains a compatibility option, unverified with the provider. For sms/send, use the configured variable in braces (default `{verification-code}`) or legacy `{code}`. Reject unfilled placeholders. Settings are encrypted. The probe acts on saved settings only and cannot create a usable login code. Automated tests use fake HTTP. Real delivery and verification in each mode are reserved for the owner. Never retry a timeout automatically. Disabling delivery stops new SMS logins including the owner. Keep a signed-in owner session open, reactivate and test before logout. If locked out require offline recovery from a verified configuration backup, never bypass OTP.


## Purpose and status

This document defines the replaceable boundary between the Laravel business application and the SMS engine. P2 implemented the first local transport (durable PostgreSQL outbox/inbox/scheduler lease with Redis ID-only wakeups) and the [local v1 result schema](result-v1.schema.json) with an independent fixture consumer. Provider adapters, live calls, billing/campaign consumers, and a separate non-PHP engine remain future work. The contract is language-neutral: the initial V5 implementation uses PHP components/workers, but the durable protocol allows a Rust engine to replace the processor later without changing the API, ledger, or UI.

**Primary sources:** `v5-kit/REBUILD_FA.md`, `rc11-final/03_ZeeNet_SMS_Engine_and_Monitoring_Core_FA.md`.

Local P2-04 code exists under `App\Modules\SmsEngine` (`Outbox`, `Inbox`, `SchedulerLease`, `RedisWakeup`, `SmsResultV1`, worker/scheduler commands, migrations 000005–000008) and is covered by `tests/Feature/OutboxQueueTest.php`. Laravel Horizon and `ext-pcntl` are **not installed** (documented prerequisite gap in [P2-04 review](../07-plan/p2-04-outbox-review.md)); `/api/v1/admin/queue` reports `horizon=false`. No live campaign SMS-engine provider adapter is enabled; the P2-03 owner OTP dispatch path under `Providers\QmSms` is separate from future campaign engine provider adapters and attempt records. Under the owner-authorized 2026-12-26 OTP directive, that owner-only OTP path may send real login/registration/recovery codes after the owner saves encrypted provider settings: `pattern` mode uses `sms/pattern-send` with the configured variable (default `verification-code`), and `text` mode uses `sms/send` with an owner template containing `{code}`. Automated tests and CI must use `Http::fake()` and synthetic fixtures; real sends occur only when owner-configured settings exist, and the token is never returned, logged, or documented. Campaign SMS-engine live calls and real sends remain gated by D6, authorization, and evidence.

## Ownership boundary

| Owner | Owns | Does not own |
|---|---|---|
| Laravel business | Users, permissions, tariffs, reservations/debits/refunds, campaign revisions, recipient snapshots, commercial state, acceptance responses after commit, admin configuration and audit | Provider wire calls, provider rate-limit leases, DLR reconciliation internals |
| SMS engine | Provider adapters and capability discovery, per-account/per-line rate limits, leases/fencing, attempt persistence/execution, sending, DLR polling and inbound retrieval, retry/reconciliation, engine health (P2-03 OTP dispatch attempts belong to the separate `Providers` module) | Ledger, customer balance, campaign approval/pricing, final financial settlement |
| PostgreSQL | Authoritative durable store: business state, ledger/reservations, outbox/inbox, unique IDs, attempts/events, audit | — |
| Redis | Cache/rate-limiter support and ID-only wakeup hints (`outbox:wakeup` event UUIDs); Horizon/supervisor is not installed (G-19) | Never sole source of accepted work, financial truth, or engine correctness |

Rules:

- Laravel commits campaign acceptance/reservation/outbox before returning success. The engine never decides price, credit, customer entitlement, or refund eligibility.
- The engine owns provider adapters and provider interaction. Laravel does not call provider APIs directly for sending/polling; provider credentials are never exposed to customers and only accessible to the runtime components that require them under approved secret handling.
- The future Rust engine must be able to consume/produce the durable protocol and provider-adapter contract **without PHP** and **without direct ledger access**. It receives allowed work and emits results/events; Laravel/finance applies commercial effects.
- Laravel Queue/Horizon serialization is an internal PHP detail and must not be the cross-service contract.

## Versioned durable protocol

P2 chose a restricted PostgreSQL outbox/inbox/scheduler-lease schema with explicit `SmsEngine` ownership and strict language-neutral JSON (`sms.result.v1`); Redis carries event IDs only as wakeup hints. The [independent fixture check](../../tools/check_contracts.py) validates the JSON contract without PHP, and `SmsEngine` exposes Contracts ports bound in `AppServiceProvider` for adapters.

### Event envelope and payload

Every durable command/event covers, at minimum:

- `id` — globally unique event/message ID;
- `schema_version` — explicit versioned schema identifier/version;
- `type` — event type (proposed examples: `sms.command.v1`, `sms.result.v1`, `sms.dlr.v1`; final names are not yet an approved commercial API);
- `account_id` — sole account scope under ADR-0004, superseding the legacy tenant_id label;
- `correlation_id` — traceable business correlation;
- `created_at` — UTC timestamp;
- allowlisted minimal payload: recipient/occurrence ID, idempotency key, campaign/revision reference as needed, attempt ID, fencing/lease token where required, provider-neutral command fields, and normalized result fields.

No secrets, credentials, raw KYC data, unrelated contact fields, or excess customer data are allowed in events. Payload validation is strict and versioned. Amounts, if ever needed, are exact integer/decimal strings; timestamps are UTC; phone/message content is included only where necessary for the send task and handled as confidential.

### Claim, lease, renew, complete

1. Work becomes visible only after the Laravel business transaction commits (outbox relay or equivalent).
2. Engine claims work with a **lease** and **monotonic fencing/ownership token**; claims respect group ordering, provider/account/line rate limits, and lane allocation.
3. Leases are short, validated against DB server time, and renewable while the owner is alive. Only the current valid owner/fencing token may append a result or change attempt state.
4. **Attempt before call:** persist a unique attempt ID/state before invoking the provider. The attempt record distinguishes "not yet called" from "call started"; after call start, a timeout/lost response is `UNKNOWN`.
5. A DB lock/transaction is never held open during provider network I/O. Completion/event append is short and idempotent; duplicate completion/events are harmless.
6. Lease expiry is **not** proof a provider call did not happen and is **not** permission to resend. Expired/abandoned work goes to reconciliation/ownership handoff, not blind replay.

### Ordering and idempotency

- Events and results are idempotent by event/attempt/result identity. Repeated webhooks, duplicate DLRs, re-delivered queue messages, and out-of-order events are deduped/ordered on ingest without duplicate side effects.
- Every recipient event has a stable identity; a delivery result points to the same occurrence and attempt history and never creates a new send.
- Provider idempotency keys are used only where the provider contract actually guarantees them. Without such a guarantee, exactly-once external delivery is not assumed; ambiguous outcomes are reconciled/quarantined.

## Queue lanes and scheduling

- **Urgent lane:** OTP, customer API/inquiry, and financial operations have a guaranteed capacity share and must not wait behind scheduled bulk work or a one-minute cron. They still obey permissions, limits, and idempotency.
- **Deadline/scheduled lane:** approved scheduled campaigns and time-sensitive work.
- **Bounded lane:** reports, archives, imports, low-priority exports; bounded so it cannot starve sending or finance.
- Normal campaign work is ordered by approved registration/approval order and recipient snapshot order. Readiness checks only eligibility; do not start the next batch in the same group while an ordering conflict is unresolved. Sequential start must be proven. `SKIP LOCKED` alone does not guarantee order.
- Pause/resume/cancel affect only unsubmitted work. Already claimed/in-flight attempts are not recalled; their outcomes are recorded. Emergency stop halts new sends but does not stop inquiry, DLR, or lawful settlement.
- The send window (normal 08:00-22:00 Tehran, patterns 24h) and any configured preflight/dispatch lead are enforced for the actual provider start/submission; exact lead-time semantics are open (G-11).

## Provider adapters and capabilities

- Every provider requires a **coded, tested adapter**; configuring a URL/JSON template is not an adapter. The initial provider input is QomSMS REST V3, but the legacy Django adapter cannot be copied as proof for V5.
- Adapter interface capabilities (proposal, final contract in P2):
  - capability discovery (single/bulk/pattern/poll/inbound/balance/health) with per-account/line limits;
  - send/batch submission where supported, returning provider references;
  - status/DLR inquiry/poll and inbound message retrieval;
  - normalized delivery status with raw provider code preserved;
  - non-sending health/connectivity/balance check;
  - webhook verification/callback parsing where the provider supports it.
- Per-account limits: batch size, concurrency, request rate, and capacity are configurable only within tested bounds. Retry policy is explicit; **blind retry after an ambiguous result is forbidden**. Provider timeout/retry settings never override attempt/UNKNOWN rules.
- Endpoints use approved HTTPS allowlists and SSRF protection; separate sandbox/live configurations where available. Settings/connection tests are mandatory before activation; a test message costs money and requires explicit admin request and authorization.
- Provider status codes are mapped through the approved catalog/contract. Unknown/unmapped codes are preserved raw and routed to manual review/quarantine. Do not hard-code legacy numeric code defaults (C-13, G-06).
- Provider failure pauses the affected route/account capability. A non-sending probe may check recovery. **No automatic provider/account failover** (including another account at the same provider). Explicit re-route must occur before send and pass duplicate-risk checks.

## Delivery results and DLR/inbound handling

- The engine emits normalized result/DLR/inbound events; Laravel/delivery processing validates them, updates status/publication state under policy, and applies any allowed financial settlement/refund through the ledger.
- Repeated, out-of-order, malformed, late, or contradictory DLRs are recorded/analyzed without regressing valid status or creating duplicate financial effects. Unknown/pending is not treated as definitive failure or automatic refund.
- Internal polling schedule retained from RC11: first check 10 minutes after actual provider acceptance, every 15 minutes for non-final statuses up to 24 hours, every 6 hours from 24-48 hours, then automatic polling stops with manual/admin handling. A final recipient status stops automatic polling for that recipient; late incoming events are still recorded. This is distinct from customer publication windows (15m/5h/24h) and financial settlement timing.
- Inbound message ownership follows the line's assignment period and receive ACL. Ambiguous late messages go to admin review, not an arbitrary customer inbox; duplicates are not re-created.
- A report/DLR never sends an SMS or triggers a second debit. Valid late evidence is processed under the original campaign policy/pricing snapshot.

## Failure and recovery semantics

- Provider failure, auth/credit errors, rate limits, timeouts, connection resets, worker crash, Redis loss, DB recovery, and instance exit must each have defined behavior and tests.
- After DB recovery: stop egress, invalidate prior processor generations/leases, reconcile attempts/outbox/DLR/ledger, and quarantine unknown items before resuming sends.
- Backpressure is explicit and bounded: saturation before financial reservation/debit returns controlled service-unavailable with retry guidance where possible; public rate limits return too-many-requests. Accepted work is never silently dropped.
- Health/readiness reports real dependencies (DB, queue/processor, provider connectivity where relevant) with bounded retry, separate from billing/inquiry paths. Emergency stop and route pause are independent of inquiry/DLR/settlement.

## Future Rust migration contract

Rust is **not** part of the current delivery. When authorized later:

- One active engine per shard/partition; fencing invalidates the prior generation.
- Drain or quarantine `UNKNOWN` and in-flight attempts before cutover; no ownership overlap.
- Shadow mode processes events without real sends; canary requires explicit authorization; rollback to the prior engine must be compatible.
- PHP and Rust must never send for the same message simultaneously.
- Contract tests include a non-PHP fixture consumer proving the durable protocol does not depend on PHP serialization or direct ledger access; P6/P10 fault tests compare state/financial effects across implementations.

## Acceptance and open items

- **Formal D7 Graphify/GF-05** remains required for formal closure/production; the owner's 2026-12-20 local-comparison amendment permitted bounded local implementation (including the local P2-04 engine) without granting D7. **D6** must resolve provider contract/catalog, transport, numeric mapping, and capabilities. Host/VPS evidence is needed for real staging/fault tests.
- Contract test evidence is required for: non-PHP fixture consumption, duplicate/reordered events, lease expiry/fencing, crash before/after call start, no blind retry, no auto failover, lane capacity/ordering, unknown quarantine, and future-engine migration controls (P2/P6/P10; LB-A01..A06).
- Open: provider HTTP/SMPP contract, actual rate/concurrency/timeout/idempotency semantics, inbound method, mapping codes, transport choice, tenant semantics, lane quotas, exact sequence/lead rules, and privacy/retention of raw provider payloads (G-02, G-06, G-08, G-11, G-13).

## Consolidated Campaign and Messaging Rules

<a id="consolidated-campaign-and-messaging-rules"></a>

Retained requirements; all original authority boundaries remain unchanged.  [Original version before consolidation](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/04-sms-engine/campaign-and-messaging-rules.md).

### Purpose and sources

This document is the canonical rule set for campaign composition, recipient limits, scheduling, dispatch timing, approval, message boundaries, and delivery-report states. Financial reservation/refund mechanics are canonical in [refunds and settlement](../03-finance/wallet-and-billing.md#consolidated-refunds-and-settlement); engine protocol is canonical in [SMS engine contract](sms-engine-contract.md).

**Primary sources:** `rc11-final/03_ZeeNet_SMS_Engine_and_Monitoring_Core_FA.md`, `rc11-final/04_ZeeNet_Domain1_Accounts_Organizations_Contacts_Recipients_FA.md`, `rc11-final/06_ZeeNet_Domain3_Campaigns_and_Approvals_FA.md`, plus current owner rules in `owner-decisions/DECISIONS_FA_0.1.6.2.md`. Where older RC11 rules conflict with current owner decisions, the [conflicts register](../00-governance/conflicts-register.md) controls.

### Campaign definition and limits

- A **campaign** is one logical request with:
  - **one sender line**;
  - **one send method** (for example: one text to multiple recipients, variable text, private pattern, or another approved eligible method);
  - **up to 30,000 unique recipients** in the initial cap. 30,000 valid unique recipients are allowed; 30,001 are rejected in other valid conditions. Do not split a larger list arbitrarily into multiple campaigns.
  - one complete **campaign revision** for each quote/submission/approval state. Editing any effective field creates a new revision; old revisions are immutable records.
- **Duplicate rule (current owner):** canonicalize numbers first; a duplicate recipient within one campaign is counted **once**. The older RC11 intentional-duplicate-occurrence rule (counting each occurrence separately) is superseded (C-04; `PLAN.json` P3-08 and P6-02 are reconciled in the refined snapshot). A deliberate resend requires a new campaign with fresh pricing/approval unless the owner changes this rule.
- Existing RC11 "group" concepts are not active; organize recipients via notebooks/shared contact profiles and allowed selections (C-05, G-09).
- Campaign messages use only permitted recipient data; PII not needed for the send is excluded. A campaign approval queue/trace view shows masked recipient data unless the viewer has full sensitivity permission and audit applies.

### Recipient selection, validation, and snapshot

- Recipient sources: contacts/notebooks, file import, and manual entry; combinations are validated and deduped on canonical numbers.
- Import must report accepted/rejected rows, reject invalid numbers, preserve leading zeros for non-phone identifiers, and never execute spreadsheet formulas. Duplicate handling keeps the first valid record deterministically as defined by the import contract (P3-07).
- Canonical phone form target is `+989...`; normalization removes/normalizes accepted separators and Persian/Arabic/Latin digits without losing audit evidence. Numbers that cannot be canonicalized are rejected/flagged, not sent.
- **Variable fields:** every required personalization variable must have a value; if any variable field is empty, the campaign/recipient is rejected rather than sending incomplete text. Variable values are expanded before final segment/price calculation.
- **Snapshot:** once a campaign revision is submitted, freeze the unique canonical recipients, final message text/variables, sender line, send method, cost components, tariff/pricing version, refund-policy snapshot, time basis, and revision identity. Later contact edits, notebook changes, tariff updates, or line reassignments do not mutate that snapshot.
- Recipient ownership/privacy and excluded data fields must be checked at approval and send; no contact field outside the approved message variables is included in provider payloads.

### Message composition and segmentation boundary

- Message type (advertising/service/pattern/system) and allowed sender line are part of the campaign revision.
- Phone preview shows the real message with variables, emoji, and segment count where possible; the final text must be plain text, never active HTML.
- **Persian business boundary (current owner):** after variable and footnote expansion, **63 characters of text + newline + the opt-out token `لغو11`**. The boundary determines segment/page count and therefore pricing. One character before/after the boundary must produce the correct segment count.
- **Latin/emoji/other Unicode:** boundary and encoding rules require final provider testing/confirmation (owner decision; G-06). Do not silently strip or rewrite characters; at least one Persian character selects the Persian tariff group per retained pricing input, with provider-specific encoding rules otherwise.
- The opt-out token is handled by the operator/provider; ZeeNet does not implement an internal engine for receiving the "11" opt-out (RC11 retained rule). No claim of opt-out compliance beyond provider capabilities should be made without contract confirmation.
- Empty/invalid message text and unresolved variables are rejected. Exact length/segment calculations are deterministic and shared between pre-invoice, approval, and send request to avoid price mismatches.

### Scheduling and send window

- Display/store basis: display and business rules use `Asia/Tehran`; store timestamps in PostgreSQL as UTC. UI uses Jalali date/time pickers (24-hour); date-only fields preserve local day meaning.
- **Normal messages (current owner):** send window is **08:00-22:00 Tehran**. A selected time before 08:00 moves to 08:00 the same day; a selected time after 22:00 moves to 08:00 the next day. Show the exact shifted time in a clear warning before campaign registration. Whether 22:00 exactly is inclusive and the final warning wording remain open (C-10). Older RC11 boundaries (for example 21:40) are superseded and must not be implemented as active rules.
- **Pattern messages:** may send 24 hours, subject to approval/rate/capacity rules.
- The window applies to actual send/provider submission, not merely when the customer submits the campaign. A campaign approved after its selected time must not be sent before approval or outside the allowed window.
- **Distinct time concepts** must be recorded and shown separately where relevant: customer target time (`scheduled_at`), effective gateway submit/start time, approval time, actual provider start time, and next eligible window. Never blur them into one timestamp.
- **Retained RC11 dispatch timing:** a one-minute local scheduler dispatches ready batches via REST V3 using a configurable non-negative lead time per provider account/web service (default 7 minutes) and a preflight lead (15 minutes) before contact. This decision does not mean gateway-side scheduling replaces local dispatch. Because its interaction with target time/send-window/current V5 scheduler is not fully specified, confirm exact semantics as part of G-11 before implementation.

### Approval workflow and revisions

1. Customer completes a valid pre-invoice (recipient count, segments, price version, final price) and submits a revision. Viewing pre-invoice never debits funds. Any effective text/line/recipient change requires a fresh valid calculation.
2. Registration reserves required credit under the revision's snapshot and writes durable/outbox records atomically. Insufficient credit stops submission.
3. **Provisional owner defaults:** ordinary automatic campaigns go to the admin approval queue every time; pre-approved patterns may be scheduled directly. These defaults must be reviewed before commercial launch (C-14).
4. Queue default: FIFO by valid revision submission time. An approval-delay warning defaults to 30 minutes (retained RC11 input). Only authorized admins can approve/reject under permission.
5. Approval decision binds to a specific revision. The first valid decision wins; any later/stale decision receives a conflict (409 semantics) and must not debit or send. Rejection records reason; editing creates a new revision; cancellation releases only unsubmitted work.
6. Before debit/approval, the system rechecks credit, line validity/entitlement, tariff/floor price, recipient/snapshot validity, send window, and idempotency. Approval atomically commits reprice/reservation/debit state, `outbox` work, snapshot, and audit.
7. **Admin sender-line change:** an authorized admin may change the sender line during review, even to a more expensive line, without renewed customer consent. Reprice/recompute segments and verify sufficient credit **before** debit; if insufficient, approval/queueing must not proceed. Record previous/new line, price difference, actor, reason, and time in audit. Never change the line/path of already accepted/sent work.
8. Rejection releases the reservation; approved work proceeds under queue/send rules. No approval bypasses ACL, send window, cap, provider capability, or billing rules.

### Dispatch and ordering

- Accepted work enters the durable queue/protocol described in [SMS engine contract](sms-engine-contract.md). Urgent OTP/customer API/inquiry/financial work has a separate guaranteed lane and does not wait for a local cron or bulk backlog. Normal campaign work preserves approved/recipient order within its group; do not start the next group batch until ordering conflicts are resolved and sequential start is proven. `SKIP LOCKED` alone is not ordering.
- Sending uses the approved snapshot and attempt ID. The engine persists an attempt before the provider call; timeout after call start is `UNKNOWN`, not a trigger for blind retry. Provider failure pauses the route; no automatic failover.
- Pause/resume/cancel applies only to unsubmitted work. Already in-flight work records its outcome. Revoked line/role assignment stops unsent work and requires review; prior delivery/finance history remains.
- Emergency stop halts sending but not DLR inquiry, reports, or lawful settlement. Durable work/outbox survives Redis failure.

### Delivery reports, publication windows, and polling

#### Distinct layers

- **Provider outcome layer:** raw provider code/payload/evidence, mapped normalized category where approved, attempt/reference IDs, received time. Numeric mapping is unresolved (G-06).
- **Financial layer:** applies billable/refundable/settlement rules only after a valid report and policy point; unknown stays unsettled. See [refunds and settlement](../03-finance/wallet-and-billing.md#consolidated-refunds-and-settlement).
- **Customer publication layer:** customer-visible summary/recipient table shows only data published at approved milestones: **15 minutes, 5 hours, and 24 hours** after provider acceptance, plus valid corrections. It is not the internal live polling view.

#### Internal polling/check schedule (retained RC11 rule)

- First check **10 minutes after actual provider acceptance** (independent of campaign approval/target time).
- Non-final/undetermined statuses: check every **15 minutes** up to 24 hours.
- Unresolved items after 24 hours: check every **6 hours** from 24 to 48 hours.
- After 48 hours/2 days from the acceptance basis: automatic polling stops; the item remains open for manual/admin handling. A final recipient status stops automatic polling for that recipient, but late incoming events are still recorded.
- Polling/report handling never creates a new SMS or second debit. Retained RC11 low-load polling and capacities apply without violating published reports.

#### Report validity and status independence

- Reports must be validated for source, schema, campaign/recipient/attempt identity, and consistency. Duplicate, late, malformed, or contradictory reports are handled idempotently: a late valid report is recorded, duplicate events do not double-count, and an invalid/inconsistent report must not regress valid status or overwrite `last_valid_report_received_at`.
- `last_valid_report_received_at` (UTC nullable) belongs to a valid report for that recipient occurrence and is distinct from provider event time and generic last-updated time. A valid repeated report refreshes it; stale/invalid/contradictory reports do not.
- The campaign modal shows **six independent status counter groups** for authorized views:
  1. All
  2. Delivered successfully
  3. Definitively failed
  4. Awaiting report
  5. Unknown / under review
  6. Not sent
- These groups must map to valid enum/state semantics without overlap and sum correctly for the relevant scope (after C-04 dedupe, each unique recipient counted once). Unknown is never classified as definitive failure or automatic refund. "Delivered to operator" is billable per owner rule but is not the same as "delivered to handset"; public labels must not misrepresent it. Clicking a counter filters the recipient tab to the corresponding group; clicking All removes that filter.
- Delivery rate, if shown, uses an explicitly defined numerator/denominator (retained RC11 definition for customer report uses delivered/provider-accepted with a clear denominator/title; unknown and unsent are not definitive failures). Because provider mapping and label semantics are open, no final rate formula is accepted until D6/G-06.

### Recipient table and customer/admin projections

- The campaign recipient table in the modal has **exactly three columns**: full recipient number | delivery status | last report. No extra eye/details column may be added; this is the explicit exception to the general last-details-column rule (UI-F04-R/F08).
- Each row is single-line at all mobile widths; date/time appears beside status to seconds (Jalali, Tehran) with no wrap; no mandatory font shrinking. The table scrolls horizontally independently if needed; the page never overflows horizontally.
- Full recipient number is shown only to the authorized owning customer with full permission or a system admin with explicit sensitive-data permission and audit; unauthorized roles see masked/no data. Touch copies the number; `null` last report displays "no report". Final personalized message remains available in the permitted details view, not as a fourth column.
- Customer counts/recipient rows use only allowed publication windows/corrections. Authorized admins can inspect internal polling/quarantine/batch traces separately.
- Export, if permitted, may expose additional authorized columns under export ACL; it does not change the three-column modal rule or add UI buttons for unauthorized users.

### End-to-end flow and tests

- Pre-invoice -> registration/reservation -> queue decision -> atomic approval -> outbox -> engine attempt -> provider -> DLR/report -> publication -> settlement/refund/ledger, with idempotency and audit at every boundary.
- Required test themes: duplicate recipient dedupe once; 30,000/30,001 boundary; empty variable rejection; 63-char/newline/opt-out boundary; 08:00/22:00 shift/warning; pattern 24h; stale revision 409; concurrent approvals; atomic rollback on injected failure; line change repricing/audit/insufficient-credit block; ordering/shared lane; unknown quarantine/no blind retry; duplicate/late DLR; six-counter mapping/filter; customer publication vs internal status; no provider/recipient leakage.
- All tests use synthetic data and simulated providers. No real sends.

### Open items

- C-04: refined plan rows already use dedupe-once; define deliberate resend flow and confirm UI occurrence wording.
- C-05/G-09: shared contact profile/notebook membership/custom field conflict semantics.
- C-10: 22:00 inclusivity, exact shifted-time warning copy.
- C-14: provisional approval defaults reviewed before commercial launch.
- G-02/G-06: provider contract, numeric status mapping, segment encoding for Latin/emoji, rate/timeout/capability facts.
- G-11: exact dispatch/preflight lead semantics, delay thresholds, polling/capacity settings, notification timing.
- G-07: ten plan rows are reconciled in the refined snapshot; owner/architect confirmation remains required before dependent implementation. P3-03 and P10-05 were reviewed as dependencies without new amendment rows.

## Consolidated Inbox and Monitoring

<a id="consolidated-inbox-and-monitoring"></a>

Retained requirements; all original authority boundaries remain unchanged.  [Original version before consolidation](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/04-sms-engine/inbox-and-monitoring.md).

### Purpose and sources

This document covers inbound message ownership and inbox behavior, private patterns, customer API access, operational monitoring/alerting, reports/exports, versioned settings, and archive handling. Delivery/polling core rules are in [campaign and messaging rules](sms-engine-contract.md#consolidated-campaign-and-messaging-rules); engine internals are in [SMS engine contract](sms-engine-contract.md).

**Primary sources:** `rc11-final/02_ZeeNet_Modules_and_Product_FA.md`, `rc11-final/03_ZeeNet_SMS_Engine_and_Monitoring_Core_FA.md`, `rc11-final/08_ZeeNet_Domain5_Integration_Operations_Product_FA.md`. These RC11 sources contain retained operational rules plus superseded organization/Django details; current owner decisions and V5 govern.

### Inbound messages and inbox ACL

- ZeeNet stores inbound messages in its internal PostgreSQL database. Provider-side address-book/customer features are not used as ZeeNet's inbox source of truth.
- **Ingestion:** inbound messages are obtained by configurable periodic polling (default 1 minute) and/or provider webhook/callback where officially supported and verified. Receipt is free to customers. Duplicate provider messages must not create duplicate inbox rows; late messages are recorded with provider timestamps and ingest metadata.
- **Ownership:** a message belongs to the customer/line holder whose assignment and `can_receive`/inbox ACL were effective for the relevant period. Multiple holders of a line do not automatically see the entire inbox; `can_send`, `can_receive`, `can_share`, and inbox ACL are independent. Line revocation/reassignment stops future access except where historical assignment/ACL legitimately applies.
- **Ambiguous/late/unknown ownership:** goes to an admin review/quarantine queue, not an arbitrary new customer inbox. Admins resolve ownership with audit and a recorded reason.
- **Customer inbox UI:** list, unread/read state, unread counter, blocked messages, add-sender-to-contacts, soft delete, and authorized restore. Messages whose sender is blocked remain hidden without notification to the customer unless the applicable rule/consent permits; admin restore requires permission. Notifications include in-panel unread counter and optional push/other channels per settings; no push is claimed before implementation (P8/P9).
- **Reply:** customer reply from inbox passes through the ordinary pricing, recipient/credit, campaign/queue, and approval path. It is not a bypass for sending rules; inbox reply is not automatically free or unrestricted. Reply content/sender is recorded with links to the resulting campaign/revision.
- **Privacy/visibility:** inbox content is confidential; search/filter/export is scoped and permission-checked. Inbox exports are **Excel-only** per retained operational rule. Attachments (if ever supported) would require separate approval/security design; current sources do not authorize arbitrary inbound attachments.
- **Retention/archive:** soft-deleted/old inbox items remain recoverable per retention policy. Covered items may be moved to a verified encrypted archive after six months; items under dispute/open review are retained. Cleanup is forbidden until archive receipt is verified and permissions/audit preserved.

### Private patterns

- **Private-only:** every pattern belongs to its customer; there is no public pattern catalog. Another customer must not view, use, infer, or enumerate another customer's pattern. Admin access is permission-gated and audited for support/review.
- **Creation:** creating a pattern is free. Pattern text/variables and metadata are stored against the owning customer; provider capability for the line/account must be checked before use.
- **Editing/history:** direct editing is allowed under owner rules and creates a versioned history. Sending/approval references a specific immutable pattern version; later edits do not retroactively change accepted/sent campaigns.
- **Variables:** variable definitions must be valid and every required variable must have a value before send; unresolved variables are rejected. Pattern snapshot includes resolved message/pricing/policy.
- **Approval/schedule:** patterns may send 24 hours. Under the provisional owner default, pre-approved patterns may be scheduled directly; ordinary automatic campaigns still go to admin approval every time (C-14). Pattern status/provider capability must be checked; pre-approval is not a bypass of caps, credit, line eligibility, or provider limits.
- **Pattern creation flow:** customer submits a pattern version; admin review/approval where required; provider capability verification; reject/return reason recorded; access and history audit. Plan P7-03 tests cross-customer access denial and version/line binding.

### Customer API

- **Activation:** customer requests API activation; an authorized admin approves. No API credential is issued without approval. Public API documentation covers public endpoints/capabilities; customer-specific features require authenticated access.
- **Key lifecycle:** one active API key per customer; validity at most one year; expiry, rotation, and revocation are controlled. After rotation/revocation the old key is rejected. Raw key must not remain in logs, reports, or persistent recoverable storage after issuance; display/issue flow must be designed accordingly (P7-04).
- **Network/quota rules (retained RC11 ADR inputs):** no IP-allowlist restriction is imposed by default; there is no special dedicated per-request quota beyond general capacity/security limits. Rate limits, admission control, and abuse protection still apply.
- **Capability mode:** pattern-based sending is the default API mode. Free-text sending requires explicit permission; granting free-text permission never bypasses campaign/approval rules, 30,000-recipient cap, pricing/credit reservation, send window, line entitlement, or ACL. Pattern default and free-text permission must be enforced server-side, not just documented.
- **Synchronous path:** customer API urgent send/status paths use the urgent lane and do not wait for a local cron/bulk queue; ambiguous provider outcomes remain unknown and never trigger blind retry. API responses expose only authorized fields (never provider identity/cost/internal routing).
- **Request/report logs:** log request ID, customer/key ID, endpoint, status, timing, and safe metadata without secrets or full message/recipient data beyond approved audit need. Customer can see own usage/reports; admin reports are permission-scoped.

### Monitoring and alerting

- **Independence:** internal monitoring and external monitoring are independent. An optional external service may be chosen/configured by authorized admins; monitoring must not be a single point of failure for sending, inquiry, or finance.
- **Domains to monitor:** queue lag/oldest job age; worker/scheduler/engine liveness; provider/account connectivity, auth errors, credit thresholds, error/latency rates; send throughput and DLR lag; unknown/ambiguous/quarantined counts; financial/ledger/outbox mismatches; inbound polling health; backup/restore job status; resource thresholds; failed login/OTP abuse; exports/archive jobs.
- **Alert channels:** approved administrative messaging channels (retained inputs include Bale and Eitaa as defaults; other channels such as Telegram only if approved/configured). Alert dispatches use synthetic destinations in tests; no real external messages in P0-P10 unless separately authorized. Alert content minimizes sensitive details (no OTPs, API keys, full KYC/payment data, or provider secrets).
- **Operator workflow:** alerts/incidents record owner, cause, start/resolution times, affected scope, actions, and link to corrective revision. Emergency stop/send pause, provider route pause, and service shutdown are explicit actions; stopping sends must not stop lawful inquiry, reporting, or settlement. Provider health probes must not send SMS.
- **Monitoring UI:** queue/provider/health/mismatch/event views with permissions; recording responsible person, cause, emergency stop, and remediation. Simulated disruption tests must capture alert start/resolution (P7-06/P7-07). Real external provider/send remains forbidden before authorization.

### Reports, saved filters, and exports

- Report/dashboard presentation is role-scoped; stats, counts, charts, rows, and exports come from the same authorized filter/scope definition. Cards/aggregates are computed by the server over the whole current permitted scope/filter, not just the visible page.
- Saved filters and scheduled reports are scoped by user/account/table/role/generation; changing scope/filter resets stale results; no cross-role/cross-account inference via counts, autocomplete, ordering, or error messages.
- **Async private exports:** Excel/PDF generation runs as a bounded background job; authorization is checked at job creation, publication, and every download. Links/files are private, expiring, non-enumerable, and invalidated when the role/link is revoked. Large exports are bounded to protect capacity. Logs/audit record who exported which dataset/filter and when.
- **Spreadsheet safety:** prevent CSV/Excel formula injection (for example, never execute cell content as formulas), preserve leading zeros/text identifiers, and export rial/date values with numeric precision matching display rules. Inbox exports are Excel-only. PDF/Excel templates must not leak unauthorized provider/purchase-cost fields.
- Sensitive reports (payments, ledger, provider accounts) enforce super-admin/cost permissions and private receipt ACL. No sensitive bank data or purchase/profit values in unauthorized exports.

### Versioned settings, announcements, maintenance

- Settings are versioned and effective-dated, with distinct permission levels, history, and audit. Settings cover tariffs/plans (finance owns values), branding (final logo later), system messages, targeted announcements, terms/privacy acceptance versions, alert channels, maintenance mode, and operational parameters.
- **Terms acceptance:** registration requires accepting terms/privacy before account creation; version, time, and identity of acceptance must be recorded. Changing terms creates a new version and appropriate re-acceptance flow as approved.
- **Branding:** light UI direction with Vazirmatn/blue-purple sample per owner; final logo and exact brand assets arrive later and require approval. No external unlicensed assets/fonts.
- **Maintenance mode:** must be selective/scoped. It must not disrupt urgent financial operations, lawful inquiry/DLR, or settlement for existing accepted work unless an explicit emergency procedure says otherwise. Emergency send stop is separate from maintenance mode.
- Announcements/targeting use authorized audiences; no sensitive provider/cost/recipient data in messages or logs. Notifications respect permission/ACL and do not leak via push/email content.

### Archive and audit

- Six-month archive of covered items uses an encrypted local/private archive with a receive/verification receipt. No cleanup/deletion happens before archive receipt is verified; permanent financial records, audit records, and open dossiers remain. Exact retention/encryption policy requires approval (G-10, G-11, G-13).
- Audit records for inbox restore/ACL changes, pattern edits/approvals, API key issuance/rotation/revocation, exports/downloads, monitoring actions/emergency stops, settings/terms changes, and archives are append-only and permission-scoped.

### Open items and readiness constraints

- G-02 D6 and G-06 provider contract: official inbound method (poll/webhook/SMPP), numeric status mapping, provider capabilities, rate/limits, auth details, and test access remain unresolved.
- G-08 account/tenant/admin scope; G-09 contact fields; G-10 legal/privacy/retention; G-11 polling/alert/rate/export/archive parameters; G-13 backup/encryption/incident runbook.
- G-03 formal D7/GF-05 remains incomplete (the owner's 2026-12-20 local-comparison amendment allowed bounded local implementation without granting D7); G-04 VPS/host and fault-test evidence unavailable; no real provider/SMS/customer/payment activity is authorized.
