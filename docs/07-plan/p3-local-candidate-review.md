# P3 Local Candidate Implementation and Independent QA Review

PR #3 was squash-merged into `main` at
`d0c2c39a7904e435a658f3d9c0cee59cfdf49c9b` on 2026-12-26T14:16:59Z. Its
independently reviewed tip was `71e10ecccb915699c3f2a4d6ab3498b3d26993d1`
(carrying implementation commit `28bff98a295a950829445104df4cdbebf639a654`),
followed by final pre-merge docs head
`7e1e809534f8c31ca4eb655c7625b397a8dad96f`, against
`main` base `7a59293f64560919579ffbcfb07c5e0baf991282` on branch
`p3/identity-contacts-recipients-20261225` (earlier rounds started from
`ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6`; PR #2 was merged into the branch at
`02fccdf`). Main revision `d0c2c39` is now deployed on the local `live` profile
at `http://localhost:8282` after fresh verified backup/restore and controlled
rollback drills; the post-merge evidence and non-claims are recorded below.

Substantive candidate commits:

- `b4ba0f40fc07df793e7ab09c4c825a9f3280819b` — P3 backend, frontend, harness,
  tests, contracts and operation matrix.
- `1454e83d977c17ced0a11cb7676cdc3fc8a37176` — reject imports targeting
  soft-deleted contacts until restored.
- `34c55a9ef9741f1e9eea4abb36a9d4065e655c01` — atomic identity approval and
  free-plan gift issuance.
- `75afed89c4357e3a2349899340fe8b7db90109cd` — owner-authorized OTP delivery
  modes/variable/settings extension and QA blocker fixes.
- `02fccdf` — merge reviewed PR #2 governance into the P3 branch.
- `821d2e7` — OTP issuance, owner probe and identity integrity fixes; scoped
  local gates and retained P11 evidence.
- `4b055ed` — deterministic post-dispatch capture regression test.
- `ed4e7de` — bind rotated resend challenge to the session before delivery.
- `28bff98a295a950829445104df4cdbebf639a654` — administrator principal default
  OTP ownership, nullable owner-only placeholder migration and fail-closed tests.

Documentation checkpoints: `d725b51`, `1215c2a`, `810dd08`, `34325f0`,
`a61df94`, `71e10ec`, `7e1e809`, and this post-merge checkpoint.

Earlier-round synthetic verification below did not itself authorize merge or
deployment. The owner-directed finalization and independent QA/deployment
checkpoints in this file cover guarded PR #3 integration plus local
`live`-profile deployment after verified backup, restore and rollback drills.
All P3 rows P3-01..P3-09 remain `pending` in
[`plan-status.json`](plan-status.json); nothing here accepts a row, bypasses PR
or protection, starts P4, or claims real SMS/provider, VPS/staging,
second-member/device, D6, D7/GF-05, PERF-05 or Horizon evidence.

## Delivered scope mapped to plan rows

- **P3-01 operation allowlist:** frozen API matrix in
  [`p3-01-operation-matrix.md`](p3-01-operation-matrix.md), OpenAPI `1.3.0`
  (57 operations verified against Laravel routes), legacy organization/subuser/
  collaborator/branch/Act-As routes not registered (404).
- **P3-02 account lifecycle:** registration OTP request/resend/verify, login
  request/verify, logout, recovery request/verify; canonical Iranian mobile
  normalization; six-digit two-minute single-use OTPs with atomic consume,
  three-failure invalidation, three issues per 15-minute window and 60-second
  resend; session/CSRF rotation and recovery session invalidation; simulated
  encrypted delivery store in the baseline round (extended to owner-configured
  QmSms delivery below); sign-up and forgot-password UI.
- **P3-03 identity and admin review:** customer identity profile update and
  projection, national ID/birth certificate/bank-card encryption and masking,
  national-ID HMAC uniqueness including disabled accounts, private PDF/PNG/JPEG
  document upload/download with 5 MiB and content checks, submission readiness,
  admin identity queue/document download/approve-or-reject decision gated by
  live `identity.review`, rejection reason validation, atomic decision plus
  free-plan gift issuance; `/identity` and `/admin/identity` UI.
- **P3-04 roles and independent permissions:** live independent admin permission
  checks and `admin.manage` permission listing/replacement; customer-only pages
  and admin review gates in UI; legacy role layer absent; audit records without
  sensitive payloads.
- **P3-05 controlled support access:** support context integrated with P3
  endpoints; masked read-only contact/identity projections, omitted custom
  fields and values where applicable, mutations and private downloads denied,
  support header/expiry/revocation rechecked per request.
- **P3-06 contacts:** notebooks, custom fields and values per membership, shared
  account contact profile across notebooks, leading-zero/Persian digit search,
  duplicate create attach, soft delete/restore, admin restore with live
  `contacts.restore`; responsive `/contacts` UI with support read-only mode.
- **P3-07 file import:** CSV/TXT/XLSX validation with size/row limits, mapping,
  preview report without contact side effects, XLSX formula rejection without
  execution (CSV/TXT literal handling per matrix), duplicate detection, safe neutralized errors CSV, commit
  strategies with explicit `replace` confirmation, single commit; soft-deleted
  contact conflicts require restore and are rejected without mutating or
  attaching the hidden contact; `/contacts` import panel with sample download.
- **P3-08 recipient snapshots:** approved-identity server gate, notebook/contact
  selection and manual canonical mobiles, canonical dedupe with unique/
  duplicate/submitted counts, frozen item snapshots unaffected by later contact
  edits/deletes, list/detail endpoints and `/recipients` UI.
- **P3-09 finance boundary and gifts:** configured secret gift file only (no
  values in repository/docs/responses/logs), free-plan entitlement once after
  identity approval, panel-purchase entitlement once per distinct panel and
  purchase reference, ledger idempotency, seven-day gift expiry and never-
  expiring deposit balance boundary; tests cover retries, concurrency and
  configuration-missing fail-closed behavior.

## Executed local verification

- **Backend PHPUnit (isolated Docker test stack):**
  `bash infra/panel.sh test test` → `OK (84 tests, 3119 assertions)` on
  `34c55a9e`. Defect-fix TDD logs under ignored `.zeenet/local/`:
  soft-deleted import preview/commit RED 83 tests with 1 failure → GREEN 83
  tests / 3098 assertions; atomic approval+gift RED 84 tests with 1 failure
  (approval persisted after gift threw) → GREEN 84 tests / 3119 assertions.
- **Contracts:** `python -B tools/check_contracts.py` PASS including fixtures
  and negative/missing-field checks; fresh route list matched all 57 OpenAPI
  operations (QA verified with a freshly derived test image).
- **Frontend:** `pnpm --dir web exec tsc -b --pretty false`,
  `pnpm --dir web run lint`, `pnpm --dir web run build` PASS;
  `node tools/p2_shared_tests.mjs` PASS; UI harness build PASS;
  `node tools/p2_components.mjs` PASS for isolated P2 + P3 scenarios including
  sign-up/recovery, identity upload/submit, recipients gate/builder/history,
  admin review/decision/download, contacts support read-only/create/search/
  import preview+replace confirm+commit/detail, 320px no-overflow checks and
  screenshots. Local execution used the installed Edge channel because bundled
  Chromium is absent on this host; GitHub CI `frontend-gate` later ran the
  bundled-Chromium suite and passed.
- **Safety and static gates:** `python -X utf8 -B tools/zn_ops.py scan --all`
  PASS (`files=575 findings=0`); WSL
  `python3 -B tools/zn_quality.py --base ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6`
  PASS (static syntax, ledger, links, safety scan, changed/test pairing);
  `python -B -m unittest discover -s tools/tests -p 'test_*.py' -v` PASS
  (11 tests; tools unchanged by later backend fixes).

## Independent QA review

Reviewer session `ses_d5085f9c1ffeJ0BVr2359G7NUs` was separate from the
implementer and ran real commands without modifying repository files.

- Initial review of `b4ba0f40`: **FAIL** — one blocking defect: CSV/XLSX import
  preview/commit mutated or attached soft-deleted contacts instead of requiring
  restore. Regression coverage added and fixed in `1454e83d`; re-review of that
  commit: **PASS**, no blocking defects remaining.
- Delta review of `34c55a9e`: **PASS** — approval and gift issuance are atomic,
  rollback and successful retry covered, backend 84 tests / 3119 assertions,
  scan and native quality gate PASS.

Residual non-blocking observations (not waived as acceptance conditions):

- Concurrent duplicate national-ID updates can surface a unique-constraint
  database error as HTTP 500 instead of 409; the sequential 409 path is tested.
- After three OTP failures, reissue is blocked for the remainder of the
  15-minute window; this is the implemented anti-abuse policy and should be
  confirmed as intended product behavior.
- `GET /admin/identity/reviews` ignores unknown query parameters, unlike
  endpoints that reject unknown inputs with 422. `PUT /identity` rejects
  unknown JSON fields with 422 and is covered by `IdentityAccessTest`.
- The browser component script requires the harness bundle to be built first;
  tooling-only ordering constraint.

## GitHub PR and exact-head checks

Candidate branch was pushed and published as
[PR #3](https://github.com/starqom/ZeeNet/pull/3) against `main`. Observed
exact-head required checks: `static-gate` PASS, `backend-gate` PASS,
`frontend-gate` PASS (including the bundled-Chromium browser component suite
`ZN_BROWSER_CHANNEL=bundled node tools/p2_components.mjs`), `lease-guard` PASS
(plus `trusted-lease-evaluator` PASS); `release-artifact` and `deploy` skipped
for a pull request as intended. Merge and P3 acceptance remain **HOLD** under
the owner's direction pending owner real-SMS settings/probe and a separate
merge/acceptance decision. Current `main` protection requires the five checks
with zero required human GitHub reviews until P11; independent technical QA
remains required by policy. No self-approval, protection bypass or merge was
attempted. Git publication is not deployment.

## Limitations and non-claims

External gates remain open: VPS/staging deployment, independent GitHub approval
and server-side protection enablement, second-member/device evidence, D6
commercial/provider contracts, D7/GF-05, real owner login/SMS/provider calls,
PERF-05 VPS/capacity/cost evidence, Horizon/`ext-pcntl`, fresh-volume migration
and P4. At this checkpoint no live-profile `localhost:8282` state was changed by
this candidate; the later separately authorized dev-profile `8282` update is
recorded below.


## 2026-12-26 owner-authorized OTP delivery extension

The owner directed (2026-12-26): enable real OTP delivery with owner
authorization; support both pattern and custom-text login-code sending; keep the
login-code variable editable with default `verification-code`; expose wording
and delivery settings. This is candidate evidence on PR #3 only: `plan-status.json`
is unchanged, all P3 rows remain `pending`, and no merge, deployment, P4 or
acceptance is claimed.

- **Backend (`75afed89c4357e3a2349899340fe8b7db90109cd`):** `QmSms` normalizes
  legacy/encrypted rows (default `mode=pattern`, editable `variable` default
  `verification-code`, integer `pattern_id` 1..2147483647, `format=string|object`,
  non-empty control-free template). Pattern dispatch posts to `sms/pattern-send`
  with `type:0` and the configured variable in JSON-string or JSON-object format;
  custom text posts to `sms/send` with `type:0` after literal `{code}` replacement.
  Blank/omitted token preserves the encrypted token. `save()` re-validates
  template/control characters/bounds/placeholder, applies only active-mode fields,
  retains prior inactive values (never stores inactive nulls), persists a
  normalized whitelist, and normalizes `settings()` defensively. Dispatch rows
  are inserted as `UNKNOWN` before the provider POST and become `ACCEPTED` only
  on HTTP success, provider status 200 and positive numeric `messageid`.
  `OtpSettingsController` conditionally validates active-mode fields, defaults an
  omitted `mode` to `pattern` consistently for validation and storage, strips
  inactive keys, keeps owner/password/credit/rate-limit gates, and setup
  defaults/redaction include `mode`/`template` only.
- **Frontend:** `/settings/otp` and first-run setup expose the delivery-mode
  selector, editable variable (default `verification-code`), and conditional
  pattern (`pattern_id`,`format`) or custom-text (`template`, default
  `کد ورود شما: {code}`) fields. Controlled state keeps saved/edited values when
  switching modes; the PUT response is schema-parsed, applied to component state
  and the query cache; token/password inputs clear after save; 320px has no
  overflow. OpenAPI `1.3.0`, page map, SMS contract and A-12..A-14 operation
  matrix were updated.
- **TDD RED->GREEN:** backend `OtpDeliverySettingsTest` and `OwnerSetupTest`
  cover pattern/custom-text sends, legacy rows, credential/provider/credit
  failures, inactive-null retention, omitted-mode persistence, direct service
  validation and no token leakage. RED run (`.zeenet/local/phpunit-otp-red.log`)
  had 4 failures: inactive explicit null persisted; omitted mode stored prior
  text; direct `save()` accepted invalid template/bounds; invalid loop hit the
  settings rate limiter. Component RED (`tools/p2_components.mjs:1553`) observed
  stale `'کد ورود شما: {code}'` instead of saved `'کد تایید شما: {code}'` after
  text->pattern->text. Final GREEN: `bash infra/panel.sh test test` ->
  `OK (93 tests, 3365 assertions)`; `node tools/p2_components.mjs` PASS
  (text->pattern->text and 320px screenshots); `node tools/p2_shared_tests.mjs`
  PASS; `tsc -b`, ESLint, web build and harness build PASS.
- **Browser smoke:** refreshed isolated test stack (image
  `zeenet/panel-test:1.0.0-1215c2a27949-modified-a746fae0`, health healthy,
  `data_services_touched=no`) and `node tools/panel_smoke.mjs` PASS, including
  owner-only OTP settings, token privacy, no-store, responsive and unauthorized
  checks.
- **Independent QA re-review:** session `ses_d4e520131ffeduSXtSLokDXJVD`
  (read-only, no Docker/live). Initial verdict **FAIL** on three blockers: stale
  saved settings after mode switching; omitted-mode validation/storage mismatch;
  nullable inactive fields persisted. Fix re-review verdict **PASS** with no
  blocking findings. Residual non-blocking notes: OpenAPI numeric-string
  `pattern_id` pattern admits some 10-digit values above the backend bound; the
  schema does not express nullable inactive fields being ignored; a manually
  corrupted text template without `{code}` safely fails dispatch as `UNKNOWN`
  and is unreachable through save/setup.
- **Native gate:** `tools/zn_quality.py` now passes the tracked relative POSIX
  shell path to `bash -n` (Windows local portability); paired test
  `test_shell_check_path_is_posix_for_bash` added in `tools/tests/test_engineering.py`.
  Local tooling tests `12 tests OK`; contracts PASS (57 operations); safety scan
  PASS (576 files, 0 findings); `git diff --check` PASS.
- **Limits/non-claims:** all automated provider interactions use `Http::fake()`
  and synthetic fixtures; no token printed or committed. This round did not send
  a real SMS, verify real delivery, or mutate live `localhost:8282`/dev stacks.
  Owner must configure and verify real provider settings in the product UI. No
  P3 acceptance, merge, VPS/staging, second-member/device, D6, D7/GF-05, PERF-05,
  Horizon/`ext-pcntl`, fresh-volume migration or P4 claim.

## Follow-up after integrating 7a59293 (2026-12-26)

On integration base 02fccdf the new tests first failed on the missing named template, per-issuance challenge and identity-field checks. The browser timed out waiting for the absent preview. An initial fix passed local isolated PHPUnit (95 tests, 3391 assertions), TypeScript and the P2/P3 component browser suite including 320px. Identity and OTP issuance now serialize on transaction-scoped PostgreSQL advisory keys. Each issue rotates the challenge UUID. Resend checks the previous generation inside the transaction. Tests cover invalid placeholders, legacy compatibility, disabling dispatch, rejection of recipient overrides and a throttled non-login probe using fake HTTP. Provider delivery remains owner-only; later CI, tie-fix and QA follow-up evidence is recorded below.

The routing tests initially failed for misplaced external rows, invalid counts, role, missing receipt and absent context phase. The corrected router and validator passed all three scope tests. The synthetic dashboard test now labels its temporary receipt explicitly. Local shift, lease, safety, dashboard refresh, synthetic PostgreSQL and Redis restore and controlled rollback were exercised with verify_p0_05.py, verify_p0_06_07.py, verify_p0_08_09_10.py and verify_p0_14_16.py. No external acceptance follows.

## Final candidate verification and owner HOLD (2026-12-26)

- **Tie-flake fix (`4b055ed`):** GitHub `backend-gate` on `821d2e7` failed at `OtpDeliverySettingsTest` because fake-HTTP in-flight capture selected `otp_dispatches` by `started_at` when multiple dispatches shared a second. Local frozen-time RED (`.zeenet/local/phpunit-tie-red.log`): `Tests: 95, Assertions: 3387, Failures: 1` (expected `UNKNOWN`, actual `ACCEPTED`). The fix tracks seen dispatch ids and captures the unseen current row; GREEN (`.zeenet/local/phpunit-tie-green.log`): `OK (95 tests, 3404 assertions)`. Exact-head GitHub required checks on `4b055ed` PASS: `static-gate`, `backend-gate`, `frontend-gate`, `lease-guard`, `trusted-lease-evaluator`; `release-artifact` and `deploy` skipped for a PR.
- **Independent QA of `4b055ed` (session `ses_d4dbdc64affeUnRb22PvNbwSvn`):** read-only verdict **FAIL** on two blockers: inaccurate/outdated claims in this review document, and `/register/resend` provider-failure mismatch where the challenge row rotated while the session retained the old id (later verify 401/resend 429). Non-blocking notes: unknown query parameters tolerated by `GET /admin/identity/reviews`; corrupt encrypted settings in `QmSms::settings()` may surface a 500; CSV/TXT literal import behavior matches the matrix.
- **Resend fix (`ed4e7de`):** `AccountLifecycleController::resendRegistration` now stores the rotated challenge id in the session before `deliver()`, so a provider `503` keeps resend recoverable after cooldown. Regression test `test_failed_provider_resend_keeps_rotated_challenge_bound_to_session` uses `Http::fake()` only. RED (`.zeenet/local/phpunit-resend-red.log`): expected 202 received 429 at `OtpDeliverySettingsTest.php:437`; `Tests: 96, Assertions: 3419, Failures: 1`. GREEN (`.zeenet/local/phpunit-resend-green.log`): `OK (96 tests, 3424 assertions)`.
- **Local gates on the final tree:** `python -B tools/check_contracts.py` PASS (57 OpenAPI operations); `python -B tools/zn_ops.py scan --all` PASS (`files=574 findings=0`); `python -B -m unittest discover -s tools/tests -p 'test_*.py' -v` PASS (27 tests); `python -B tools/zn_quality.py --base 7a59293f64560919579ffbcfb07c5e0baf991282` PASS; `git diff --check` clean.
- **Independent QA re-review of `ed4e7de` and corrected docs (same read-only session):** verdict **PASS** — both blockers resolved; regression test is meaningful and document claims corrected. Reviewer did not run tests or inspect GitHub checks; these remain the implementer's recorded local evidence to be verified by required CI on the final committed head. Residual non-blocking notes: unknown query parameters tolerated by `GET /admin/identity/reviews`; corrupt encrypted settings in `QmSms::settings()` may surface a 500.
- **HOLD / owner action:** required GitHub checks must be observed on the final PR #3 head after push. Merge and P3 acceptance remain **HOLD** under the owner's direction pending (1) the owner entering real QmSms settings in the product UI at `/settings/otp` and performing the saved-settings real probe to the owner's mobile, and (2) a separate owner decision after approvals/evidence. All P3 rows remain `pending` in `plan-status.json`. No real SMS, live-profile `localhost:8282`/dev-stack mutation (at this checkpoint), VPS/staging, second-member/device, D6, D7/GF-05, PERF-05, Horizon or P4 claim.

## 2026-12-26 owner-authorized local dev 8282 deployment (PR #3 candidate)

After the deployment prerequisites and owner UI steps were quoted, the owner directed «همه موارد اعمال کن». This was treated as a separate authorization to expose the `34325f0ced358de31b82adaf61d2af987926cc26` candidate on the active local dev stack at `http://localhost:8282` only after verified backup/restore and rollback drills. It did not authorize merge, P3 acceptance, the real SMS probe, live-profile mutation, P4, or external scope. No real SMS/provider call, token entry, secret/data printing, or `plan-status.json` change was performed; all P3 rows remain `pending`.

- **Before (backup at `20261226T125515Z`):** dev profile `zeenet-dev-*` (`APP_ENV=local`, `127.0.0.1:8282`) was active on `zeenet/panel:1.0.0-1215c2a27949` (`sha256:3b5701693d8318d803673fdb24d1233df379a5e3a5f7f259e19e91cbf250b13e`); test profile (`18080`) was untouched; live profile containers remained stopped on `zeenet/panel:1.0.0-ab4d50ad4e7e` and were not mutated.
- **Private backup and isolated restore drill:** ignored `.zeenet/local/dev-backup/20261226T125515Z/` captured a repeatable-read exported-snapshot PostgreSQL custom dump (28 tables, 84,919 bytes, sha256 `431f5fe193bc5f7863aaa55e0641fe5e3e01e7fa6314fcb22eda2fb6e47ed8e`) restored in isolated temporary `postgres:18.7-alpine` with all 28 tables matching row counts and md5 (PASS); Redis RDB (3,322 bytes, sha256 `a31780928459d96c5e3f70dc1be4e8428e13dbecbbc276673ae994999660481c`, 4 keys) restored in isolated temporary `redis:8.12.2-alpine` with matching key count (PASS); `panel_storage` tar (6 files), old `web/dist` tar (84 files, sha256 `298b23bfaa9f21c9054dccff99c91635009bdf6d367c30b1495217fe9cc3c9b9`), four dev secret files (archive sha256 `9c3202990f004442e23d13163a178746a2329b071cda9a8149eca3efe715e970`), pre-state metadata and manifest. Only sizes/hashes/metadata were recorded; no secret, token, private data, row content or raw log was printed or committed. After update, all 4 original Redis keys remain present (DBSIZE 4 -> 12; all additions are expiring cache keys).
- **Candidate build (`34325f0`):** on a clean worktree, `tsc -b` + `vite build` to ignored `.zeenet/local/dev-deploy/web-dist-next` produced 84 files / 2,153,060 bytes, index sha256 `a2a005069aad1853bd3f2fcb4f97eef26991cbbda2da438ea83a6729225e92b5`, including `/api/v1/settings/otp/test` probe wiring and owner labels; the previously served dist was stale (old `index.html` lacked the probe UI). Git Bash `bash infra/panel.sh dev build` produced `zeenet/panel:1.0.0-34325f0ced35` (`sha256:074b429daf09b53bb322e0a7d5ed70b799b87a7499fa334305656eadcf380a3d`, 45,649,855 bytes, revision `34325f0ced358de31b82adaf61d2af987926cc26`, version `1.0.0`).
- **Dev update and post-check:** Git Bash `bash infra/panel.sh dev update` switched `app`/`nginx` and refreshed `worker`/`scheduler`/`collector` on the candidate image (`data_services_touched=no`); candidate `web/dist` was installed. Candidate-first post-check PASS with zero failures: all seven `zeenet-dev-*` containers healthy/running, restart count 0; `/healthz`, `/api/v1/health`, `/api/v1/ready`, `/api/v1/version` (`34325f0...`), `/`, `/settings/otp` and assets 200 with matching hashes; `/api/v1/session` and `GET /api/v1/settings/otp` 401 unauthenticated; `POST /api/v1/settings/otp/test` unauthenticated returned 419 `{"message":"Session expired"}` (protected, no provider call); 28 tables and 14 migrations unchanged; only dynamic `outbox_leases`/`readiness_observations` rows changed; 6 storage files unchanged; 4 secret files byte-identical; dev volumes present; probe route `POST /api/v1/settings/otp/test` registered alongside GET/PUT.
- **Controlled rollback drill and return:** old `web/dist` was restored from the backup archive (84 files exact match, index sha256 `ae9fbf629718ad5a61e6936a08a8f2cbc1eb003da9a0d284283972ac96e68ba3`); Git Bash `bash infra/panel.sh dev rollback` switched to recorded previous `zeenet/panel:1.0.0-1215c2a27949` (`sha256:3b570169...`) healthy with old route list GET/PUT only, preserving data/secrets/storage/volumes. During rollback `/api/v1/version` reported the invoking checkout HEAD revision (`34325f0...`) because Compose `SOURCE_REVISION` comes from the current checkout, not the target image label; this helper limitation is recorded. Git Bash `bash infra/panel.sh dev update` then returned to the candidate (recording the old image as previous), candidate `web/dist` was reinstalled, and final post-check PASS with probe route and UI marker. `.zeenet/local/panel/state-dev.json` records active candidate `34325f0` (`2026-12-26T13:01:11Z`) and previous old `1215c2a` (`2026-12-26T13:00:13Z`). Future image rollback requires `bash infra/panel.sh dev rollback` from Git Bash and restoring old `web/dist` from the backup tar for a coherent UI; no DB downgrade is implied.
- **Limits and owner action:** local dev deployment only; no live-profile mutation, merge, P3 acceptance, VPS/staging/capacity/PERF-05, second-member/device, D6, D7/GF-05, Horizon/`ext-pcntl`, fresh-volume migration, P4, real owner login, token entry or real SMS/provider call. Merge and P3 acceptance remain **HOLD** pending the owner signing in at `http://localhost:8282`, entering real QmSms settings at `/settings/otp` («پیامک ورود»), saving, and running «آزمون ارسال با تنظیمات ذخیره‌شده» to the owner's primary mobile, followed by a separate owner decision and required approvals. Never paste tokens into chat or logs.

## 2026-12-26 owner-authorized admin OTP ownership finalization (pre-merge evidence)

The owner subsequently directed finalizing all accumulated changes as the latest product version, binding the administrator as the OTP owner, refreshing all served pages, saving the final version to `main`, and delivering it to the real local product at `localhost:8282`. This authorization covers the admin-owner behavior below, rebuilding/installing current-source `web/dist`, guarded PR #3 integration and local `live`-profile deployment after fresh verified backup/restore and rollback drills. It does not accept P3 rows, authorize P4, perform the owner's real SMS/provider probe, or start external VPS/staging/P11 work. `docs/07-plan/plan-status.json` remains unchanged and all P3 rows remain `pending`.

- **Implementation (`28bff98a295a950829445104df4cdbebf639a654` on PR #3):** added `App\Modules\Accounts\Contracts\AdminDirectory` and `DatabaseAdminDirectory` (deterministic lowest admin `panel_principals.id`), bound in `AppServiceProvider`; `QmSms::owner()` falls back to that contract only when `otp_settings` has no stored non-empty owner, preserving persisted owner mismatch fail-closed behavior; `QmSms::publicSettings()` returns complete schema-valid defaults (`DEFAULTS` intersected with `PUBLIC_FIELDS`) when unconfigured, never exposing token/configuration. New Providers migration `2026_12_26_000001_allow_owner_only_otp_settings` makes `configuration` nullable, inserts an owner-only `id=1` row only when no row and an admin exist, preserves any existing configured row, and on `down()` removes null-config placeholders and restores `NOT NULL`. Module boundaries remain intact (`Providers -> Accounts\Contracts` only; no Accounts file references `otp_settings`; no Providers file references `panel_principals`).
- **TDD RED:** `.zeenet/local/phpunit-admin-owner-red.log` on the pre-fix tree ran 100 tests with 2 errors and 2 failures: missing `AdminDirectory` binding/class (`BindingResolutionException`), nullable `configuration` rejected by the existing not-null constraint (`SQLSTATE 23502`), missing migration file, and admin fallback resolved `null` instead of the deterministic admin id. The new smoke payload assertions also failed against the refreshed current-source bundle until expectations were updated.
- **TDD GREEN:** `bash infra/panel.sh test test` → `OK (101 tests, 3545 assertions)` (`.zeenet/local/phpunit-admin-owner-final.log`). `AdminOtpOwnerTest` covers: admin without `otp_settings` row is owner, simulation login sends no provider request, `/api/v1/session` exposes `can_configure=true` and `/settings/otp` navigation, GET returns all eight schema-valid public defaults with no token/configuration; owner-only nullable placeholder can be configured through PUT password confirmation, stores encrypted token with admin owner and returns redacted settings with one credit lookup and no SMS send; migration backfills once for an existing admin, leaves the existing configured row byte/field-identical on re-run, and removes placeholders/restores not-null then re-applies; secondary admin and persisted `owner_id` mismatch stay fail-closed with no navigation/settings access.
- **Refreshed served frontend:** `pnpm --dir web exec tsc -b --pretty false`, `pnpm --dir web run lint`, `pnpm --dir web run build` PASS; fresh `web/dist` is 84 files / 2,153,060 bytes with `index.html` sha256 `a2a005069aad1853bd3f2fcb4f97eef26991cbbda2da438ea83a6729225e92b5`; harness build and `node tools/p2_components.mjs` PASS; `node tools/p2_shared_tests.mjs` PASS. `tools/panel_smoke.mjs` expectations for the current-source `OTP settings` PUT payload now include the existing `enabled` and `provider` fields; rerun PASS (`.zeenet/local/panel-smoke-admin-owner-green.log`, screenshots under `.zeenet/local/ui/`).
- **Static/local gates on `28bff98`:** `python -B tools/check_contracts.py` PASS (SMS fixture/negative checks, component schemas/references); `python -B tools/zn_ops.py scan --all` PASS (`files=578 findings=0`); `python -B -m unittest discover -s tools/tests -p 'test_*.py' -q` PASS (`Ran 27 tests ... OK`); `python -B tools/zn_quality.py --base 7a59293f64560919579ffbcfb07c5e0baf991282` PASS (static syntax, ledger, 239 local documentation links, safety scan, change/test pairing, 114 changed paths); `git diff --check 7a59293f64560919579ffbcfb07c5e0baf991282..HEAD` clean.
- **Independent read-only QA (`71e10ec`): PASS, no blocking findings.** The reviewer verified module boundaries, fail-closed ownership/public-settings behavior, migration up/down and configured-row preservation, RED/GREEN logs, smoke expectation alignment and unchanged plan rows. Non-blocking notes addressed/recorded here: stale top-level review status and commit list (updated in this docs checkpoint), missing `AdminDirectory` binding mention in [module boundaries](../02-architecture/module-boundaries.md) (updated), `down()` deletes null-configuration rows (currently only the owner-only placeholder can be null), `DatabaseAdminDirectory` deterministically selects the lowest-id `admin` principal without filtering `disabled_at` (fail-closed edge), and the RED log ran 100 tests before the `down()`/re-up test made GREEN 101 tests. The QA environment lacked shell/git, so it inspected files/logs only and did not rerun tests/CI; the exact-head GitHub checks below were observed separately. This verdict is independent technical QA, not GitHub approval, merge authorization or row acceptance.
- **Exact-head GitHub checks observed on `71e10ec`:** `static-gate` PASS (6s), `backend-gate` PASS (1m42s), `frontend-gate` PASS (1m22s), `lease-guard` PASS (2s), `trusted-lease-evaluator` PASS (7s); PR #3 `MERGEABLE`/`CLEAN` against `7a59293`. These must be re-observed on this docs commit's exact head before guarded merge.
- **Status at that pre-merge checkpoint (superseded by the final section below):** exact-head GitHub PR #3 checks on that docs commit, lease guard/refresh, independent docs-diff verification, guarded squash merge to `main`, fresh live-profile backup/restore/rollback drill, local `live` deployment and post-deploy verification were pending. No P3 acceptance, real provider/SMS call, external hosting, second-member/device, D6, D7/GF-05, PERF-05, Horizon/`ext-pcntl`, fresh-volume migration or P4 claim was made.

## 2026-12-26 guarded PR #3 merge and local `live` deployment (final checkpoint)

- **Independent docs QA and exact-head checks on `7e1e809`:** the read-only `zn-qa` follow-up verified diff `71e10ec..7e1e809` changed only `docs/02-architecture/module-boundaries.md` and `docs/07-plan/p3-local-candidate-review.md`, correctly handled the earlier non-blocking notes, left `plan-status.json` and all code/tests untouched, and returned **PASS** with no blocking findings. On exact head `7e1e809534f8c31ca4eb655c7625b397a8dad96f`, GitHub required checks all PASS: `static-gate` (5s), `backend-gate` (1m56s), `frontend-gate` (1m44s), `lease-guard` (2s), `trusted-lease-evaluator` (6s); PR #3 was `MERGEABLE`/`CLEAN`, non-draft, against base `7a59293`. The active lease was renewed/guarded (`owner=starqom`, base `7a59293`) and the PR was squash-merged with exact-head matching: `gh pr merge 3 --squash --match-head-commit 7e1e809...` produced `main` merge commit `d0c2c39a7904e435a658f3d9c0cee59cfdf49c9b` at 2026-12-26T14:16:59Z.
- **Main CI and final frontend:** GitHub push CI run `51959920236` on `d0c2c39` completed success: `static-gate`, `backend-gate`, `frontend-gate`, `release-artifact` success; `deploy` skipped (production readiness remains false). Local `main` was fast-forwarded to `d0c2c39` with a clean worktree; `pnpm --dir web run build` on final `main` PASS, producing `web/dist` with 84 files / 2,153,060 bytes and `index.html` sha256 `a2a005069aad1853bd3f2fcb4f97eef26991cbbda2da438ea83a6729225e92b5`.
- **Live pre-state, backup and isolated restore:** `dev` was stopped to free `localhost:8282`; the `test` profile (`18080`) stayed untouched; the existing stopped live stack was brought up in place on recorded `zeenet/panel:1.0.0-ab4d50ad4e7e` without recreating data containers or volumes (this pre-update startup used in-place container start rather than the panel start wrapper; all subsequent live update/rollback mutations ran through `infra/panel.sh ... --allow-live`). Pre-state capture recorded 6 containers, 3 volumes, 6 secret files, storage 0 files, Redis 0 keys, 13 tables / 10 migrations, one `otp_settings` row owned by an admin (boolean checks only). The private ignored backup `.zeenet/local/live-backup/20261226T141828Z/` PASSed: repeatable-read exported-snapshot PostgreSQL dump (13 tables, 27,442 bytes, sha256 `0b958830438b16df3eee9e4466bac6b31ad3ac5e9cf34dd739692de6fa158b4b`) restored in isolated temporary `postgres:18.7-alpine` with 13 tables PASS; Redis RDB (175 bytes, sha256 `f743994601f6ef8a019659c673af72b194a20a0c71066ff7bd8d972a514c32ec`, 0 keys) restored in isolated temporary `redis:8.12.2-alpine` PASS; `panel_storage` tar (0 files) PASS; `secrets.tar.gz` (6 files, sha256 `4b58af0831c601a0c0568ed16f863c3555000589c03e28a26e6a6b107bfc4206`) verified; legacy configs and manifest recorded. Only sizes, hashes and metadata were recorded; no secret, token, private data, row content or raw log was printed or committed.
- **Guarded live update to final `main`:** `bash infra/panel.sh live update --allow-live` from clean `main` `d0c2c39` PASSed, switching active image to `zeenet/panel:1.0.0-d0c2c39a7904` (`sha256:6d9d7f0bfa8636f0a7b343fe907fdcebce46a7fdaaec3eab3c2b94cdb6e82e32`, labels revision `d0c2c39a7904e435a658f3d9c0cee59cfdf49c9b`, version `1.0.0`, target `app`) with recorded previous `zeenet/panel:1.0.0-ab4d50ad4e7e` (`sha256:48a6d99cd44fef920b9f3bf724b6b2d2f295a8a14f1c01bfb1d502693d4a5911`), health healthy, `data_services_touched=no`, and state `.zeenet/local/panel/state-live.json` active `d0c2c39` / previous `ab4d50a`.
- **Post-deploy verification (PASS, zero failures):** all six live containers running with restart count 0; app/nginx/postgres/redis healthy; app/worker/scheduler on the exact active image and image ID. PostgreSQL and Redis data containers preserve their container IDs, creation timestamps, image IDs and mount sets; all 3 live volumes are preserved. Read-only HTTP checks returned 200 for `/healthz`, `/api/v1/health`, `/api/v1/ready` (PostgreSQL and Redis true), `/api/v1/version` (revision `d0c2c39...`), `/status` and `/`; served `/` matches `web/dist/index.html` sha256; all 7 SPA routes (`/`, `/settings/otp`, `/contacts`, `/recipients`, `/identity`, `/admin/identity`, `/users`) return 200 with the same index hash; both index assets return 200; unauthenticated `/api/v1/session` and `/api/v1/settings/otp` return 401. The live route list includes GET/PUT `/api/v1/settings/otp` and POST `/api/v1/settings/otp/test`; `migrate:status` shows 15 migrations `Ran`. Database now has 28 tables (13 original + 15 new) and 15 migrations including all five new P3 migrations (`2026_12_25_000001_create_p3_identity_and_otp_tables`, `2026_12_25_000001_create_recipient_snapshots`, `2026_12_25_000001_create_contacts_tables`, `2026_12_25_000001_create_wallet_tables`, `2026_12_26_000001_allow_owner_only_otp_settings`). Among original tables only runtime-dynamic `migrations` and `outbox_leases` changed; `otp_settings` (owner is admin, configuration nullable) and all other original tables match the pre-update row/md5 snapshot. The 6 live secret files match the backup snapshot; storage remains 0 files; Redis grew from 0 pre-existing keys to 4 runtime keyspace entries (none lost; snapshot restore verified 0 keys). Verification JSON remains ignored at `.zeenet/local/live-deploy/post_deploy_final_d0c2c39a7904.json`.
- **Controlled rollback drill and return:** `bash infra/panel.sh live rollback --allow-live` PASSed, switching active image back to recorded previous `zeenet/panel:1.0.0-ab4d50ad4e7e` (`sha256:48a6d99c...`) healthy with `data_services_touched=no`. Rollback verification confirmed all six containers running, data containers/volumes, secrets, storage and `otp_settings` preserved; existing-table differences versus pre-update remained only `migrations` and `outbox_leases`; HTTP health/ready/version/healthz returned 200 and `/` matched current `web/dist`. The first rollback verifier run reported FAIL solely because Docker returned the Redis mount list in a different order on the same mount set; after normalizing mount-set order, the check PASSed (no data/mount change). Rollback limitations: `/api/v1/version` reports the invoking checkout HEAD (`d0c2c39...`) because Compose `SOURCE_REVISION` comes from the current checkout rather than the target image label; rollback does not reverse migrations and kept current `web/dist`, so a real revert to `ab4d50a` would also need a compatible pre-change frontend build. `bash infra/panel.sh live update --allow-live` then returned active `d0c2c39` (previous recorded `ab4d50a`) and the final post-deploy verification PASSed again with the same preserved-state results.
- **Final state and HOLD/limits:** live profile is active at `http://localhost:8282` on `zeenet/panel:1.0.0-d0c2c39a7904` (`sha256:6d9d7f0b...`) with previous `zeenet/panel:1.0.0-ab4d50ad4e7e`; `dev` remains stopped with recorded active `34325f0`/previous `1215c2a`; `test` remains untouched on `18080`. No real QmSms/provider/SMS call, token entry, secret/data print, payment/commercial action, plan-row acceptance, P4, external/VPS/staging/P11, second-member/device, D6, D7/GF-05, PERF-05, Horizon/`ext-pcntl`, fresh-volume migration or production-readiness change occurred. `plan-status.json` remains unchanged (118 total / 27 accepted / 91 pending; P3-01..P3-09 pending; P4 pending). Owner action still required: sign in at `http://localhost:8282`, enter real QmSms settings in the product UI at `/settings/otp`, save, and run the saved-settings real probe to the owner's primary mobile; P3 acceptance remains **HOLD** pending that real evidence and a separate owner decision.
