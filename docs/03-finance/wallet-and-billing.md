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
- **Balances:** separate **cash** and **gift/promotional** credit sources at minimum, with a spendable total subject to active eligibility. Customer UI shows current cash balance, current gift balance, and current total balance from current snapshots, not filtered sums. Gift expiry/use priority and mixed-source spending order remain open (C-06, G-10).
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
7. Payment reports provide server-filtered/sorted searchable lists and authorized Excel/PDF export. Accounting/tax invoice format, legal requirements, bank verification methods, file type/size limits, and whether a bank-card field is required remain open (G-10, G-11).

## Gifts, offers, and plan/panel purchase

- **Panel purchase gift:** after a confirmed successful panel purchase, a cash gift applies once per same panel. Base gift value is editable by authorized admin configuration and excluded from this public doc.
- **Free-plan gift:** after identity approval, the free-plan gift applies under the approved eligibility rule. It is distinct from the panel-purchase gift and from the old RC11 single KYC "offer" model (C-06).
- **No quota conversion:** gifts are rial wallet credit, not converted into an SMS-count quota.
- **Idempotency/abuse:** partial KYC, repeated approval, two concurrent sessions, or repeated purchase confirmation must not double-issue a gift. Gift eligibility, expiry, usage priority, funding source, and multiple-panel behavior remain open and must be settled before commercial launch.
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
- Totals, details, wallet balance, and ledger must reconcile. Any UI aggregation never alters financial records. See [UI and UX standards](../05-ui/ui-and-ux-standards.md) for layout details; [refunds and settlement](refunds-and-settlement.md) is canonical for settlement/refund rules.

## Open financial items

- G-02: D6 commercial contract/approved provider tariff and plan catalog.
- G-06: provider cost granularity, numeric delivery mapping, provider contract/rate behavior.
- G-10: tax/invoice/legal accounting treatment, payment/bank verification, KYC retention, exact plan/gift configuration.
- C-06/G-10: gift expiry/funding/use priority/multiple panels and whether any old offer survives.
- C-12/G-11: no-negative rule for any internal system account, parameters/bounds.
- G-13: backup/restore/security evidence; G-16: independent review. No live financial operation or acceptance is claimed.
