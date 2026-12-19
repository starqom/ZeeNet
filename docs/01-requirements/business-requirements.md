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
- Detailed wallet, ledger, tariff, reservation, settlement, and refund rules live in [wallet and billing](../03-finance/wallet-and-billing.md) and [refunds and settlement](../03-finance/refunds-and-settlement.md).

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
- Details of campaign messaging, segment boundaries, polling, and report states are in [campaign and messaging rules](../04-sms-engine/campaign-and-messaging-rules.md).

## Delivery, inbox, patterns, and customer API

- Delivery status, financial settlement, and customer publication are separate concerns. A delivery report never creates a new SMS or a second debit. Unknown/pending outcomes are never treated as definitive failure or automatic refund. Customer-visible delivery reports use the approved 15-minute / 5-hour / 24-hour publication schedule and valid corrections; internal polling is separate.
- Billable outcomes per owner decision: delivered to handset, delivered to operator, and not delivered to handset. Other definitive outcomes are refundable; pending/unknown remain unsettled; the provider numeric mapping is unresolved. See [refunds and settlement](../03-finance/refunds-and-settlement.md).
- Inbound messages belong to the line owner/ACL in effect for the assignment period; ambiguous late messages enter an admin review queue, not a random customer inbox. Inbound receipt is free to the customer, default polling interval is 1 minute, and provider webhook is used where supported. Reply messages pass through normal pricing/approval rules.
- Patterns are private to the customer; there is no public pattern catalog. Pattern creation is free, direct edits preserve history, and provider capability must be verified. Pattern sends are allowed 24 hours.
- Customer API activation requires an admin-approved request. Each customer may have only one active API key, valid for at most one year; there is no IP allowlist restriction and no special per-request quota beyond general capacity/security limits. Pattern mode is the default; free-text operation requires explicit permission and never bypasses campaigns, caps, pricing, or approval rules. The raw key is never written to logs or persistent reports and must not remain recoverable after issuance. Public API documentation covers public capabilities; authenticated-only features require login.
- Inbox, pattern, API, monitoring, and export rules are detailed in [inbox and monitoring](../04-sms-engine/inbox-and-monitoring.md).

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
