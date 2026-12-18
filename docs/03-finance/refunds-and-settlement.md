# Refunds and Settlement

## Purpose and precedence

This document is the canonical rule set for campaign reservations, financial settlement per recipient, refunds, and reconciliation. Current owner decisions replace older RC11 rules where they conflict; older rules that are not superseded remain inputs, subject to D6/provider contracts and evidence.

**Primary sources:** `owner-decisions/DECISIONS_FA_0.1.6.2.md`, `rc11-final/03_ZeeNet_SMS_Engine_and_Monitoring_Core_FA.md`, `rc11-final/06_ZeeNet_Domain3_Campaigns_and_Approvals_FA.md`, `rc11-final/07_ZeeNet_Domain4_Wallet_Refunds_Payments_FA.md`.

**Archive-only:** numeric provider delivery-code defaults and illustrative commercial/rate examples in the raw RC11 sources are not active rules and are not copied here. Provider numeric mapping remains unresolved (C-13, G-06).

## Reservation and settlement lifecycle

The active owner model is reserve-at-registration, settle-per-recipient. It supersedes the older RC11 position that nothing is reserved or debited before admin approval (C-08).

| Stage | Financial action | Rules and evidence |
|---|---|---|
| Campaign registration | Reserve required credit for the submitted revision using the then-current cost snapshot and wallet rules | Reserve cannot create a negative balance; insufficient credit stops submission; reservation, business state, and durable outbox/records commit atomically; idempotent under duplicate submission |
| Edit before decision | Editing creates a new revision | Old revision reservation/decision cannot be reused silently; old revision must be superseded/released under the approved revision policy so two competing revisions cannot double-reserve or double-spend |
| Rejection or cancellable cancellation | Release the reservation for unsubmitted work | Only unsubmitted/cancellable quantity is released; already submitted/in-flight work is resolved by outcome rather than blind release; release is idempotent |
| Admin approval | Atomically reprice if needed, verify sufficient credit, finalize debit/reservation state, freeze recipient snapshot/outbox | First valid approval wins; decision on stale revision rejected (409 semantics); invalid/insufficient credit blocks approval; admin sender-line change allowed without customer re-consent only after repricing/audit; no duplicate debit |
| Dispatch/submission | Accepted work remains financially covered by reservation/debit while outcome is pending | Dispatch occurs only after commit; no DB lock during provider I/O; persist attempt before external call |
| Valid outcome | Settle per recipient under the campaign's versioned policy | Billable outcomes consume the corresponding reserved/debited amount; refundable outcomes create a refund back to the original source; unknown remains unsettled |
| Unknown/pending | Do not settle as failure or refund automatically | Keep reserved/unsettled, quarantine/inquire/reconcile, and route unresolved cases to admin review under the original policy snapshot |
| Cancellation/emergency stop | Stop unsent work | Cancellation/pause affects only unsubmitted work; stop sending does not stop inquiry, valid reporting, or lawful settlement; in-flight status is recorded |

Mechanics not fully specified by the owner — such as how a reservation is adjusted upward when an admin line change increases cost, mixed-revision reservation handling, and exact release timing — must be defined and tested before implementation; they may not violate no-negative-balance, first-valid-decision, or zero-duplicate-effect invariants.

## Billable and non-billable outcomes

Current owner product decision:

| Outcome category | Financial treatment | Notes |
|---|---|---|
| Delivered to handset | **Billable** | Only after a valid report/evidence under the policy; no refund merely for later status noise |
| Delivered to operator | **Billable** | Billable per owner decision even if not delivered to handset; exact provider mapping required |
| Not delivered to handset | **Billable** | Billable per owner decision; do not assume this category is automatically refunded |
| Other definitive outcome | **Refundable** (return to original source) | Refund only after a valid report and the policy's settlement point; unknown/ambiguous mapping is not definitive |
| Pending / unknown / unrecognized code | **Not settled** | Remains reserved/held/quarantined; may be resolved later by valid evidence under the original campaign policy snapshot |

- The provider numeric-code mapping to these categories is unresolved (C-13, G-06). Until an approved provider catalog/contract maps a code, store raw provider data/evidence and route ambiguous or unknown codes to manual review; do not hard-code legacy numeric defaults (for example, old no-refund defaults or one-off code exceptions).
- A report or DLR is evidence only. It never creates a new SMS, a new send attempt, a second debit, or a provider call.
- **Valid report rule:** the refund/settlement decision requires a valid provider report and reaching the applicable policy settlement point. Invalid, duplicate, late, contradictory, or regressive reports must not undo a valid outcome or regress status. Valid late evidence is still processed under the original campaign's frozen policy snapshot.

## Refund destination and allocation

- **Current owner rule:** a refund returns to the **same original source** (cash to cash, gift to gift). The older RC11 all-refunds-to-cash rule is superseded (C-07).
- Refund source bucket must be attributable to the original funding of the affected reservation/debit, including mixed cash/gift campaigns. The deterministic allocation order and whether expired gift rules affect destination remain open; until approved, the system must preserve source attribution and avoid inventing a conversion.
- Refunds are idempotent and per recipient occurrence/effect. Duplicate or replayed events cannot add extra credit; each refund carries the original campaign, recipient/event, policy/version reference, source bucket, amount, and unique economic effect ID.
- Returned amounts follow ledger immutability: refund rows and any compensating correction are separate entries, never edits/deletes of prior entries.
- Refunds never create negative balance effects on the customer's wallet and never allow cash withdrawal/transfer between customers.

## Refund policy hierarchy and versioning

Retained RC11 refund-rule hierarchy, used only with approved provider catalog data:

1. Provider + provider account + specific line + status
2. Provider + provider account + line contract group + status
3. Provider + provider account + line billing type + status
4. Provider + provider account + status
5. Provider + status
6. Missing rule or unknown code → **hold and manual review**, not automatic refund or billable settlement

Rules:

- A policy version is selected and frozen per campaign/revision; later rules, tariffs, or provider catalog updates do not change its lifetime. Repricing/line-change creates an explicit new price calculation but must not rewrite historical policy snapshots for completed campaigns.
- Exact provider codes/categories, line groups, settlement points/timing (for example when operator-delivered becomes final, when a late report can still change a result), and manual-review authority are open pending D6/G-06 and owner approval.
- Provider/account/line identity and purchase/margin remain internal. Customer-facing refund reasons must be clear without leaking provider details.

## Reporting timeline versus financial settlement

- Customer delivery-report publication schedule: valid reports published at **15 minutes, 5 hours, and 24 hours** after provider acceptance (retained RC11 rule). Internal polling/check schedule is separate: first check 10 minutes after actual provider acceptance, then every 15 minutes for non-final statuses up to 24 hours, every 6 hours from 24 to 48 hours, then automatic polling stops and manual/admin handling takes over. Final recipient status stops automatic polling, but incoming late events are still recorded.
- Delivery-report timing does **not** automatically determine financial settlement or refunds. A campaign's versioned refund policy determines the settlement point and handling of late evidence. Unknown/pending items remain outstanding and visible to authorized admins until resolved.
- Public/customer view uses only permitted publication data and valid corrections; internal status snapshots may show more to authorized admins. Neither view changes financial state directly.

## Aggregated refund row and ledger consistency

- Customer wallet ledger and admin aggregate view show at most **one aggregated refund row** per stable key: wallet/billing account + campaign + refund summary kind (see [wallet and billing](wallet-and-billing.md) and [UI and UX standards](../05-ui/ui-and-ux-standards.md)).
- The first aggregate row is created only after a valid financial effect commits. Each valid subsequent settlement updates the aggregate row in the settlement transaction: definite cash/gift totals, count of included recipient effects without double-counting, first/last settlement times, version.
- Replayed/duplicate settlement events must not increment totals or counts. The aggregate row is a projection only: underlying ledger settlements, recipient effects, and compensating documents remain immutable, independent, and available under audit AC/segregated ACL.
- Period filters use the valid economic effect time, not the aggregate row's last-updated time; total amounts vs period amounts must be clearly distinguished. Aggregate details must reconcile to ledger, reservation, debit, and refund totals.

## Failure, concurrency, and reconciliation

- Concurrent registration/approval/cancel/refund requests for the same wallet/revision must be serialized by DB constraints/transactions without holding locks across provider I/O; only one valid effect commits.
- Crash/failure injection between reserve, approval/debit, outbox write, dispatch, and settlement must never leave a debit without durable work, accepted work without coverage, or duplicate refund/credit.
- On recovery after DB failure: stop egress, invalidate prior processor generation/leases, reconcile accepted work, attempts, provider outcomes, reservation/ledger, and outbox, and quarantine unknown items before resuming. Lease expiry is not permission to resend or refund.
- Provider failure pauses the route and allows non-sending health probes; automatic provider failover is forbidden. Explicit re-route must happen before send with duplicate-risk checks; never retry ambiguous sends blindly.
- Admin reconciliation tools must support assigning reason/owner, resolving unknown/ambiguous items, and recording corrective versions; resolution is audited and permission-gated. No manual resolution may bypass ledger/idempotency invariants.
- Test requirements include repeated/late/out-of-order reports, concurrent cancellation/approval, crash points, duplicate settlement, mixed cash/gift refunds, and unknown-quarantine scenarios (P5-07, P6-11, LB-A02/A04, P10 fault tests).

## Open items

- C-13/G-06: provider numeric mapping, exact policy hierarchy data, line contract groups/billing types, admissibility of late evidence, and settlement timestamps.
- C-07/G-10: mixed cash/gift refund allocation, expired gift treatment, tax/fee effects of refunds, invoice/accounting treatment.
- C-08: exact reservation adjustment/release rules for revisions and admin line changes.
- C-12: whether any internal system account may ever go negative (default: no).
- G-11/G-13: policy version activation, reconciliation SLAs/limits, backup/restore evidence; G-16: independent acceptance.
