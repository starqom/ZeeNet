# P2-05 through P2-10 Panel Implementation and Review Evidence

Prepared 2026-12-23 UTC against published base
`a4828a9dadcf52723a70e91f5bdb727cef468198` plus the uncommitted P2-05..P2-10
candidate. This is local template, implementation, and verification evidence;
it does not claim real owner login or SMS delivery, VPS/staging deployment,
fresh-volume migration, capacity/PERF-05 evidence, or P3/P4 work. Independent
review records and pre-acceptance official gate evidence are recorded below;
final frozen-tree revalidation gates are executed serially before official
watcher publication, and Git publication is not deployment.

## Template metadata and digest

- Pinned upstream commit: `0217f8cb73af66f3cbf4141d5e0d00e1c5c30434`
  (`satnaing/shadcn-admin` v2.2.1).
- Current `web_digest`:
  `c3f04e782cd5dc3bff09d175dc6fc71a6470063dd75a6e60e0dfec54a8de404d`.
- Delta against the pinned template: 23 added files, 0 deleted files, 52
  modified files. Added files are `src/components/layout/support-banner.tsx`,
  `src/components/panel/data-table.tsx`,
  `src/components/panel/detail-modal.tsx`,
  `src/components/panel/jalali-pickers.tsx`,
  `src/components/panel/money-inputs.tsx`,
  `src/components/panel/page-stats-strip.tsx`,
  `src/components/panel/recipient-table.tsx`,
  `src/components/panel/status-counter-filter.tsx`,
  `src/components/panel/universal-advanced-filter.tsx`,
  `src/features/auth/otp-settings-page.tsx`,
  `src/features/auth/otp-settings.tsx`,
  `src/features/auth/session-context.tsx`,
  `src/features/panel-users/panel-users-page.tsx`,
  `src/features/settings/hub.tsx`,
  `src/routes/_authenticated/settings.otp.tsx`,
  `src/routes/_authenticated/settings/profile.tsx`,
  `src/routes/_authenticated/users.tsx`, `src/shared/digits.ts`,
  `src/shared/filter-persistence.ts`, `src/shared/jalali.ts`,
  `src/shared/money.ts`, `src/shared/table-registry.ts`, and
  `src/stores/session-sync.ts`.
- `.zeenet/template/review.json` records the current commit, digest, delta
  reasons, seven retained upstream components, six local screenshot SHA-256
  hashes, and this evidence path. `python -B tools/zn_template.py verify
  --local` validates metadata and local PNG bytes/dimensions but not visual
  authenticity or executed runtime behavior.

## Screenshot evidence

`original-*` and `rtl-*` are retained reference captures from the earlier
baseline (`original` upstream template and prior RTL reference). The two
`result-*` captures were regenerated from the current compiled build on the
isolated test stack as an authenticated synthetic owner-admin dashboard at
1440x900 and 390x844 with `ZN_CAPTURE_TEMPLATE=1 node tools/panel_smoke.mjs`.
No real account data is shown.

| File | Dimensions | SHA-256 | Role |
|---|---|---|---|
| `original-desktop.png` | 1440x900 | `b135955af12c7b4c7712337b31afe83c5d57d71e6d601709eafced1cff3dda19` | Upstream reference |
| `original-mobile.png` | 390x844 | `4644ed4cf37bc81fc4f375db0b6e6045636bbb1ada8fd40e227aaf2872f8d7de` | Upstream reference |
| `rtl-desktop.png` | 1440x900 | `05e8307310da2a59ec6907d4b72102918b600a4bfbed8212cab2ce799ac5e938` | RTL reference |
| `rtl-mobile.png` | 390x844 | `f6812552271fe5087a86b1950c1235325fa971e1b629bbf357b3ec1dc4b3db3c` | RTL reference |
| `result-desktop.png` | 1440x900 | `c399758cc0783d115f5ed37e41ec7f52d3fb330aa022cc2772c8a5af39c00e14` | Current compiled result |
| `result-mobile.png` | 390x844 | `e1b297889c2977fe10b799f1081129e863f42436aeaac799127859ce5e39358d` | Current compiled result |

## Implementation scope

- **P2-05 panel navigation and settings:** `PanelAccess::navigation` derives
  the sidebar groups and items from the server role, support context, and
  owner configuration; `PanelController::session` returns validated
  `navigation` plus a 16-hex `navigation_generation`.
  `app-sidebar.tsx` renders only that server payload with explicit
  under-construction badges and a generation/support key. `/settings` is a
  visible settings hub listing ready and under-construction sections; the
  profile page is read-only and masks the account identifier; account and
  notifications show explicit under-construction cards with no input/write
  controls and links back to the settings hub and dashboard. The owner-admin
  OTP route remains owner/non-support only.
- **P2-06 integer-rial money and numeric inputs:** `shared/money.ts`,
  `shared/digits.ts`, and `components/panel/money-inputs.tsx` implement
  `MoneyInput`, `MoneyDisplay`, `NumberInput`, and `IdentifierInput` with
  Persian/Arabic/Latin digit normalization, three-digit grouping, rial
  suffix display, live validation, canonical ungrouped integer strings for
  API transport, large-number string arithmetic, paste/deletion handling,
  preserved leading zeros for identifiers/numbers, and blocked invalid or
  incomplete submission with field errors.
- **P2-07 unified Jalali pickers:** `shared/jalali.ts` and
  `components/panel/jalali-pickers.tsx` provide date, date-time, and
  date-range pickers with Tehran display and UTC ISO storage, pure integer
  calendar math, leap-year/midnight/reversed-range validation, date-only local
  day boundaries that do not shift to the previous UTC day, and
  Persian/Arabic/Latin digit support.
- **P2-08 table, filter, sorting, pagination, persistence:** `shared/table-registry.ts`,
  `shared/filter-persistence.ts`, `components/panel/data-table.tsx`,
  `universal-advanced-filter.tsx`, `status-counter-filter.tsx`, and
  `features/panel-users/panel-users-page.tsx` implement the shared table,
  fixed filter bar, 300 ms debounced live server search, sortable headers,
  server pagination and per-page selection, date search, single-filter chip
  deletion, reset, allowed-key persistence scoped by
  role/actor/account/support/table/generation, request abort and stale-result
  prevention. `PanelAccess::supportTargets` validates allowed query keys,
  rejects unknown/invalid/reversed inputs with 422, normalizes search text and
  digits, ORs searchable columns, ANDs search with filters, applies the status
  filter to rows only, and sorts/paginates server-side.
- **P2-09 stats and responsive table behavior:** `components/panel/page-stats-strip.tsx`
  renders exactly five clickable server-derived stat cards in one horizontal
  strip before the filters and table, with a zero-denominator `—` percentage,
  explicit loading/error/retry/stale states, single-line table rows,
  independent table horizontal scroll, and 320px checks keeping required
  columns without page-level horizontal scroll. Statistics and status facets
  are computed by `PanelAccess::supportTargets` from the actor's permitted
  active-account scope plus search/date filters.
- **P2-10 details modal and actions:** `components/panel/detail-modal.tsx`
  provides focus-trapped, Escape-closable dialogs with restore focus and
  explicit loading/error/empty/offline/access states. On the users table the
  independent eye/details button is the last logical column in RTL (left
  edge), nothing follows it, other row actions appear before it in the same
  cell, and the actions column is excluded from filter/search fields.
  `components/panel/recipient-table.tsx` preserves the three-column recipient
  exception (`گیرنده | وضعیت تحویل | آخرین گزارش`) with no details/eye column
  and is demonstrated only through the isolated UI harness, not a production
  route.

## Executed checks and evidence boundaries

- Targeted backend check on the test image:
  `php vendor/bin/phpunit --do-not-cache-result --filter 'PanelAccessTest|JalaliDateTest'`
  returned `OK (30 tests, 1671 assertions)` on 2026-12-23 UTC after adding
  cycle-boundary leap-year regression coverage across 1200–1500 and boundary
  `1209`/`1210` checks. It also covers the new navigation/support-targets
  query/stat/facet/sort/pagination API and Jalali helper behavior. The full
  pre-acceptance `backend` gate later returned `OK (59 tests, 2024 assertions)`
  on the current tree.
- Isolated shared/component checks: `node tools/p2_shared_tests.mjs` and
  `node tools/p2_components.mjs` PASS on 2026-12-23 UTC against freshly built
  current-source bundles (money/leading-zero parsing, rejection of negative and
  invalid NumberInput values, Jalali leap/midnight/date-range/digits,
  debounce/stale/persistence, DetailModal focus/Escape/loading/error/empty/
  offline/access, three-column recipient table, 320px no-overflow, screenshots
  under `.zeenet/local/ui/p2-*.png`).
- Frontend checks: full ESLint (`node node_modules/eslint/bin/eslint.js .`) and
  `tsc -b --pretty false` exit 0, and `npm run build` succeeded on 2026-12-23
  UTC. The isolated component harness was rebuilt from current source before
  its final PASS.
- Browser smoke: `ZN_CAPTURE_TEMPLATE=1 node tools/panel_smoke.mjs` PASS on
  the isolated test stack with the current compiled `web/dist`, covering
  guest/role navigation, under-construction pages, P2-06..P2-10 UI flows,
  support boundaries, cross-tab/session behavior, and private no-store
  responses. It uses synthetic fixtures only and removes them in `finally`.
  The independent `zn-qa` browser gate also executed exit 0 on the rebuilt
  `web/dist` (latest run `2026-12-23T10:18:54Z`, same stdout hash
  `3f9a11c5…`).
- Official gates: pre-acceptance gates on the fixed code/test candidate are
  recorded below; final revalidation gates on the frozen accepted tree are
  executed serially before publication, with run metadata under ignored
  `.zeenet/local/opencode/runs/`. Any later source or metadata edit requires a
  fresh affected check; static review does not replace executed gates.

## Independent review record

Fresh independent specialist sessions were executed serially (one at a time,
per the owner's quota rule) on 2026-12-23 UTC; no unrun review or gate is
counted. All sessions were read-only and did not edit files, write Git, call
real providers, or touch live `localhost:8282`.

| Specialist | Real session id | Verdict | Executed by specialist | Findings / disposition |
|---|---|---|---|---|
| `zn-reviewer` | `ses_d5db2f92bffePnFfxoQ4ZpGlnJ` | Initial `HOLD`; re-review `PASS` | Re-review ran `python -B .zeenet/local/opencode/check.py lint` (exit 0); other checks static | Blocking findings fixed and verified: (1) Jalali leap-year cycle-end drag adjustment now always applied in PHP and TS with boundary/range regression tests; (2) stale OpenAPI session responses now share `components.schemas.PanelSession` including `navigation` and `navigation_generation` across all four session-returning operations. Non-blocking notes fixed: redundant ternaries removed; `UniversalAdvancedFilter` uses the registry search key and synchronizes refs in an effect; remaining hard-coded `name='q'` is harmless for the current registry. Limitations: did not independently run PHPUnit, Node/build, or browser smoke. |
| `zn-qa` | `ses_d5da33fd2ffe6ekf871S16xypM` | Browser gate `PASS`; interim acceptance `HOLD` pending final artifacts; follow-up code verdict `PASS` | Ran `python -B .zeenet/local/opencode/check.py browser` twice (exit 0, latest `2026-12-23T10:18:54Z`); inspected source/tests statically | No blocking code defect. Non-blocking observation fixed: `parseIntegerText`/`NumberInput` now reject minus, decimal and other invalid characters (`-120`, `12.3`, `12a` return null with field error) instead of silently normalizing; regression tests added and harness rebuilt. Identifier parsing intentionally treats hyphens as visual separators for identifiers. Limitations: sandbox allowed only the browser gate; PHPUnit/Node/ESLint/tsc/build and harness bundle freshness were not independently verified by QA. |
| `zn-police` | `ses_d5d9a3a5cffeRZy1MIi6eRd8us` | `PASS` | Ran `python -B .zeenet/local/opencode/check.py police` (exit 0, `scan=PASS mode=all files=499 findings=0`) | No blocking safety or permission findings. Non-blocking notes: wording in gate status now clarified; scoped filter keys are overwritten not auto-pruned; read-only profile shows the authenticated user's own `actor_id`; support-target account UUIDs are returned only to grant-authorized admins (UI shows masked id); dashboard local latency average is derived diagnostics, not P2-09 stats. Limitations: only the police gate was executable; digest recomputation, binary screenshot inspection, and other gates were not run by police. |

## Acceptance evidence status

- Pre-acceptance official gates on the fixed code/test candidate (base
  `a4828a9`, 2026-12-23 UTC) all exited 0: `backend`
  (`backend-1798021518600144600.json`, `OK (59 tests, 2024 assertions)`,
  10:22:52Z), `browser` (`browser-1798021634544429500.json`, 10:25:22Z),
  `contracts` (`contracts-1798021640049326600.json`, 17 operations and OpenAPI
  3.1 PASS, 10:27:18Z), `frontend`
  (`frontend-1798021649552668800.json`, 10:27:23Z), `lint`
  (`lint-1798021662486494900.json`, 10:27:33Z), `template`
  (`template-1798021666508738900.json`, digest `c3f04e78…`, 10:27:46Z),
  `police` (`police-1798021671493386100.json`, 499 files/0 findings,
  10:27:50Z), and `diff` (`diff-1798021676005130300.json`, 10:27:55Z). Run
  metadata is under ignored `.zeenet/local/opencode/runs/`.
- `docs/07-plan/plan-status.json` records P2-05 through P2-10 acceptance for the
  tested local path only, based on the executed targeted/isolated evidence,
  independent reviewer verdicts above, and pre-acceptance gates. Acceptance
  does not claim real owner login/SMS, P3 work, live mutation, VPS/staging,
  capacity/PERF-05, fresh-volume migration, or Horizon/`ext-pcntl`.
- Final frozen-tree official gates (`backend`, `browser`, `contracts`,
  `frontend`, `lint`, `template`, `police`, `diff`) are run serially before
  publication; local run metadata is stored under ignored
  `.zeenet/local/opencode/runs/`.

## Not run / not claimed

Real owner login, real QmSms credit lookup or SMS delivery, live provider
calls, payment/bulk sending, fresh-volume migration, Horizon/`ext-pcntl`,
worker/scheduler fault drills, VPS/staging/second-device/D6/D7/GF-05/PERF-05
evidence, P3/P4 work, and live `localhost:8282` mutation are not claimed here.
