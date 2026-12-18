# Campaign and Messaging Rules

## Purpose and sources

This document is the canonical rule set for campaign composition, recipient limits, scheduling, dispatch timing, approval, message boundaries, and delivery-report states. Financial reservation/refund mechanics are canonical in [refunds and settlement](../03-finance/refunds-and-settlement.md); engine protocol is canonical in [SMS engine contract](sms-engine-contract.md).

**Primary sources:** `rc11-final/03_ZeeNet_SMS_Engine_and_Monitoring_Core_FA.md`, `rc11-final/04_ZeeNet_Domain1_Accounts_Organizations_Contacts_Recipients_FA.md`, `rc11-final/06_ZeeNet_Domain3_Campaigns_and_Approvals_FA.md`, plus current owner rules in `owner-decisions/DECISIONS_FA_0.1.6.2.md`. Where older RC11 rules conflict with current owner decisions, the [conflicts register](../00-governance/conflicts-register.md) controls.

## Campaign definition and limits

- A **campaign** is one logical request with:
  - **one sender line**;
  - **one send method** (for example: one text to multiple recipients, variable text, private pattern, or another approved eligible method);
  - **up to 30,000 unique recipients** in the initial cap. 30,000 valid unique recipients are allowed; 30,001 are rejected in other valid conditions. Do not split a larger list arbitrarily into multiple campaigns.
  - one complete **campaign revision** for each quote/submission/approval state. Editing any effective field creates a new revision; old revisions are immutable records.
- **Duplicate rule (current owner):** canonicalize numbers first; a duplicate recipient within one campaign is counted **once**. The older RC11 intentional-duplicate-occurrence rule (counting each occurrence separately) is superseded (C-04; `PLAN.json` P3-08 and P6-02 are reconciled in the refined snapshot). A deliberate resend requires a new campaign with fresh pricing/approval unless the owner changes this rule.
- Existing RC11 "group" concepts are not active; organize recipients via notebooks/shared contact profiles and allowed selections (C-05, G-09).
- Campaign messages use only permitted recipient data; PII not needed for the send is excluded. A campaign approval queue/trace view shows masked recipient data unless the viewer has full sensitivity permission and audit applies.

## Recipient selection, validation, and snapshot

- Recipient sources: contacts/notebooks, file import, and manual entry; combinations are validated and deduped on canonical numbers.
- Import must report accepted/rejected rows, reject invalid numbers, preserve leading zeros for non-phone identifiers, and never execute spreadsheet formulas. Duplicate handling keeps the first valid record deterministically as defined by the import contract (P3-07).
- Canonical phone form target is `+989...`; normalization removes/normalizes accepted separators and Persian/Arabic/Latin digits without losing audit evidence. Numbers that cannot be canonicalized are rejected/flagged, not sent.
- **Variable fields:** every required personalization variable must have a value; if any variable field is empty, the campaign/recipient is rejected rather than sending incomplete text. Variable values are expanded before final segment/price calculation.
- **Snapshot:** once a campaign revision is submitted, freeze the unique canonical recipients, final message text/variables, sender line, send method, cost components, tariff/pricing version, refund-policy snapshot, time basis, and revision identity. Later contact edits, notebook changes, tariff updates, or line reassignments do not mutate that snapshot.
- Recipient ownership/privacy and excluded data fields must be checked at approval and send; no contact field outside the approved message variables is included in provider payloads.

## Message composition and segmentation boundary

- Message type (advertising/service/pattern/system) and allowed sender line are part of the campaign revision.
- Phone preview shows the real message with variables, emoji, and segment count where possible; the final text must be plain text, never active HTML.
- **Persian business boundary (current owner):** after variable and footnote expansion, **63 characters of text + newline + the opt-out token `لغو11`**. The boundary determines segment/page count and therefore pricing. One character before/after the boundary must produce the correct segment count.
- **Latin/emoji/other Unicode:** boundary and encoding rules require final provider testing/confirmation (owner decision; G-06). Do not silently strip or rewrite characters; at least one Persian character selects the Persian tariff group per retained pricing input, with provider-specific encoding rules otherwise.
- The opt-out token is handled by the operator/provider; ZeeNet does not implement an internal engine for receiving the "11" opt-out (RC11 retained rule). No claim of opt-out compliance beyond provider capabilities should be made without contract confirmation.
- Empty/invalid message text and unresolved variables are rejected. Exact length/segment calculations are deterministic and shared between pre-invoice, approval, and send request to avoid price mismatches.

## Scheduling and send window

- Display/store basis: display and business rules use `Asia/Tehran`; store timestamps in PostgreSQL as UTC. UI uses Jalali date/time pickers (24-hour); date-only fields preserve local day meaning.
- **Normal messages (current owner):** send window is **08:00-22:00 Tehran**. A selected time before 08:00 moves to 08:00 the same day; a selected time after 22:00 moves to 08:00 the next day. Show the exact shifted time in a clear warning before campaign registration. Whether 22:00 exactly is inclusive and the final warning wording remain open (C-10). Older RC11 boundaries (for example 21:40) are superseded and must not be implemented as active rules.
- **Pattern messages:** may send 24 hours, subject to approval/rate/capacity rules.
- The window applies to actual send/provider submission, not merely when the customer submits the campaign. A campaign approved after its selected time must not be sent before approval or outside the allowed window.
- **Distinct time concepts** must be recorded and shown separately where relevant: customer target time (`scheduled_at`), effective gateway submit/start time, approval time, actual provider start time, and next eligible window. Never blur them into one timestamp.
- **Retained RC11 dispatch timing:** a one-minute local scheduler dispatches ready batches via REST V3 using a configurable non-negative lead time per provider account/web service (default 7 minutes) and a preflight lead (15 minutes) before contact. This decision does not mean gateway-side scheduling replaces local dispatch. Because its interaction with target time/send-window/current V5 scheduler is not fully specified, confirm exact semantics as part of G-11 before implementation.

## Approval workflow and revisions

1. Customer completes a valid pre-invoice (recipient count, segments, price version, final price) and submits a revision. Viewing pre-invoice never debits funds. Any effective text/line/recipient change requires a fresh valid calculation.
2. Registration reserves required credit under the revision's snapshot and writes durable/outbox records atomically. Insufficient credit stops submission.
3. **Provisional owner defaults:** ordinary automatic campaigns go to the admin approval queue every time; pre-approved patterns may be scheduled directly. These defaults must be reviewed before commercial launch (C-14).
4. Queue default: FIFO by valid revision submission time. An approval-delay warning defaults to 30 minutes (retained RC11 input). Only authorized admins can approve/reject under permission.
5. Approval decision binds to a specific revision. The first valid decision wins; any later/stale decision receives a conflict (409 semantics) and must not debit or send. Rejection records reason; editing creates a new revision; cancellation releases only unsubmitted work.
6. Before debit/approval, the system rechecks credit, line validity/entitlement, tariff/floor price, recipient/snapshot validity, send window, and idempotency. Approval atomically commits reprice/reservation/debit state, `outbox` work, snapshot, and audit.
7. **Admin sender-line change:** an authorized admin may change the sender line during review, even to a more expensive line, without renewed customer consent. Reprice/recompute segments and verify sufficient credit **before** debit; if insufficient, approval/queueing must not proceed. Record previous/new line, price difference, actor, reason, and time in audit. Never change the line/path of already accepted/sent work.
8. Rejection releases the reservation; approved work proceeds under queue/send rules. No approval bypasses ACL, send window, cap, provider capability, or billing rules.

## Dispatch and ordering

- Accepted work enters the durable queue/protocol described in [SMS engine contract](sms-engine-contract.md). Urgent OTP/customer API/inquiry/financial work has a separate guaranteed lane and does not wait for a local cron or bulk backlog. Normal campaign work preserves approved/recipient order within its group; do not start the next group batch until ordering conflicts are resolved and sequential start is proven. `SKIP LOCKED` alone is not ordering.
- Sending uses the approved snapshot and attempt ID. The engine persists an attempt before the provider call; timeout after call start is `UNKNOWN`, not a trigger for blind retry. Provider failure pauses the route; no automatic failover.
- Pause/resume/cancel applies only to unsubmitted work. Already in-flight work records its outcome. Revoked line/role assignment stops unsent work and requires review; prior delivery/finance history remains.
- Emergency stop halts sending but not DLR inquiry, reports, or lawful settlement. Durable work/outbox survives Redis failure.

## Delivery reports, publication windows, and polling

### Distinct layers

- **Provider outcome layer:** raw provider code/payload/evidence, mapped normalized category where approved, attempt/reference IDs, received time. Numeric mapping is unresolved (G-06).
- **Financial layer:** applies billable/refundable/settlement rules only after a valid report and policy point; unknown stays unsettled. See [refunds and settlement](../03-finance/refunds-and-settlement.md).
- **Customer publication layer:** customer-visible summary/recipient table shows only data published at approved milestones: **15 minutes, 5 hours, and 24 hours** after provider acceptance, plus valid corrections. It is not the internal live polling view.

### Internal polling/check schedule (retained RC11 rule)

- First check **10 minutes after actual provider acceptance** (independent of campaign approval/target time).
- Non-final/undetermined statuses: check every **15 minutes** up to 24 hours.
- Unresolved items after 24 hours: check every **6 hours** from 24 to 48 hours.
- After 48 hours/2 days from the acceptance basis: automatic polling stops; the item remains open for manual/admin handling. A final recipient status stops automatic polling for that recipient, but late incoming events are still recorded.
- Polling/report handling never creates a new SMS or second debit. Retained RC11 low-load polling and capacities apply without violating published reports.

### Report validity and status independence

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

## Recipient table and customer/admin projections

- The campaign recipient table in the modal has **exactly three columns**: full recipient number | delivery status | last report. No extra eye/details column may be added; this is the explicit exception to the general last-details-column rule (UI-F04-R/F08).
- Each row is single-line at all mobile widths; date/time appears beside status to seconds (Jalali, Tehran) with no wrap; no mandatory font shrinking. The table scrolls horizontally independently if needed; the page never overflows horizontally.
- Full recipient number is shown only to the authorized owning customer with full permission or a system admin with explicit sensitive-data permission and audit; unauthorized roles see masked/no data. Touch copies the number; `null` last report displays "no report". Final personalized message remains available in the permitted details view, not as a fourth column.
- Customer counts/recipient rows use only allowed publication windows/corrections. Authorized admins can inspect internal polling/quarantine/batch traces separately.
- Export, if permitted, may expose additional authorized columns under export ACL; it does not change the three-column modal rule or add UI buttons for unauthorized users.

## End-to-end flow and tests

- Pre-invoice -> registration/reservation -> queue decision -> atomic approval -> outbox -> engine attempt -> provider -> DLR/report -> publication -> settlement/refund/ledger, with idempotency and audit at every boundary.
- Required test themes: duplicate recipient dedupe once; 30,000/30,001 boundary; empty variable rejection; 63-char/newline/opt-out boundary; 08:00/22:00 shift/warning; pattern 24h; stale revision 409; concurrent approvals; atomic rollback on injected failure; line change repricing/audit/insufficient-credit block; ordering/shared lane; unknown quarantine/no blind retry; duplicate/late DLR; six-counter mapping/filter; customer publication vs internal status; no provider/recipient leakage.
- All tests use synthetic data and simulated providers. No real sends.

## Open items

- C-04: refined plan rows already use dedupe-once; define deliberate resend flow and confirm UI occurrence wording.
- C-05/G-09: shared contact profile/notebook membership/custom field conflict semantics.
- C-10: 22:00 inclusivity, exact shifted-time warning copy.
- C-14: provisional approval defaults reviewed before commercial launch.
- G-02/G-06: provider contract, numeric status mapping, segment encoding for Latin/emoji, rate/timeout/capability facts.
- G-11: exact dispatch/preflight lead semantics, delay thresholds, polling/capacity settings, notification timing.
- G-07: ten plan rows are reconciled in the refined snapshot; owner/architect confirmation remains required before dependent implementation. P3-03 and P10-05 were reviewed as dependencies without new amendment rows.
