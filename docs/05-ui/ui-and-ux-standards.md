# UI and UX Standards

## Authority, current direction, and exclusions

This document is the canonical UI/UX rule set for ZeeNet V5 web/PWA/native shells. It refines owner UI standards and the template-first contract into public-safe English. It does not claim any UI was built or accepted.

**Primary sources:** `owner-decisions/DECISIONS.md`, `owner-decisions/DECISIONS_FA_0.1.6.2.md`, `owner-decisions/docs_addendum/09_Template_First_FA.md`, `rc11-final/Global_UI_Standards_FA.md` (UI-F01..UI-F08, except clauses superseded by current owner decisions), `rc11-final/UI_Design_RC11.json` (reconstructed draft, domain reference only), `rc11-final/Version_Design_RC11.json` (reconstructed draft), `rc11-final/skills-design/django-expert/SKILL.md` (historical provenance only; not a UI authority).

Current owner direction:

- **Web first**, Android only after web approval; PWA and Windows packaging follow later V5 phases. Light interface matching the owner's blue/purple sample with **Vazirmatn** font; final logo comes later. Assets/fonts must be locally licensed and bundled; no external unlicensed assets.
- **Theme scope (C-16):** light UI is the agreed direction. Preserve the upstream theme mechanism, but dark-mode acceptance or any palette/radius/shadow/density/contrast/menu-width/breakpoint change requires an explicit owner decision; do not claim dark-mode acceptance.
- **Superseded rules:** `Global_UI_Standards_FA.md` line 39 containing illustrative test amounts is archive-only and excluded. UI-F04-R/counting language that counted intentional duplicate occurrences is superseded by the owner's duplicate-recipient-once rule (C-04). Legacy organization/subuser/Act-As projections are not active (C-03). RC11 UI_Design/Version JSON are reconstructed drafts, not approved specs.
- Exact plan prices, gift values, provider rates/costs, illustrative UI test amounts, raw screenshots, and private data never enter this repository.

## UI-BASE-01 — template-first contract

**Pinned upstream source:** `satnaing/shadcn-admin`, tag/version `v2.2.1`, commit `0217f8cb73af66f3cbf4141d5e0d00e1c5c30434`.

### Source provenance and seeding

- `web/` must be the actual upstream application source (React/TypeScript/Vite/TanStack and its existing shell/routes/components), not a lookalike, new Vite/React/Next shell, or shadcn component reimplementation. Keep the same shell/menu/header/content/table/form/theme behavior so removing ZeeNet-specific content reveals the recognizable upstream demo.
- Preserve upstream license/attribution files. The repository destination is `starqom/ZeeNet` main, separate from the upstream.
- Before any UI work, verify the owner's existing local copy or approved mirror with `python tools/zn_template.py inspect --repo "<path>"` (reads local Git objects only). A tag/folder name is not proof; abort on commit/tree/hash mismatch. Never substitute a newer version or fake copy. If only an HTTPS mirror exists, clone outside the project with `git clone --no-checkout --branch v2.2.1 --single-branch`; bundles only from a valid owner source. If no valid repo is available, request a local repo containing the commit/approved mirror—a plain ZIP is insufficient.
- In P0, only provenance verification is allowed (P0-17); read-only verification evidence is in the [P0-17 execution report](../07-plan/p0-17-execution-report.md) (no template copy or seed). Seeding occurs in P1 after P0/P1 preconditions, when `web/` has no prior seed proof: seed the pinned upstream source into `web/` through a separately reviewed P1 seed action, verify the initial diff shows three empty lists, and preserve `.zeenet/template/base.json` (commit object/file IDs). If an existing `web/` lacks valid `base.json`, preserve the work outside the project and port changes carefully in a clean branch/copy; never delete the folder or blind-merge, and never manually write the receipt.
- Banned dependency versions (direct and transitive): `vite 7.1.11`, `vite 7.3.7`, `axios 1.12.2`. Before install/run, review install scripts and lockfile; replace banned versions with exact reviewed compatible versions, generate the lock safely, scan, and test. Disable sample external service integrations (for example sample Clerk configuration) and document first-run safety/compatibility diffs. Install from the lockfile and run locally on localhost.
- Capture the unmodified runnable template first as the reference before any design/localization changes. List non-runnable paths and reasons. Sample pages must not remain on the public test site.

### Localization and modification rules

- Localize using the upstream direction/theme/navigation/layout features: only strings, RTL direction, licensed brand assets, licensed Persian font (Vazirmatn), directional icons, Tehran clock, and Jalali calendar per product rules. Do not rebuild the shell.
- Do not change palette, radius, shadows, density, spacing, contrast, menu width, breakpoints, or open/close behavior without an owner decision. Record any owner decision for visible shell changes.
- The first dashboard must be the same real template Dashboard page with explicit synthetic data, API connection indicator, and release/version identifier. Reuse template page references/routes/components before writing future page code; only compose existing components with the same tokens for genuinely missing patterns.
- Never ship a parallel Sidebar/Header/ThemeProvider/design system/iframe shell, screenshot/background-image shell, global replacement CSS, or unused display-only template components. No wrong-root builds, alternate server paths, or stale static files.

### UI mapping (retained domain direction)

| Area | Upstream template base | Key rules |
|---|---|---|
| Login/nav/header | Auth pages, Layout, Sidebar, Header, providers | Keep upstream structure/theme; localized strings; role-aware menu only through authorized server data |
| Dashboard | Dashboard route, grid/cards/widgets | Real template page, explicit synthetic data, API status, release version, loading/empty/error/retry |
| Contacts/admins/users | Users page, `UsersTable`, toolbar, pagination, dialog | Server filters/pagination, shared profiles, roles/permissions, no column/row leakage |
| Lines/tariffs | Template table/form patterns | Integer rial, versioned/permissioned, no provider purchase/cost disclosure to unauthorized roles |
| Wallet/ledger | Single-page cards + table | String amounts, one ledger, one aggregated refund row, private receipts; no separate financial-report page |
| Campaigns/delivery report | Form/table/detail modal | Final details column exception: recipient table exactly three columns; six counters; publication windows |
| Settings/profile | Template Settings page + main forms | Live validation, accessibility, server authorization, versioned terms/settings |

### Required UI evidence and review

- Capture the real runnable template, Persian/RTL state, and final connected result in the **same browser** (original reference, RTL before logic, final result). Show structural diffs by region (header/menu/body/cards); never use fake screenshots, similarity numbers, or reused images.
- Six real PNGs at paused controlled state (fixed clock/language/font/menu state/theme) live at `.zeenet/local/ui/`:
  - `original-desktop.png`, `original-mobile.png`, `rtl-desktop.png`, `rtl-mobile.png`, `result-desktop.png`, `result-mobile.png`;
  - desktop `1440x900`, mobile `390x844`, pixel ratio 1.
  - Raw images never enter Git, host, or external messages. Other template pages/dark/menu/error states/widths 320, 360, 375, 400 are recorded in separate local folders.
- After build: run `python tools/zn_template.py diff` then `draft` (preserve any existing local draft first); complete `.zeenet/template/review.draft.json` using real tool fields (`commit`, `web_digest`, `delta`, `screenshots`) and reasons per changed file relative to `web/`. Reference `components` entries must cover layout/header/sidebar/dashboard/table/theme/ui with distinct source files, actual `used_by`, and reason/scope (use the main table page for table even if the commercial page is not active yet).
- Evidence Markdown report must include full `web_digest`, build output, import chain, browser result, diff table, test scenarios, exception reasons, and two-role review evidence/date. Independent QA and police votes are required for PASS; only genuine independent reviewers count. Move final draft to `.zeenet/template/review.json` after review.
- Verify active coding from `index.html` -> React root/router -> authenticated layout -> active dashboard/components; attach import map from build/AST and observed panel DOM. Run a practical control by temporarily changing a no-op marker in the reference Header copy and observing it in the active DOM, then remove the marker from final code/build.
- Acceptance requires `python tools/zn_template.py verify` (provenance/change list/digest/completeness/content) and `verify --local` (matches local PNG hashes/dimensions). Any source change invalidates the prior report and requires re-verification. An independent build host consumes the same digest/evidence. Limits: the marker control alone does not prove visual correctness, execution chain, reviewer honesty, image validity, package security, or server performance; QA must demonstrate real source runs in the user-visible page before release.

## RTL, typography, and localization

- Primary UI language is Persian RTL; Jalali dates, Tehran time, 24-hour clock. Use locally bundled Vazirmatn and licensed assets. Directional icons flip only where direction-sensitive; numbers/identifiers preserve correct reading order.
- Number inputs follow normalized Persian/Arabic/Latin digit entry and preserve leading zeros for identifiers. Amounts use integer rial (see below). No Gregorian date picker in normal customer/admin forms.
- UI text uses "برگشتی" / "بازگشتی" for refund concepts as selected by the owner (card/column "مبلغ برگشتی", ledger reason "برگشتی کمپین", "اصلاح مبلغ برگشتی"), not "بازپرداخت"; technical history and identifiers are not rewritten. English "refund" here maps to that UI vocabulary.

## Money, dates, and shared form controls (UI-F01)

- **MoneyInput/MoneyDisplay:** integer rial with three-digit thousands grouping and rial suffix; no decimals and no تومان; real-time formatting and validation through typing, deletion, paste, and value changes; invalid/incomplete submit blocked; error under the field; server remains independent authority. API transport uses exact integer strings, no float/JS Number. Export dates and rial amounts use numeric/spreadsheet precision matching display.
- **Date/time:** shared `JalaliDatePicker`, `JalaliDateTimePicker`, `JalaliDateRangePicker` for all admin/customer date/time/range fields. Validate leap years, midnight/day boundary, range order, and date-only semantics (local day, not UTC-shifted day). Backend stores UTC; UI displays Tehran time; no mixed Gregorian picker in normal forms.
- **Typed inputs:** mobile, national ID, OTP, bank card, and sheba inputs enforce type and permission rules; normalize Persian/Arabic/Latin digits carefully; caret/paste/IME must remain usable. Phone/identifier inputs preserve leading zeros and avoid thousands separators for identifiers.

## Tables, filters, search, and stats (UI-F02, F05, F06, F07, F08)

### Shared components

Use the template's real TanStack/shadcn table and common components: `DataTable`, `UniversalAdvancedFilter`, `StatusCounterFilter`, `DetailModal`, `PageStatsStrip`. Every real list page follows these patterns; no per-page copy/fork of the filter or modal unless an approved missing pattern is genuinely composed from existing components with the same tokens.

### Table behavior and responsive widths

- All table data rows stay single-line without wrapping (including dates+times); each row displays its data completely. Do not convert rows to cards, hide columns, or ellipsize necessary data. Long text is reachable through the details view or independent table scroll, not whole-page overflow.
- Target row height is 32-36 CSS px for non-operational density, with single-line expansion allowed for accessibility. Independent touch controls target 44 px; density must not defeat accessibility/scroll. Support large text/zoom and screen-reader labels.
- Canonical widths: 320, 360, 375, 390, 400 CSS px; 280 px is a limited/best-effort case. Sticky elements must not cover content. Tables have independent horizontal scroll; the page itself never scrolls horizontally.
- Filters/operators come from a server/table registry and are enforced server-side. Allowed filter fields exclude confidential provider fields for customers/unauthorized roles; every data column has an appropriate operator/type or an explicit registry reason why not. No manual query-builder UI.
- **Advanced filter form:** fixed pre-arranged owner-style form (title + clear in header, public search across permitted columns, labeled dropdown/multi-select fields, Jalali date/range pickers, MoneyInput/NumberInput min/max, apply/reset at bottom). On mobile it fits the viewport without page overflow. Rows are generated from the table registry.
- **SearchInput:** real-time server-side search across all permitted data columns (including Jalali dates/times and full permitted message text), not only IDs/one column. Normalize Persian/Arabic/Latin digits, grouping separators, dates, and whitespace; preserve leading zeros; convert date queries to the corresponding Tehran/UTC range. Use short debounce (suggested 250-350 ms), cancel/ignore out-of-order responses, reset page, combine OR across searchable columns and AND with advanced filters; no leakage through counts/autocomplete/ordering.
- Save/restore recent and named filters scoped by user/account/table/role/generation; reset/apply/delete single filters; preserve permitted filters on refresh; no stale result flash after filter/scope changes.
- **Details column (UI-F08):** in all list tables with record details, "جزئیات" / independent eye button with accessible name ("مشاهده جزئیات") is the **last logical column** (left edge in RTL). Nothing—data or actions—comes after it. Other permitted actions live in the same cell before the eye button or in an action menu, never a new column. Details remains last across hidden columns, resize, refresh, or permission changes. If details are not permitted, neither button nor forbidden data is shown. The action column is excluded from filters/search.
- **Campaign list specifics:** "گیرندگان / موفق / ناموفق" is one single-line column with clear order and legend (occurrence/unique count, successful delivery, definitive failure); delivery rate is removed from the list column and shown only in stats/details. "متن پیام" is a short single-line preview; full permitted text opens in a details accordion beneath the row on click/Enter/Space, spanning permitted columns, with subtle token background in light/dark and preserved contrast; clicking again closes. Only one row open by default; manage focus and `aria-expanded`/`aria-controls`; action/checkbox/copy clicks must not toggle the accordion. Expanded content may wrap and is plain text (no active HTML); personalized content must not leak another recipient's data. Accordion is not a replacement for the full modal; the eye button opens only the full modal and does not toggle the accordion. Close accordion on scope/filter/page change. Provider column only for authorized system admin; customer never sees provider values or search matches.
- **Wallet/ledger table:** single "Wallet and Financial Ledger" page; no separate campaign financial report page (redirect legacy path with a permitted filter). Preserve reporting, invoices, archive, balance, ledger audit, export, and APIs. Card-to-card is a separate page; only its confirmed charge enters the ledger.

### Five statistic cards (UI-F05/F06/F07)

- Every list/table page (admin and customer) has **exactly five subject-matter statistic cards in one horizontal row before search/filter/table**. They never wrap/stack into a vertical column or turn into one-line summary text on mobile; the strip is an independent horizontal-scroll container reachable by touch/keyboard, with each of the five accessible and no whole-page horizontal overflow. The page itself may scroll vertically naturally.
- Campaign modal six counters (UI-F04) are an exception and unchanged; login/OTP forms and modals are not list pages.
- Cards are a shared `PageStatsStrip` with five definitions from a per-page registry. Filterable cards require an exact authorized predicate; the rest are informational. Define total vs subset, unit, scope/range, snapshot, and denominator. Server computes from the whole current permitted scope/filter (not the visible page). Counts are exact integers; amounts integer rial; zero denominator displays "—"; loading, empty, zero, stale, and error states are distinct; cache respects scope/ACL. Clicking a filterable card sets only its authorized filter and resets page to 1; clicking All clears that filter.
- **Campaign cards (initial design definitions for confirmation):** campaign count, accepted count, delivered count, definitive-failure count, delivery rate = delivered/accepted per RC11 `06` with clear denominator; unknown and unsent are not definitive failures. Exact per-page card definitions beyond those specified require registry/design confirmation.
- **Wallet/ledger cards:** current cash balance, current gift balance, current total balance, period debit total, period credit total. Three balances use current snapshots, not filtered sums. Each row shows direction clearly (+/−), reason/description/reference, source cash/gift, amount, effective/created/last-changed dates as permitted. Direction is presentation, not a replacement for ledger type or separate correction document.
- **Card-to-card cards:** exactly five physical cards. One compact combined card holds three independently selectable counters "pending / approved / rejected" in one card; clicking a sub-counter filters only status and resets page; All clears it. The other four cards: total requests, sum of declared amounts, sum of verified actual amounts for approved requests, net credit charged. Declared, actual, and net credit remain distinct; no tax-rate assumption in card labels. Combined status card can be reused on other list pages with related statuses. Status stats use the domain without the active status filter (facet); other stats use their defined scope/filter, not the page. Wallet balance uses current snapshot.
- Status/amount stats must not leak aggregates across scopes; final per-page card definitions are tracked in G-11 until approved.

## Provider and recipient confidentiality in UI projection (UI-F03)

- Provider name/ID/account/key/routing metadata is visible only to a **real authorized ZeeNet system admin** with the required permission. Customers, other admins, and any customer-side projection must never receive provider name or directly inferable provider data through UI, API, filters, options, reports, exports, errors, cache, notifications, or nested values. Sender line and sale tariff remain allowed. Purchase cost/margin is visible only to a super-admin-level permission (API-enforced).
- In the campaign delivery report recipient tab, the owning customer with valid permission and a system admin with full sensitive-data permission see full unmasked recipient numbers with copy; separate sensitive-data permission/audit applies to admins. Public approval/trace queues and users lacking permission follow masking/no-access rules. This is not a new grant or access to other campaigns; server-side projection happens before data leaves the backend.
- Export remains separately permissioned.

## Campaign modal and three-column recipient table (UI-F04, F04-R)

- Fixed header/footer; tab content scrolls independently; near-fullscreen on mobile; suggested desktop max width 960 px; focus returns on close; Escape closes.
- Six compact independent status counters above all tabs (3×2 grid on mobile, 6×1 row on desktop; target 44 px height, 4 px gap): All, Delivered successfully, Definitively failed, Awaiting report, Unknown/under review, Not sent. Mapping to valid enum/provider lab statuses is required; Unknown is never definitive failure/refund. Clicking a counter opens/filters the recipients tab to that status; clicking All clears status filter. Counts use unique-recipient dedupe per C-04, and non-overlapping status groups sum to the relevant total. Customer counts/table use only permitted 15m/5h/24h publications and valid corrections, never live internal polling; authorized admins can view an internal snapshot separately. Delivery rate uses the clear `delivered/accepted` definition from RC11 `06` when shown; title/denominator must be explicit.
- Tabs: Summary (line, method, target time, actual start, approval, message text, financial summary), Recipients, Finance, History. Batch/poll/error details are admin-only and permission-scoped.
- **Recipients table exactly three columns in RTL:** full recipient number | delivery status | last report. Each cell and row is single-line at all mobile widths; Jalali date+time appear together to seconds (for example `1405/09/03 11:08:00`) with no wrap or dropped digits. Touch copies the number; no extra copy icon or second line. Table scrolls horizontally independently when needed; minimum content width follows readability, not forced font shrinking. `null` displays "No report".
- Last report is the latest valid report for that recipient occurrence (`last_valid_report_received_at`, UTC nullable), not the latest campaign poll or provider event time. A repeated valid report refreshes the timestamp; errors, invalid, stale, or contradictory responses never change it or regress status. Customers see only permitted publication data.
- No eye/details column is added to this table (exception to UI-F08). Any permitted details control stays within the allowed structure without adding a fourth column or second line. Final personalized message per RC11 `06` remains accessible in the permitted details view separate from the three-column table. Authorized exports may include more permitted columns.

## States, accessibility, and platform quality

- Every page/control provides explicit loading, empty, zero, error, forbidden, stale, and retry states; API interruption does not show stale data as current or auto-repeat unknown payments/sends.
- Keyboard focus, Escape, focus return, screen-reader names, touch target size, text zoom, RTL reading order, and reduced-motion where relevant are required. Modals trap focus appropriately and restore it. Tables and cards remain usable at 320-400 px and with large text.
- PWA/offline behavior (later P8) must not auto-repeat unknown payment/send actions after reconnect; cached private data must not be recoverable after logout/role revocation/account switch. Native shells (P9) reuse the same web assets/API/permissions; platform gaps are documented rather than invented.
- No dark-mode acceptance, final logo, or final palette changes are claimed without owner decision. No real customer data or screenshots are used in UI development/tests.

## Required UI tests and open items

- Design checks: search by partial Jalali date/time, full permitted message text, leading-zero ID, money with mixed digits; no provider match for customers; filter combinations/out-of-order responses/status facet counts; five-card horizontal strip at 320-400; single-line tables with independent scroll; last details column in manager/customer tables and removal of provider column preserving column order; eye button does not toggle accordion; three-column recipient table exception; permission-hidden buttons/data; loading/empty/error/forbidden/offline states; modal focus/Escape; copy recipient; 15m/5h/24h publication separation.
- Open items: G-03 formal D7/GF-05 (the 2026-12-20 local-comparison amendment allowed bounded local implementation without granting D7); G-04 VPS/second device deferred (not local `P0-LDG-01` blockers); G-05 template provenance verified read-only from an approved mirror and accepted in P0-17, with P1 seeding/install P1-06/P1-07 rows later accepted with their own receipts; G-08 account/admin scope; G-10 brand/legal; G-11 per-page five-card definitions, boundary copy, parameters; C-04 plan/UI wording; C-16 dark-mode acceptance. UI-BASE-01 provenance, diff/review, and independent evidence remain mandatory; current P1/P2 row status lives only in `plan-status.json`.
