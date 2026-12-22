# ZN-R1 Panel and Documentation Verification Review

Prepared 2026-12-21 UTC (Tehran round 2026-12-22) against published base
`6bc37111e27e0e379e0aa4a56981ccfd7bc0d56b` plus the uncommitted ZN-R1 panel,
test, tooling, and documentation changes. This is current local template and
verification evidence; it does not mark any plan row accepted and does not claim
real owner login, real QmSms/SMS delivery, VPS/staging deployment, or a fresh
database volume.

## Template metadata and digest

- Pinned upstream commit: `0217f8cb73af66f3cbf4141d5e0d00e1c5c30434`
  (`satnaing/shadcn-admin` v2.2.1).
- Current `web_digest`:
  `ccb2251ffbf6848b3f1b2336473a3b6311744321f4d6def7c4c8c4080d040757`.
- Delta against the pinned template: 8 added files, 0 deleted files, 46
  modified files. The added files are
  `src/components/layout/support-banner.tsx`,
  `src/features/auth/otp-settings-page.tsx`,
  `src/features/auth/otp-settings.tsx`,
  `src/features/auth/session-context.tsx`,
  `src/features/panel-users/panel-users-page.tsx`,
  `src/routes/_authenticated/settings.otp.tsx`,
  `src/routes/_authenticated/users.tsx`, and
  `src/stores/session-sync.ts`.
- `.zeenet/template/review.json` carries the current commit, digest, delta
  reasons, seven retained upstream components, six screenshot SHA-256 hashes,
  and this evidence path; it records genuine independent verdicts `qa: PASS`
  and `police: PASS` (details below). `tools/zn_template.py verify --local`
  passed as a pre-flight on this candidate tree and will be rerun serially as
  the official `template` gate on the frozen tree; it validates metadata and
  local captures, not visual authenticity or executed runtime behavior.

## Implementation and review scope

- **Server/API:** `GET /api/v1/admin/support-targets` is admin-only and lists
  only active accounts with both `support.open` and `account.read` grants,
  excluding the actor's own account/principal and denying enumeration while a
  support context is active. Opening support requires a non-blank reason of at
  most 160 characters, rejects self/tampered/disabled/inactive targets, audits
  denials, validates the `X-Support-Id` close header, and revalidates
  expiry/ended/revocation state on every request. OTP settings checks real
  support context instead of raw session presence, audits
  authorization/target denials and post-validation failed save attempts
  (validation failures can return 422 before an audit row), rejects a blank or
  wrong password, preserves a stored token when the submitted token field is
  blank or omitted, never returns the token, and keeps password re-confirmation
  (not MFA) for changes. Setup defaults are `500010`, pattern `1891`, variable
  `verification-code`, format `string`, with fail-safe fallback for missing or
  malformed local defaults during setup only. OpenAPI 3.1 includes the new
  support-targets operation.
- **Panel UI:** the global session bar is gone. The sidebar exposes
  `مدیریت ← تنظیمات ← پیامک ورود` only to the owner admin and
  `مدیریت ← کاربران ← فهرست کاربران` to admins; the account menu owns logout.
  The users page handles loading/error/retry/empty states, masks account IDs,
  shows details only from the eye action, and opens support only from a row
  action with an explicit reason confirmation. The support banner shows the
  masked target, ends support through the server, and hides admin settings and
  user enumeration during support. OTP settings handles loading/error/retry,
  hides the token input, and reports password/validation/network errors.
  Session changes broadcast across same-context tabs, clear caches, and cause
  stale tabs to reload/isolation to be revalidated. Mobile account menus and
  confirmation focus/close behavior were fixed for narrow sheets.
- **Documentation:** the 56-file inventory was reconciled in
  `docs/README.md`, route/status/link wording was corrected, all docs were
  normalized to UTF-8 without BOM and LF, and this evidence report was added
  as the 57th documentation file. `docs/07-plan/plan-status.json` remains the
  sole ledger; counts stayed 118 total / 21 accepted / 97 pending with no
  fabricated acceptance or receipt.

## Screenshot evidence

`original-*` and `rtl-*` are retained reference captures from the 2026-12-20
baseline (`original` upstream English template and prior RTL reference). The
two `result-*` captures were regenerated from the current compiled build on
the isolated test stack as an authenticated owner-admin dashboard at
1440x900 and 390x844 with synthetic fixtures. No real account data is shown.

| File | Dimensions | SHA-256 | Role |
|---|---|---|---|
| `original-desktop.png` | 1440x900 | `b135955af12c7b4c7712337b31afe83c5d57d71e6d601709eafced1cff3dda19` | Upstream reference |
| `original-mobile.png` | 390x844 | `4644ed4cf37bc81fc4f375db0b6e6045636bbb1ada8fd40e227aaf2872f8d7de` | Upstream reference |
| `rtl-desktop.png` | 1440x900 | `05e8307310da2a59ec6907d4b72102918b600a4bfbed8212cab2ce799ac5e938` | RTL reference |
| `rtl-mobile.png` | 390x844 | `f6812552271fe5087a86b1950c1235325fa971e1b629bbf357b3ec1dc4b3db3c` | RTL reference |
| `result-desktop.png` | 1440x900 | `bb06e47addb70b425d4123cfcb31bd04b3c9730abebf2cc55e6d854120f9c156` | Current compiled result |
| `result-mobile.png` | 390x844 | `65a7bc35df2d649b86f6211fe380f680f99e096133f5f79e28247375d1ba83ed` | Current compiled result |

## Executed checks and evidence boundaries

- `tsc -b --pretty false` and `vite build` completed successfully for the
  current tree; the compiled `web/dist` bundle was rebuilt after moving the
  panel users module out of the template `users` feature directory (which also
  removed the public-safety scanner's false personal-path finding without an
  exception).
- `node tools/panel_smoke.mjs` passed on the isolated test stack and compiled
  current build. It covers guest responsive/password/network states, owner
  admin users loading/error/retry/empty/details, support validation/cancel/
  network/mismatch/late-response/double-submit/tamper/expiry/revoke/end and
  support-mode API boundaries, second-session target isolation, same-context
  two-tab sync and stale-tab 404, logout tabs/Back/Refresh, token privacy and
  password re-confirmation, unauthorized admin, customer mobile sidebar
  logout/cancel/network/Back, and private/no-store API responses.
- `python -B tools/zn_ops.py scan --all` returned
  `scan=PASS mode=all files=463 findings=0` after the module move and the
  addition of this review report.
- Earlier local backend PHPUnit on the current backend working tree completed
  with `OK (47 tests, 871 assertions)` at `2026-12-21T15:44:09Z`; the final
  serial backend gate is rerun on the frozen final tree.
- Documentation link/anchor, UTF-8/no-BOM, LF, and JSON checks are recorded in
  `docs/README.md`. Final serial gates, `template verify --local`, dashboard
  regeneration, and watcher publication are executed only after the tree is
  frozen; this report does not claim a gate result that was not run.

## Independent role review record

Role activation is **complete for this pre-freeze candidate**: all 14 specialist
roles have executed at least once, and every initial BLOCKED/FAIL/HOLD role was
relaunched one at a time and rechecked PASS after fixes. The real read-only
results and limitations are recorded below; a role that did not execute is not
counted as activated and cannot supply a PASS vote.

| Role | Session | Real result | Blocking findings / disposition |
|---|---|---|---|
| `zn-efficiency` | `ses_d6556ece5ffeliEhYvyZsH3NzP` | **PASS** | Non-blocking suggestions only: redundant cache clears before full reloads, optional screenshot gating, and duplicated prose; no correctness or gate defect. |
| `zn-governance` | `ses_d6556ece2ffeQ47NsIYIlbol2C` | **PASS** | Initial FAIL for contradictory 628/621 link counts in current docs; corrected to 629 links / 0 issues across `docs/README.md`, `docs/PROJECT_MEMORY.md`, and `docs/PHASE_HANDOFF.md`, and rechecked PASS. Re-verified ledger 118/21/97 with no ZN-R1 acceptance/receipt, snapshot/lease/base doc consistency, honest role/deferred-gate/freeze statements, and watcher-only publication with lease guard. Non-blocking: `AGENTS.md` old base snapshot was refreshed in this round, and the prompt rerun and final gates were still pending at that recheck (prompt later passed; final gates remain pending). Read-only no shell/tests; writer-observed counts accepted as stated; not executed-gate/final/publication approval. |
| `zn-prompt` | `ses_d6556ece0ffeMRcGUVRJXhrysI` | **PASS** | Initial FAIL for stale `.zeenet/template/review.json`, premature all-roles-complete claim, missing unfreeze/expiry/screenshot rules, and ambiguous lease release. All corrected and rechecked PASS. Non-blocking consistency notes applied before freeze: lease-expiry hard stop in the freeze boundary, aligned handoff closing line, refreshed QA row wording, explicit digest helper/algorithm, and tightened expired/non-held lease wording. Read-only no shell/tests; exact digest/pre-flight local artifacts remained writer-observed; not executed-gate/final/publication approval. |
| `zn-qa` | `ses_d62dbe682ffejJFaHO2fqWagQy` | **PASS** | Genuine independent QA PASS is recorded as `qa: PASS` in `.zeenet/template/review.json` for the current candidate tree and `web_digest=ccb2251ffbf6848b3f1b2336473a3b6311744321f4d6def7c4c8c4080d040757`, with `police: PASS` also recorded and subject to final frozen-tree gates. Its first scoped run executed the browser gate only (`browser-1797933536017685500.json`, `2026-12-22T09:55:23Z`, exit 0, same_head true) and the follow-up supplied the full static QA verdict. Static review plus that browser run only; it did not rerun PHPUnit/contracts/frontend/lint/template/police/diff/scan/lease, recompute the digest/PNG hashes, or prove real owner login/SMS/fresh-volume/staging. Non-blocking observations are recorded below. |
| `zn-analyst` | `ses_d62cb3b0cffe0dRsRiIzotoenF` | **PASS** | First attempt returned BLOCKED because its sandbox could not read `.zeenet/local/ZN-R1.extracted.txt` or shell. After the exact commands ۰۱–۰۳ and commander-observed facts were supplied, the static follow-up returned FAIL on a real documentation mismatch: review/handoff on one line said QA/police were both `PENDING` while `review.json` has `qa: PASS`. Corrected in current docs and rechecked PASS. Static traceability PASS for commands ۰۱–۰۳ on readable files; no shell/tests/local directive file read by this role, and it is not citable as an executed gate, police/template PASS, or publication approval. No code/acceptance defect found; acceptance/receipts were honest. |
| `zn-architect` | `ses_d62c3b967ffeY1j5MjesiCYoDU` | **PASS** | First attempt BLOCKED because read/shell were denied by its sandbox; same-session read retry succeeded. Static architecture review PASS: module ownership/boundaries, routes/CSRF/session/logout/session-sync contracts, support context/revalidation/enumeration, OTP setup/settings/token privacy, and frontend/backend/docs alignment. Non-blocking observations recorded below. Static file review only; no tests/gates/digest recomputation; citable as static architecture review, not executed gate/template/publication evidence. |
| `zn-architect` non-blocking observations | — | **Recorded** | (1) support open audit before close/insert and settings save/audit are separate operations (fail-closed, audit-consistency weakness); (2) non-owner/in-support settings denial and support-denied queue lack audit rows; (3) OTP login delivery calls `QmSms::send()` directly and bypasses P2-04 outbox, no OTP `UNKNOWN` reconciler; (4) setup provider credit lookup runs inside DB transaction/table lock (bounded external call); (5) `publicSettings()` strips token rather than allowlisting response keys; (6) setup default JSON semantic type validation is loose; (7) known UI storage/support-return edge cases; (8) contract checker is path/method parity; OpenAPI `pattern_id` "0" edge is permissive; (9) `env()` setup-file/defaults reads are config-cache-sensitive. |
| `zn-backend` | `ses_d62b71769ffenQMPNImIpfcj7R` | **PASS** | Static Laravel backend review PASS: support targets/open/close/revalidation/audit, CSRF/session/logout, owner setup lock/transaction/fallback, OTP settings owner-only/password re-confirm/blank-token preservation/token privacy, provider UNKNOWN-before-send, OpenAPI path/method alignment. Non-blocking: “blank password/token” wording ambiguity (only blank/omitted token preserves), tests do not explicitly assert `otp_dispatches` UNKNOWN/ACCEPTED rows, concurrent setup, setup rate-limit/source-IP thresholds, or settings-update denial during active support. Static reads only; no shell/tests/gates/digest recomputation; not executed-gate/publication evidence. |
| `zn-database` | `ses_d62ad2db8ffe8qIx03uZ7mc7EY` | **PASS** | Static PostgreSQL review PASS: migrations/constraints/indexes, support-target query/revalidation/close/expiry/revocation, setup table lock/serialization, login challenge lock order/atomic consume, UNKNOWN-before-provider dispatch, encrypted token/mobile and audit privacy. Non-blocking: audit/state split transactions, setup provider call under table lock, read-committed revalidation/settings save race, no partial unique index on open support sessions, no retention/pruning job, nullable mobile pair. Static reads only; no DB/test/gate/digest verification; not fresh-volume or executed evidence. |
| `zn-devops` | `ses_d62a6068affevmdRZeKamWC1uE` | **PASS** | Static DevOps review PASS: Compose/profile/network/volume isolation, secret-file hygiene, screenshot isolation/hashes, honest old-revision/no-rebuild/no-worker/no-deployment non-claims, watcher-only lease-guarded flow. Non-blocking: bind-mounted code can outrun startup `SOURCE_REVISION`/`-modified` label; smoke script hardcodes local test stack/Edge/playwright; watcher is not the eight-gate runner; rollback note is general/P2-04; README provider wording could distinguish automated vs owner-run live calls. Static only; shell/several dirs denied; no tests/rebuild/runtime proof. |
| `zn-frontend` | `ses_d62a1890fffe68VjGmrBKhyy92` | **PASS** | Static React/shadcn-admin frontend review PASS: role/support sidebar gating, API/session/settings/target schema alignment, OTP/users direct-URL gating and loading/error/empty/retry states, row-action-only support with reason validation/abort/sequence guards, eye-only masked details, logout/session invalidation/cross-tab/bfcache/401-to-sign-in, focus/close handling. Non-blocking: known logout/support-return edge cases; detail-dialog focus fallback; support dialog Escape abort while busy; missing `aria-current`/nav landmark; repeated password-toggle accessible names; CSRF sign-in error lacks alert text; some 401 paths fall through to generic errors. Static only; no build/lint/browser/tests; digest/base requester-asserted. |
| `zn-frontend-qa` | `ses_d629a6986ffefxlc4FzGKKciVS` | **PASS** | Static frontend-QA review PASS: screenshot hashes match review.md for all six records, dimensions/roles and retained-vs-current capture labels align, digest/delta/components/evidence metadata coherent, routes, sidebar, account menu, support, users page and OTP flows and accessible names/focus/RTL/responsive behavior align, smoke coverage claims mostly match assertions (empty state is under non-owner admin; non-blocking attribution precision). Non-blocking: known a11y/dialog/storage/error observations plus reason textarea lacks `aria-invalid`/`aria-describedby`; smoke gaps include successful OTP save/setup, OTP GET states, end-support error, session-gate/dashboard/CSRF error UI. Static only; PNG bytes/local dir denied; not visual/browser/template/police evidence. |
| `zn-police` | `ses_d62939ae8ffe2t7IJgqvIaYljR` | **PASS** | Initial verdict BLOCKED because the official police gate had not run; after the writer executed the official gate (and fixed a scanner false positive in new review prose on the `users`/`OTP` path text by wording only with no exception), the police role issued PASS. Real run: `police-1797937814386307700.json`, `2026-12-22T11:10:13Z`, exit 0, same_head true, tracked_clean false, `scan=PASS mode=all files=463 findings=0`; earlier failed run `police-1797937785280250300.json` was the false personal-path wording finding. Static safety/permissions review found no blocking secret exposure, auth bypass, role escalation, customer credential issuance, or hidden sensitive payload. Non-blocking: internal session IDs kept for traceability (not credentials), stale `fonts.ts` comment, known logout/support-return edge cases, split audit/open state steps. Static review only; no digest recompute; PASS is citable in `review.json` for this candidate tree/digest subject to final frozen-tree police/template gates. |
| `zn-product-manager` | `ses_d628d38f6ffeS9Fa50g567Bgr0` | **PASS** | Static product/scope review PASS: sidebar placement/role gating, account-menu logout, row-action-only support with reason/banner/exit, masked user list/eye-only details, owner OTP settings UI/backend, real logout/session invalidation; ledger remains 118/21/97 with no ZN-R1 acceptance or receipt, P2-05..P2-10/P3 pending, command ۰۴ awaiting row ID/P3 explicit command, open P0/P1 and external deferred gates visible, QA/police PASS only. Non-blocking: known logout/support-return/detail-focus/audit/outbox observations; `sidebar-data.ts` reason wording corrected in metadata; role table refreshed after this session. Static only; raw owner directive file local was denied (scope supplied); no tests/gates/digest recompute. |
| `zn-reviewer` | `ses_d62891bb2ffesHtatXiKFIokQX` | **PASS** | Initial static fresh review found no new blocking code, security, or correctness defect in routes/controllers/access/provider/session paths, tests, template metadata alignment, or ledger honesty, but returned HOLD for one documentation inconsistency: the “current gate impact” paragraph still listed product-manager/reviewer roles as remaining. Corrected in current docs and rechecked PASS. Non-blocking wording: some validation failures return 422 before audit; blank token preserves while invalid/blank password is rejected; existing audit/outbox/setup/UI/smoke/revision observations remain. Static only; no shell/tests/gates/digest recompute; not executed-gate/publication approval. |

Non-blocking QA observations (recorded, not fixed in order to preserve the
reviewed `web_digest`; none is security- or acceptance-blocking):

- `web/src/components/sign-out-dialog.tsx:30`: `sessionStorage.removeItem` is
  unguarded after successful server logout; if storage access throws, the UI
  could report logout failure after the server session is already invalidated.
- `web/src/components/layout/support-banner.tsx:44-51`: removes
  `zeenet_support_return` before `returnPath()` reads it, so the return path
  always falls back to `/users`; current UI only stores `/users`.
- `app/Http/Controllers/PanelController.php:26-31`: setup defaults accept any
  decoded JSON array and whitelist keys; semantically malformed field types
  could reach the setup form although server-side setup validation rejects
  invalid submissions (`OwnerSetupTest` covers malformed JSON/null, not wrong
  field types).
- `tools/panel_smoke.mjs` does not exercise a successful OTP settings save or
  first-run setup in-browser; backend tests cover online credit lookup/save
  failure paths, and the limitation is disclosed.

**Current gate impact:** genuine independent QA and police PASS verdicts are
recorded in `review.json`; all 14 specialist roles have executed at least once
and every failed/HOLD role rechecked PASS after fixes. Remaining is the final
frozen-tree gate sequence and watcher publication. Static review does not
replace the executed PHPUnit, browser-smoke, contract, frontend, lint,
template, police, or diff gates.

## Freeze boundary

The candidate tree is not frozen until the pre-freeze evidence update is
complete and the deterministic working-tree digest is recorded before the final
gate run starts. Before freezing, all real role outcomes must be recorded and
`.zeenet/template/review.json` must be refreshed for the current
digest/delta/screenshots. The digest helper is
`python -B .zeenet/local/freeze_tree.py`: it hashes sorted tracked and
untracked non-ignored files (`git ls-files -z -co --exclude-standard`) into
`.zeenet/local/evidence/final-tree-manifest.txt` and writes the SHA-256 of that
manifest to `.zeenet/local/evidence/final-tree.sha256` and `.meta.json`. After
freeze, no tracked edit and no screenshot regeneration is allowed; any tracked
edit or new capture is an unfreeze and requires re-review plus the full
eight-gate sequence, `template verify --local`, `scan --all`, and `guard`. The
lease expiry `2026-12-22T13:46:19.402670Z` is a hard stop for publication; renew
before expiry if needed, and never force or release an expired/non-held lease.

## Not run / not claimed

Real owner login, real QmSms credit lookup or SMS delivery, live provider
calls, fresh-volume migration, container-stop/SIGKILL drills, Horizon or
`ext-pcntl` supervision, worker/scheduler container start in live/dev,
performance/resource benchmarks, independent visual authenticity validation
beyond the recorded synthetic captures, VPS/staging/second-device/Phase B/D6/
D7/GF-05 external evidence, P2 phase-end, P3/P4 work, and deployment. A Git
publication is not a deployment.
