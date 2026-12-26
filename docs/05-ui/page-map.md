# P2-01 page and operation matrix

## Authority and status

Current scope follows ADR-0004, the conflicts register, the business requirements and the UI standards in this repository. Archive references are owner decisions, RC11 document 02 sections 2–4 and its RC8 and RC11 screen appendices, Global_UI_Standards_FA.md and domain documents 04–08. Use the family numbers to trace the source. The UI design inventory is a reconstructed draft. The operation index matched the SHA-256 of its OpenAPI reconstruction and all family links matched the UI inventory. This verifies traceability only.

The baseline matrix below is a **proposed navigation target registry**. It does not enable a route, issue a grant or authorize implementation in later phases. Do not show disabled sample links. A future menu comes from the server. It must reflect the current account, grants and feature availability, with separate authorization on each API request.

### Implemented local routes (2026-12-23 candidate on published base `a4828a9`)

- `/` — sign-in gate at the root when unauthenticated; authenticated account/diagnostics dashboard (`داشبورد` for admins with local diagnostics or `داشبورد حساب` for customers). No global session-impersonation bar; no demo sample routes.
- `/users` — admin-only support-target list for active accounts where the authenticated admin holds both `support.open` and `account.read`, excluding the actor. API-backed table with server search/filter/sort/pagination, five server-computed clickable stat cards, explicit loading/error/empty/retry states and independent row details (`جزئیات کاربر`) plus support-entry (`ورود به پنل این کاربر`) actions; the eye/details action is last in the logical RTL column and other actions precede it. Unauthorized admins and customers get no list; during an active support context the page explains that support is active and blocks further enumeration. Support entry requires a non-empty reason (≤160 chars), shows a persistent banner with masked target, denies admin-only settings/queue/targets while active, and ends via `پایان پشتیبانی` or server expiry/revocation. This is a bounded local UI slice of support access (ADR-0004); it is not full P3-05 role/grant administration and does not accept any pending row.
- `/settings` — settings hub listing ready sections and explicit under-construction sections with links back to the dashboard; `/settings/profile` is a read-only profile view of the authenticated actor's allow-listed session fields, and `/settings/account` and `/settings/notifications` show explicit under-construction cards with no inputs or writes and a link back.
- `/settings/otp` — owner-only OTP provider settings (QmSms REST v3): selects delivery mode (`pattern` default or `text` custom template), edits the login-code variable (default `verification-code`, editable), `from` line, and shows conditional fields (`pattern_id` 1891 + `format` string/object for pattern mode, or a custom `template` containing `{code}`, default `کد ورود شما: {code}`, for text mode). Requires current-password re-confirmation for sensitive changes, retains saved or edited mode-dependent values when switching modes, accepts an optional new token (empty token preserves the stored encrypted token), and never returns the token to the browser. Non-owner admins and support context see `دسترسی مجاز نیست` / API 403; customers are denied.
- **Sign out:** account menu (`منوی حساب کاربری`) -> `خروج از حساب` -> server `POST /api/v1/logout` invalidates the session before returning to sign-in; both tabs/sessions become unauthenticated; browser Back/Refresh remain logged out.
- P2-05 through P2-10 are accepted for the tested local panel path (server navigation/settings/profile, integer-rial inputs, Jalali pickers, generic table/filter/persistence, five server-computed stats cards, details modal/actions, and the isolated three-column recipient-table exception demonstrated only in the UI harness); all P3+ routes remain pending and the matrix rows below are not enabled by this local slice.

## Reading the matrix

G means limited guest flow. C means the owning customer. A means an administrator with a distinct operation grant and target scope. B means external bearer only, with no browser route. X means retired. Shared pages require separate projections. Where two routes are listed, they follow the role order, except that signed-in members share the second route on guest and member pages. The colon in a route marks a parameter. Row status applies to the proposed page. All operation IDs in the final column are blocked under D6, including the rows marked Replace or Retired.

All pages inherit loading, refreshing, success, empty, validation, forbidden, conflict, offline, maintenance, error and safe retry states. Clear protected caches when access changes. R adds read-only status and stale-data indication. L adds scoped totals, server search, filters, sort, pagination, no results and authorized details. F adds dirty form, invalid fields, submitting, saved and correction states. J adds accepted, pending, partial, uncertain, failed and complete. Never replay an uncertain mutation. Query its status first.

Reference aliases are relative to web/src/features and refer to original template files. Reuse the common shell and dialog primitives across pages. The examples are references only.

- dashboard uses `dashboard/index.tsx`
- users uses `users/components/users-table.tsx`
- tasks uses `tasks/components/tasks-table.tsx`
- account uses `settings/account/account-form.tsx`
- profile uses `settings/profile/profile-form.tsx`
- notifications uses `settings/notifications/notifications-form.tsx`
- signup uses `auth/sign-up/index.tsx`
- signin uses `auth/sign-in/index.tsx`
- forgot uses `auth/forgot-password/index.tsx`
- otp uses `auth/otp/index.tsx`

## V5 additions and gaps

| Status | Page | Role | Route | Reference | States | Data and API dependency |
|---|---|---|---|---|---|---|
| Active local | Service dashboard | Local development | `/` | dashboard | R,L | GET /api/v1/dashboard reads service checks, PostgreSQL observations and build revision. Health, ready and version are separate diagnostic reads. |
| Proposed | Customer overview | C | `/overview` | dashboard | R | Own account and verification status. Scoped summaries need new contracts. |
| Proposed | Admin overview | A | `/admin` | dashboard | R | Grant-filtered totals need separate contract. |
| Proposed | Customer administration | A | `/admin/customers` | users | LF | Search, activation and deactivation, audited restore and session revocation. New contracts required. |
| Proposed | Admin grants | A | `/admin/administrators` | users | LF | Independent permission assignment, revocation and scope changes. New contracts required. |
| Proposed | Activity audit | A | `/admin/audit` | tasks | L | Actor, target, operation, outcome, time and reason, with sensitive payloads excluded. New read contract required. |
| Proposed | Profile | C | `/settings/profile` | profile | F | Own identity fields, masked card number and private document workflow. Separate profile contract required. |
| Proposed | Sign out | C+A | Session menu action | account | F | Revoke current session. Logout-all alone is insufficient. |
| Proposed | Identity queue | A | `/admin/identity` | users | L | List, inspect private files and request correction. Existing decision inventory does not cover these reads. |

## Family and blocked-operation register

### Accounts and contacts

| Family | Status | Page | Role | Route | Reference | States | Data and dependencies | Blocked operations |
|---|---|---|---|---|---|---|---|---|
| A1-01 | Proposed | Register | G | `/sign-up` | signup,otp | F | Mobile, consent, OTP challenge | `A1_01_01`, `A1_01_02` |
| A1-02 | Proposed | Sign in | G | `/sign-in` | signin,otp | F | Login mode, limited proof, challenge | `A1_02_01`, `A1_02_02` |
| A1-03 | Proposed | Password | G+C+A | `/forgot-password + /settings/password` | forgot,account | F | Recovery proof, own credential, session revocation | `A1_03_01`, `A1_03_02`, `A1_03_03` |
| A1-04 | Proposed | Sessions | C+A | `/settings/sessions` | users | L | Own sessions and revoke-all | `A1_04_01` |
| A1-05 | Proposed | Identity | C | `/settings/identity` | profile | F | Private document upload, review state and corrections | `A1_05_01`, `A1_05_02` |
| A1-06 | Deferred | Legal entity upgrade | C | `/settings/business` | account | FJ | Eligibility and request status | `A1_06_01`, `A1_06_R01` † |
| A1-07 | Deferred | Emergency recovery | A | `/admin/recovery` | users | FJ | Recovery authority, request and evidence | `A1_07_01`, `A1_07_R01` † |
| A1-08 | Proposed | Identity review | A | `/admin/identity` | users | LF | Review queue, target files, decisions and reasons | `A1_08_01` |
| A1-09 | Retired | Organization members | X | `—` | — | — | Retired | `A1_09_01`, `A1_09_02` |
| A1-10 | Retired | Membership transfer | X | `—` | — | — | Retired | `A1_10_01` |
| A1-11 | Replace | Support context | A | `/admin/customers/:id/support` | users | F | Replace legacy impersonation with scoped audited entry | `A1_11_01`, `A1_11_02` |
| A1-12 | Proposed | Phone books | C | `/books` | users | LF | Owned notebooks, membership and custom definitions | `A1_12_01`, `A1_12_02`, `A1_12_03` |
| A1-13 | Proposed | Contacts | C | `/books/:id/contacts` | users | LF | Shared profile, notebook fields, removal | `A1_13_01`, `A1_13_02`, `A1_13_03`, `A1_13_04` |
| A1-14 | Proposed | Contact restoration | A | `/admin/contacts/restore` | users | LF | Deleted record, restore grant and target account | `A1_14_01` |
| A1-15 | Proposed | Contact import | C | `/books/:id/import` | tasks | FJ | Sample, mapping, preview, commit, row errors and progress | `A1_15_01`, `A1_15_02`, `A1_15_03`, `A1_15_R01` †, `A1_15_R02` † |
| A1-16 | Proposed | Bulk contacts | C | `/books/:id/bulk` | users | LJ | Membership copy and bulk job status or cancel | `A1_16_01`, `A1_16_02`, `A1_16_03`, `A1_16_R01` † |
| A1-17 | Proposed | Recipients | C | `/recipients` | users | LFJ | Manual, file and notebook sources, validation and frozen snapshot | `A1_17_01`, `A1_17_02`, `A1_17_03`, `A1_17_R01` † |

### Lines and pricing

| Family | Status | Page | Role | Route | Reference | States | Data and dependencies | Blocked operations |
|---|---|---|---|---|---|---|---|---|
| A2-01 | Deferred | Sender lines | C+A | `/lines + /admin/lines` | users | L | Own assignments or granted inventory | `A2_01_01`, `A2_01_02` |
| A2-02 | Deferred | Providers | A | `/admin/providers` | users | LF | Masked provider configuration | `A2_02_01`, `A2_02_02` |
| A2-03 | Deferred | Provider tests | A | `/admin/providers/:id/test` | tasks | FJ | Authorized capability test and status | `A2_03_01`, `A2_03_R01` † |
| A2-04 | Deferred | Credential rotation | A | `/admin/providers/:id/credentials` | account | FJ | Secret reference and rotation approval | `A2_04_01`, `A2_04_R01` † |
| A2-05 | Deferred | Provider health | A | `/admin/providers/:id/status` | dashboard | R | Restricted account health | `A2_05_01` |
| A2-06 | Deferred | Line assignment | A | `/admin/lines/:id/assignments` | users | LF | Assignment history and grant revocation | `A2_06_01`, `A2_06_02` |
| A2-07 | Deferred | Renewal | C | `/lines/:id/renew` | account | F | Owned line, preference and renewal quote | `A2_07_01`, `A2_07_02` |
| A2-08 | Deferred | Tariffs | A | `/admin/tariffs` | users | LF | Versioned rates and access controls | `A2_08_01`, `A2_08_02` |
| A2-09 | Deferred | Regulatory fees | A | `/admin/providers/:id/fees` | users | LF | Restricted provider fee versions | `A2_09_01`, `A2_09_02` |
| A2-10 | Deferred | Tariff assignment | A | `/admin/tariffs/assign` | users | F | Target account, effective period and rate version | `A2_10_01` |
| A2-11 | Deferred | Price preview | C | `/campaigns/quote` | account | F | Authorized line, recipient snapshot and quote expiry | `A2_11_01` |

### Campaigns and delivery

| Family | Status | Page | Role | Route | Reference | States | Data and dependencies | Blocked operations |
|---|---|---|---|---|---|---|---|---|
| A3-01 | Deferred | Campaign drafts | C | `/campaigns` | tasks | LF | Owned draft, text, sender and snapshot | `A3_01_01`, `A3_01_02`, `A3_01_03` |
| A3-02 | Deferred | Campaign preview | C | `/campaigns/:id/preview` | tasks | FJ | Quote, recipients, identity gate and submission | `A3_02_01`, `A3_02_02` |
| A3-03 | Deferred | Cancellation and resend | C | `/campaigns/:id/actions` | tasks | FJ | Pending status or distinct new draft | `A3_03_01`, `A3_03_02` |
| A3-04 | Deferred | Approval queue | A | `/admin/approvals` | tasks | L | Scope-filtered totals, masked rows and review rights | `A3_04_01`, `A3_04_02`, `A3_04_03`, `A3_04_04` |
| A3-05 | Deferred | Approval decision | A | `/admin/approvals/:id` | tasks | F | Version, reason, referral and permitted sender | `A3_05_01`, `A3_05_02`, `A3_05_03`, `A3_05_04` |
| A3-06 | Deferred | Bulk approval | A | `/admin/approvals/bulk` | tasks | LJ | Per-record authorization and outcomes | `A3_06_01` |
| A3-07 | Deferred | Campaign controls | A | `/admin/campaigns/:id` | tasks | FJ | Pause, resume or cancel unsent work | `A3_07_01`, `A3_07_02`, `A3_07_03` |
| A3-08 | Deferred | Dispatch intervention | A | `/admin/dispatch/:id` | tasks | FJ | Trace, proven outcome and route permissions | `A3_08_01`, `A3_08_02` |
| A3-09 | Deferred | Dispatch queue | A | `/admin/dispatch` | tasks | LJ | Attempts, recovery and trace | `A3_09_01`, `A3_09_02`, `A3_09_03` |
| A3-10 | Deferred | Dispatch control | A | `/admin/dispatch/control` | account | F | Pause and resume authority | `A3_10_01`, `A3_10_02` |
| A3-11 | Deferred | Delivery report | C | `/campaigns/:id/delivery` | tasks | L | Six counters, publication window and three-column recipients | `A3_11_01`, `A3_11_02`, `A3_11_03`, `A3_11_04` |
| A3-12 | Deferred | Delivery inquiries | A | `/admin/delivery` | tasks | LJ | Delivery projection and inquiry run | `A3_12_01`, `A3_12_02`, `A3_12_03` |
| A3-13 | Deferred | Refund policies | A | `/admin/refund-policies` | account | F | Effective policy, proposal and publication | `A3_13_01`, `A3_13_02`, `A3_13_03` |
| A3-14 | Deferred | Refund summary and disputes | C+A | `/campaigns/:id/refunds + /admin/disputes` | tasks | L | Own summary or scoped dispute queue | `A3_14_01`, `A3_14_02` |

### Wallet and payment

| Family | Status | Page | Role | Route | Reference | States | Data and dependencies | Blocked operations |
|---|---|---|---|---|---|---|---|---|
| A4-01 | Deferred | Wallet | C | `/wallet` | dashboard,users | L | Single spendable balance, ledger and transaction details | `A4_01_01`, `A4_01_02`, `A4_01_03` |
| A4-02 | Deferred | Charge requests | C | `/wallet/charges` | tasks | LFJ | Request amount, reference and payment state | `A4_02_01`, `A4_02_02`, `A4_02_03` |
| A4-03 | Deferred | Payment receipt | C | `/wallet/charges/:id/receipt` | profile | F | Private upload and request ownership | `A4_03_01` |
| A4-04 | Deferred | Payment review | A | `/admin/payments` | tasks | LF | Receipt, verification and decision | `A4_04_01`, `A4_04_02`, `A4_04_03` |
| A4-05 | Deferred | Adjustments and gifts | A | `/admin/adjustments` | account | F | Authorized correction, entitlement and reason | `A4_05_01`, `A4_05_02` |
| A4-06 | Deferred | Refund settlement | A | `/admin/settlements` | tasks | FJ | Entitlement, settlement and correction evidence | `A4_06_01`, `A4_06_02` |
| A4-07 | Deferred | Invoices | C | `/wallet/invoices` | users | L | Scoped invoice list, details and download rights | `A4_07_01`, `A4_07_02`, `A4_07_03` |
| A4-08 | Deferred | Payment correction | A | `/admin/payments/:id/correction` | account | F | Original transaction and compensating entry | `A4_08_01` |
| A4-09 | Deferred | Claims | A | `/admin/claims` | tasks | L | Restricted financial claims | `A4_09_01` |

### Integrations and operations

| Family | Status | Page | Role | Route | Reference | States | Data and dependencies | Blocked operations |
|---|---|---|---|---|---|---|---|---|
| A5-01 | Deferred | API access | C+A | `/developer/access + /admin/api-access` | tasks | LF | Own service request or admin decision | `A5_01_01`, `A5_01_02` |
| A5-02 | Deferred | API keys | C | `/developer/keys` | account | LF | Key issuance, masked list and revocation | `A5_02_01`, `A5_02_02` |
| A5-03 | Deferred | Patterns | C | `/developer/patterns` | tasks | LF | Pattern version, variables and approval state | `A5_03_01`, `A5_03_02`, `A5_03_03` |
| A5-04 | API only | External send | B | `—` | — | J | Bearer scope and idempotent request | `A5_04_01`, `A5_04_02` |
| A5-05 | API only | External status | B | `—` | — | R | Bearer scope and request ownership | `A5_05_01` |
| A5-06 | Deferred | Inbox | C | `/inbox` | users | L | Historical line assignment and live receive right | `A5_06_01`, `A5_06_02`, `A5_06_03` |
| A5-07 | Deferred | Inbox monitoring | A | `/admin/inbox` | tasks | LJ | Restore, sync and disputed assignment | `A5_07_01`, `A5_07_02`, `A5_07_03` |
| A5-08 | Deferred | Inbound actions | C | `/inbox/:id` | users | F | Reply preparation, contact link and blocked senders | `A5_08_01`, `A5_08_02`, `A5_08_03` |
| A5-09 | Deferred | Operational health | A | `/admin/health` | dashboard | LF | Incident list, health and acknowledgement | `A5_09_01`, `A5_09_02`, `A5_09_03` |
| A5-10 | Deferred | Maintenance | A | `/admin/maintenance` | account | F | Authorized operational stop controls | `A5_10_01` |
| A5-11 | Deferred | Reports | C+A | `/reports + /admin/reports` | tasks | LF | Permitted reports, saved filters and admin schedules | `A5_11_01`, `A5_11_02`, `A5_11_03` |
| A5-12 | Deferred | Exports | C+A | `/exports + /admin/exports` | tasks | LJ | Export jobs, status, download ACL and cancellation | `A5_12_01`, `A5_12_02`, `A5_12_03`, `A5_12_04` |
| A5-13 | Deferred | Notifications | C+A | `/notifications` | notifications | LF | Own feed, read state and preferences | `A5_13_01`, `A5_13_02`, `A5_13_03` |
| A5-14 | Deferred | Announcements | A | `/admin/announcements` | notifications | LF | Template versions and audience | `A5_14_01`, `A5_14_02` |
| A5-15 | Deferred | Preferences and terms | G+C+A | `/terms + /settings` | profile | F | Public config only for guest, own settings and acceptance for members | `A5_15_01`, `A5_15_02`, `A5_15_03` |
| A5-16 | Deferred | System settings | A | `/admin/settings` | account | F | Versioned configuration and release policy | `A5_16_01`, `A5_16_02` |
| A5-17 | Deferred | Archive | A | `/admin/archive` | users | L | Retention filter, masked records and authorized retrieval | `A5_17_01`, `A5_17_02` |

## Exceptions and acceptance checks

- Of the 159 blocked operations, 151 have text references and eight marked † are later candidates. Only two grant bindings were explicit in the legacy review. Confirm wire schemas, ownership, per-operation grants, limits, failure handling and idempotency before approval. No legacy endpoint is enabled by this matrix.
- A1-09 and A1-10 have no replacement. In A3-11 the fourth operation is an obsolete organization listing and stays retired. The first three refer to the customer's own campaign. In A1-11 reject identity substitution. Use the separate, time-limited and auditable support session in ADR-0004. Entry, exit, expiry and immediate revocation require new contracts.
- A1-06 and A1-07 require explicit eligibility and recovery policy. A1-03 needs a proof-bound password reset completion. Limit OTP failures to three. File access requires current authorization. Keep financial operations and sending gated on full document approval. Real identity data requires approved retention and verification controls.
- A1-12 through A1-17 require account-scoped Iranian numbers, shared core profiles, membership-specific custom values, preview and conflict choices for XLSX, CSV and TXT, and immutable unique recipients. Add missing membership, snapshot and import-error contracts. Reject cross-account IDs and copied download links.
- A2 through A5 describe dependencies only. Do not begin later modules. Never expose restricted provider costs. Show single-balance wallet events in integer rial, retain seven-day gift provenance and keep unapproved funding and refund rules blocked. No separate financial report page. For A5-06 require historical line ownership plus current receive permission. For A5-12 recheck authorization at download.
- Each mixed-role family must test owner, unrelated account, authorized admin, revoked admin and unauthenticated requests. Only the authorized subset may succeed. Test delayed responses across scope switches, status recovery without resubmission, accessible focus return and the approved six responsive widths.
