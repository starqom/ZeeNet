# Wallet and Billing

## Purpose, precedence, and sensitivity

This document defines the current wallet, ledger, top-up, tax, gift, plan/panel purchase, and tariff/pricing rules for ZeeNet V5. Current owner decisions supersede older RC11 financial rules where they conflict. Because raw owner decisions contain exact plan prices and gift values, those values are intentionally excluded here and remain archive-only.

**Primary sources:** `owner-decisions/DECISIONS_FA_0.1.6.2.md`, `rc11-final/05_ZeeNet_Domain2_Providers_Lines_Tariffs_Pricing_FA.md`, `rc11-final/07_ZeeNet_Domain4_Wallet_Refunds_Payments_FA.md`.

Nothing in this document is implemented or approved for live financial operation. D6 commercial contracts, legal/accounting confirmation, real payment integration, and independent evidence remain required (G-02, G-10, G-16).

## Money and rounding rules

- **Unit:** integer Iranian rial (IRR). No decimals, no تومان unit in operational fields/UI unless explicitly converted for display by an approved rule, and no floating-point arithmetic or JavaScript `Number` for money.
- **Transport:** API/DTO/event amounts use exact integer/decimal strings; financial calculations use decimal arithmetic. UI input/display follows [UI and UX standards](../05-ui/ui-and-ux-standards.md) (`MoneyInput`/`MoneyDisplay`, thousands separators, suffix rial).
- **Charge tax formula (current owner rule):**
  - Customer payment amount is the gross amount entered in rial.
  - Net wallet credit = `floor(payment * 10 / 11)` in integer rial (round down).
  - The difference (`payment - net credit`) is recorded as tax.
  - The formula and effective version are stored with the transaction; historical charges are not recalculated under a later setting.
- **Per-recipient pricing rounding (retained RC11 input unless D6 changes it):** compute all decimal cost components and page counts per recipient, then round that recipient's total upward once to integer rial; campaign total is the sum of recipient integer amounts. No intermediate binary float.
- **Panel purchase:** one-time and **tax-free**. The charge-tax formula applies to wallet top-ups, not to panel purchase.
- **Panel upgrade:** provisional default is purchase of the destination plan at its full price; no prorated difference or upgrade discount exists unless a new owner decision creates one (C-14).
- **No negative balance:** customer wallets and operations may never go negative. Insufficient credit stops financial/sending operations before they commit.

## Wallet model

- **Ownership:** each customer account has one wallet/billing identity. Legacy organization/subuser/shared-wallet or Act-As wallet projections are removed from the active product model (C-03, G-08). Wallet/report queries remain scoped to the owning customer or authorized admin.
- **Creation and activation:** a wallet is created with the account (RC11 retained/P5-01), independent of KYC completion, so financial history and state exist; however, real charging, sending, gifts, and panel purchase follow the owner lifecycle after document review. No financial entitlement or real credit is activated from an incomplete KYC state.
- **Balances:** one wallet balance, also called credit. Track gift issuance internally for seven-day expiry. Never expire ordinary deposits. See [ADR-0004](../02-architecture/adr-0004-local-account-boundaries.md).
- **No cash-out/transfer:** customer-to-customer credit transfer and cash withdrawal to a bank account are forbidden (retained RC11 rules). Refunds return to the original wallet source (cash or gift), never automatically converted to cash (C-07).
- **Inactive account:** spending stops for disabled/inactive accounts, while historical balance/ledger and valid refund processing are preserved. Historical financial records are never deleted when account status changes.
- **Negative internal/system account:** customer negative balance is forbidden. The old RC11 "mother account" exception for OTP/system fallback is not confirmed for V5; default is **no negative balance** for any account until an explicit owner exception is approved (C-12).

## Immutable ledger and idempotency

- Every economic event (top-up credit, tax, gift credit, campaign reservation/debit/settlement/release, refund, line purchase/rental, service purchase, permitted adjustment, correction) is recorded in an append-only ledger with:
  - a unique economic effect ID;
  - owning wallet/billing identity, source bucket (cash/gift), direction, integer amount, effective time, reason/type, reference to business object (campaign, recipient event, payment request, refund, etc.);
  - idempotency key bound to account/scope + operation + canonical input hash;
  - status/version/audit metadata.
- **No edits/deletes:** posted ledger rows are immutable. Corrections/adjustments are separate compensating entries linked to the original; they do not overwrite history.
- **Duplicate-safe:** retries, concurrent requests, double-clicks, duplicate payment verification, duplicate/out-of-order delivery events, and replayed jobs must produce at most one economic effect. Same idempotency key with different input is rejected. Unique DB constraints enforce this under concurrency.
- **Consistency:** business state, reservation/ledger effect, and durable outbox record are written in the same short PostgreSQL transaction; success is returned only after commit. No DB lock is held across external network calls.
- **Balance reconstruction:** balances/statements must reconcile to the immutable ledger; aggregated UI rows must not double-count underlying ledger or settlement documents.
- **Admin corrections:** require separate permission, reason, safe before/after audit, and a linked ledger entry. Financial access and correction actions are audited and tested for unauthorized access.

## Wallet top-up (card-to-card) flow

1. Customer submits a top-up request with declared payment amount, tracking/reference data, and a private receipt file. The UI distinguishes **declared amount** (customer-entered), **verified actual amount** (admin-confirmed), and **net credit** after tax; it must not imply credit before verification.
2. Upload validates file type/size/content; receipt files are private, stored outside web root, and accessible only to the owning customer and authorized admins.
3. Authorized admin reviews and verifies the actual received amount (synthetic-only until real bank/payment authorization exists). If rejected, the request is marked rejected with reason; no credit is added.
4. On approval, in one transaction: record verified actual amount, compute net credit `floor(actual * 10 / 11)` and tax difference, credit the wallet's cash bucket, record ledger/tax entries, mark the request approved, and write notification/outbox records. Repeated approval or duplicate callbacks cannot credit twice.
5. In-panel notification is created after approval/rejection. Optional SMS notification is customer-funded and subject to credit/eligibility rules; payment success does not depend on SMS or PDF generation. Failed notifications are tracked independently.
6. Receipts/invoices are private to the customer and authorized admins; no sensitive bank data, purchase cost, or profit is exposed in unauthorized reports/exports.
7. Payment reports provide server-filtered/sorted searchable lists and authorized Excel/PDF export. Accounting/tax invoice format, legal requirements, bank verification methods, file type/size limits, and retention remain open (G-10, G-11).

## Gifts, offers, and plan/panel purchase

- **Panel purchase gift:** after a confirmed successful panel purchase, a cash gift applies once per same panel. Base gift value is editable by authorized admin configuration and excluded from this public doc.
- **Free-plan gift:** after identity approval, the free-plan gift applies under the approved eligibility rule. It is distinct from the panel-purchase gift and from the old RC11 single KYC "offer" model (C-06).
- **No quota conversion:** gifts are rial wallet credit, not converted into an SMS-count quota.
- **Idempotency/abuse:** partial KYC, repeated approval, two concurrent sessions, or repeated purchase confirmation must not double-issue a gift. Allocation and funding source remain open and must be settled before commercial launch.
- **Old "offer" model:** RC11 temporary/tariff-based offer sizing, expiry, and refund-to-cash rules are superseded or open; do not implement them as active rules without a new owner decision.

## Tariffs, plans, pricing, and campaign cost snapshots

### Tariff inputs

- Provider purchase rates/cost and internal margin are restricted internal data, visible only to authorized super-admin-level admins. Customers and ordinary admins see only allowed sale tariffs and sender-line information. Provider identity/account/route is never disclosed to customers.
- Tariff versions are editable/versioned with effective timestamps; adjacent time boundaries must apply exactly one correct version. Historical prices are never rewritten.
- Ordinary lines use the editable tariff table. A special-tariff line may define an integer-rial override. If an override is final-price-inclusive, regulatory fees/coefficients are not applied again; if it is a base subject to coefficients, the version must state that explicitly.
- Retained RC11 pricing mechanics, unless D6/provider contract changes them:
  - prices apply per page/segment (Persian boundary 63 characters + newline + opt-out token after variable/footnote expansion; Latin/emoji require provider confirmation);
  - regulatory fee per page is applied at the defined base step before coefficients, never twice for a multi-page message (current owner text requires editable tariffs and optional override; exact fee/coefficient model is a D6/config decision);
  - at least one Persian character selects the Persian tariff group; operator/tariff class is inferred from phone prefix only, not live number-portability lookup;
  - no volume-tier discount calculation is active unless a later owner decision introduces it;
  - sales below purchase/completed cost are forbidden, including by senior admins; every plan assignment/exception and campaign approval checks the floor;
  - only authorized admins create/publish new rates; sensitive changes require audit and, where specified, second senior-admin approval.
- Exact rates, coefficients, fees, plan prices, gift values, provider costs, and margins are archive-only or secured operator configuration. They must be entered as versioned settings before commercial launch and are not present in this repository.

### Campaign cost snapshot and reprice

- A registered campaign freezes its cost snapshot under the then-current tariff/policy versions. Later tariff/version changes do not silently reprice an existing revision.
- During review, an authorized admin may change the sender line without customer re-consent. Before debit/approval the system must recompute price/page count based on the new line, verify sufficient credit, and record old line, new line, price delta, actor, reason, and timestamp in audit. If credit is insufficient, approval cannot proceed. Already accepted/sent routes are never rewritten.
- Price pre-invoice display must show recipient count, segment count, cost components, and final amount with the rate version, and must not debit merely by being viewed. Any effective change to text, line, or recipients requires a fresh valid quote (P4-06).
- Pre-invoice/approval calculations must be deterministic and match the final ledger debit; discrepancies block commit.

## Provider/line account funds and internal costs

- Provider account credit/balance is an internal operational metric managed by authorized admins; it is not a customer wallet. Provider balance is displayed as integer rial with last-check time; stale data is not labeled "current balance". Balance checks default to a configurable interval (RC11 default 15 minutes) plus manual check. Low-balance/connection/auth alerts go to authorized admins.
- Provider/account costs and profit are visible only to super-admin-level admins, including internal provider reports and exports. Any customer-facing API, error, table, filter, or export exposing them is a defect.
- Line rental/activation or other service charges are debited from the customer wallet under the applicable product rules, with separate ledger references from SMS costs. The current owner has not specified a line-rental business model in detail; do not invent one beyond retained/configured rules.

## Wallet UI and reporting obligations

- Customer wallet and financial ledger are a **single page** ("Wallet and Financial Ledger"); the separate campaign-financial report page is removed/redirected to this page with a permitted filter. Existing report/invoice/archive/ledger/export/API capabilities are preserved, not deleted.
- Exactly five subject-matter statistic cards appear in one horizontal row: current cash balance, current gift balance, current total balance, period debit total, period credit total. Three balances come from current snapshots, not filtered row sums. Directions are shown clearly as debit (−) and credit (+), with distinct reasons; direction labels are not themselves ledger types.
- The ledger table lists allowed identifiers, type/direction, description/reason, signed rial amount, effective/created/last-changed timestamps where permitted, reference, actions, and details button in the last logical column (left in RTL). Row-level access is enforced server-side.
- **Campaign refund aggregated row:** customer ledger and admin aggregate view show at most one row per stable key (wallet/billing account + campaign + refund summary kind). New valid settlement updates that row's definite cash/gift totals, count of included recipients without double-counting, first/last settlement, and version inside the settlement commit. First creation occurs only after a valid financial effect; replay adds nothing. Underlying settlement/occurrence/compensating documents remain immutable and separately accessible under audit ACL; there is no physical merge/deletion.
- Totals, details, wallet balance, and ledger must reconcile. Any UI aggregation never alters financial records. See [UI and UX standards](../05-ui/ui-and-ux-standards.md) for layout details; [refunds and settlement](wallet-and-billing.md#consolidated-refunds-and-settlement) is canonical for settlement/refund rules.

## Open financial items

- G-02: D6 commercial contract/approved provider tariff and plan catalog.
- G-06: provider cost granularity, numeric delivery mapping, provider contract/rate behavior.
- G-10: tax/invoice/legal accounting treatment, payment/bank verification, KYC retention, exact plan/gift configuration.
- C-06/G-10: gift funding and consumption allocation.
- C-12/G-11: no-negative rule for any internal system account, parameters/bounds.
- G-13: backup/restore/security evidence; G-16: independent review. No live financial operation or acceptance is claimed.

## Consolidated Refunds and Settlement

<a id="consolidated-refunds-and-settlement"></a>

Retained requirements; all original authority boundaries remain unchanged.  [Original version before consolidation](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/03-finance/refunds-and-settlement.md).

### Purpose and precedence

This document is the canonical rule set for campaign reservations, financial settlement per recipient, refunds, and reconciliation. Current owner decisions replace older RC11 rules where they conflict; older rules that are not superseded remain inputs, subject to D6/provider contracts and evidence.

**Primary sources:** `owner-decisions/DECISIONS_FA_0.1.6.2.md`, `rc11-final/03_ZeeNet_SMS_Engine_and_Monitoring_Core_FA.md`, `rc11-final/06_ZeeNet_Domain3_Campaigns_and_Approvals_FA.md`, `rc11-final/07_ZeeNet_Domain4_Wallet_Refunds_Payments_FA.md`.

**Archive-only:** numeric provider delivery-code defaults and illustrative commercial/rate examples in the raw RC11 sources are not active rules and are not copied here. Provider numeric mapping remains unresolved (C-13, G-06).

### Reservation and settlement lifecycle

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

### Billable and non-billable outcomes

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

### Refund destination and allocation

- **Current owner rule:** a refund returns to the **same original source** (cash to cash, gift to gift). The older RC11 all-refunds-to-cash rule is superseded (C-07).
- Refund source bucket must be attributable to the original funding of the affected reservation/debit, including mixed cash/gift campaigns. The deterministic allocation order and whether expired gift rules affect destination remain open; until approved, the system must preserve source attribution and avoid inventing a conversion.
- Refunds are idempotent and per recipient occurrence/effect. Duplicate or replayed events cannot add extra credit; each refund carries the original campaign, recipient/event, policy/version reference, source bucket, amount, and unique economic effect ID.
- Returned amounts follow ledger immutability: refund rows and any compensating correction are separate entries, never edits/deletes of prior entries.
- Refunds never create negative balance effects on the customer's wallet and never allow cash withdrawal/transfer between customers.

### Refund policy hierarchy and versioning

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

### Reporting timeline versus financial settlement

- Customer delivery-report publication schedule: valid reports published at **15 minutes, 5 hours, and 24 hours** after provider acceptance (retained RC11 rule). Internal polling/check schedule is separate: first check 10 minutes after actual provider acceptance, then every 15 minutes for non-final statuses up to 24 hours, every 6 hours from 24 to 48 hours, then automatic polling stops and manual/admin handling takes over. Final recipient status stops automatic polling, but incoming late events are still recorded.
- Delivery-report timing does **not** automatically determine financial settlement or refunds. A campaign's versioned refund policy determines the settlement point and handling of late evidence. Unknown/pending items remain outstanding and visible to authorized admins until resolved.
- Public/customer view uses only permitted publication data and valid corrections; internal status snapshots may show more to authorized admins. Neither view changes financial state directly.

### Aggregated refund row and ledger consistency

- Customer wallet ledger and admin aggregate view show at most **one aggregated refund row** per stable key: wallet/billing account + campaign + refund summary kind (see [wallet and billing](wallet-and-billing.md) and [UI and UX standards](../05-ui/ui-and-ux-standards.md)).
- The first aggregate row is created only after a valid financial effect commits. Each valid subsequent settlement updates the aggregate row in the settlement transaction: definite cash/gift totals, count of included recipient effects without double-counting, first/last settlement times, version.
- Replayed/duplicate settlement events must not increment totals or counts. The aggregate row is a projection only: underlying ledger settlements, recipient effects, and compensating documents remain immutable, independent, and available under audit AC/segregated ACL.
- Period filters use the valid economic effect time, not the aggregate row's last-updated time; total amounts vs period amounts must be clearly distinguished. Aggregate details must reconcile to ledger, reservation, debit, and refund totals.

### Failure, concurrency, and reconciliation

- Concurrent registration/approval/cancel/refund requests for the same wallet/revision must be serialized by DB constraints/transactions without holding locks across provider I/O; only one valid effect commits.
- Crash/failure injection between reserve, approval/debit, outbox write, dispatch, and settlement must never leave a debit without durable work, accepted work without coverage, or duplicate refund/credit.
- On recovery after DB failure: stop egress, invalidate prior processor generation/leases, reconcile accepted work, attempts, provider outcomes, reservation/ledger, and outbox, and quarantine unknown items before resuming. Lease expiry is not permission to resend or refund.
- Provider failure pauses the route and allows non-sending health probes; automatic provider failover is forbidden. Explicit re-route must happen before send with duplicate-risk checks; never retry ambiguous sends blindly.
- Admin reconciliation tools must support assigning reason/owner, resolving unknown/ambiguous items, and recording corrective versions; resolution is audited and permission-gated. No manual resolution may bypass ledger/idempotency invariants.
- Test requirements include repeated/late/out-of-order reports, concurrent cancellation/approval, crash points, duplicate settlement, mixed cash/gift refunds, and unknown-quarantine scenarios (P5-07, P6-11, LB-A02/A04, P10 fault tests).

### Open items

- C-13/G-06: provider numeric mapping, exact policy hierarchy data, line contract groups/billing types, admissibility of late evidence, and settlement timestamps.
- C-07/G-10: mixed cash/gift refund allocation, expired gift treatment, tax/fee effects of refunds, invoice/accounting treatment.
- C-08: exact reservation adjustment/release rules for revisions and admin line changes.
- C-12: whether any internal system account may ever go negative (default: no).
- G-11/G-13: policy version activation, reconciliation SLAs/limits, backup/restore evidence; G-16: independent acceptance.
