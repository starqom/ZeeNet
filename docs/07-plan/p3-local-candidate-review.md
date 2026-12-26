# P3 Local Candidate Implementation and Independent QA Review

Prepared 2026-12-25/26 UTC against base `main` commit
`ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6` on isolated branch
`p3/identity-contacts-recipients-20261225`.

Candidate commits:

- `b4ba0f40fc07df793e7ab09c4c825a9f3280819b` — P3 backend, frontend, harness,
  tests, contracts and operation matrix.
- `1454e83d977c17ced0a11cb7676cdc3fc8a37176` — reject imports targeting
  soft-deleted contacts until restored.
- `34c55a9ef9741f1e9eea4abb36a9d4065e655c01` — atomic identity approval and
  free-plan gift issuance.
- `75afed89c4357e3a2349899340fe8b7db90109cd` ? owner-authorized OTP delivery
  modes/variable/settings extension and QA blocker fixes.

This is local synthetic verification evidence only. All P3 rows P3-01..P3-09
remain `pending` in [`plan-status.json`](plan-status.json); nothing here accepts
a row, authorizes merge, deploys to `localhost:8282`, starts P4, or claims real
SMS/provider, VPS/staging, second-member/device, D6, D7/GF-05, PERF-05 or
Horizon evidence.

## Delivered scope mapped to plan rows

- **P3-01 operation allowlist:** frozen API matrix in
  [`p3-01-operation-matrix.md`](p3-01-operation-matrix.md), OpenAPI `1.3.0`
  (56 operations verified against Laravel routes), legacy organization/subuser/
  collaborator/branch/Act-As routes not registered (404).
- **P3-02 account lifecycle:** registration OTP request/resend/verify, login
  request/verify, logout, recovery request/verify; canonical Iranian mobile
  normalization; six-digit two-minute single-use OTPs with atomic consume,
  three-failure invalidation, three issues per 15-minute window and 60-second
  resend; session/CSRF rotation and recovery session invalidation; simulated
  encrypted delivery store only; sign-up and forgot-password UI.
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
  preview report without contact side effects, formula rejection without
  execution, duplicate detection, safe neutralized errors CSV, commit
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
  and negative/missing-field checks; fresh route list matched all 56 OpenAPI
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
- `PUT /identity` ignores unknown JSON fields and
  `GET /admin/identity/reviews` ignores unknown query parameters, unlike
  endpoints that reject unknown inputs with 422.
- The browser component script requires the harness bundle to be built first;
  tooling-only ordering constraint.

## GitHub PR and exact-head checks

Candidate branch was pushed and published as
[PR #3](https://github.com/starqom/ZeeNet/pull/3) against `main`. Observed
exact-head required checks: `static-gate` PASS, `backend-gate` PASS,
`frontend-gate` PASS (including the bundled-Chromium browser component suite
`ZN_BROWSER_CHANNEL=bundled node tools/p2_components.mjs`), `lease-guard` PASS
(plus `trusted-lease-evaluator` PASS); `release-artifact` and `deploy` skipped
for a pull request as intended. Merge
remains **HOLD**: there is still no eligible independent GitHub review, and
Phase B server-side protection apply remains blocked because the repository has
only the single collaborator account. No self-approval or protection bypass was
attempted. Git publication is not deployment.

## Limitations and non-claims

External gates remain open: VPS/staging deployment, independent GitHub approval
and server-side protection enablement, second-member/device evidence, D6
commercial/provider contracts, D7/GF-05, real owner login/SMS/provider calls,
PERF-05 VPS/capacity/cost evidence, Horizon/`ext-pcntl`, fresh-volume migration
and P4. No live `localhost:8282` state was changed by this candidate.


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
  `?? ???? ???: {code}`) fields. Controlled state keeps saved/edited values when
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
  stale `'?? ???? ???: {code}'` instead of saved `'?? ????? ???: {code}'` after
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
  Local tooling tests `12 tests OK`; contracts PASS (56 operations); safety scan
  PASS (576 files, 0 findings); `git diff --check` PASS.
- **Limits/non-claims:** all automated provider interactions use `Http::fake()`
  and synthetic fixtures; no token printed or committed. This round did not send
  a real SMS, verify real delivery, or mutate live `localhost:8282`/dev stacks.
  Owner must configure and verify real provider settings in the product UI. No
  P3 acceptance, merge, VPS/staging, second-member/device, D6, D7/GF-05, PERF-05,
  Horizon/`ext-pcntl`, fresh-volume migration or P4 claim.

## Follow-up after integrating 7a59293 (2026-12-26)

On integration base 02fccdf the new tests first failed on the missing named template, per-issuance challenge and identity-field checks. The browser timed out waiting for the absent preview. The fixed implementation passed local isolated PHPUnit (95 tests, 3391 assertions), TypeScript and the P2/P3 component browser suite including 320px. Identity and OTP issuance now serialize on transaction-scoped PostgreSQL advisory keys. Each issue rotates the challenge UUID. Resend checks the previous generation inside the transaction. Tests cover invalid placeholders, legacy compatibility, disabling dispatch, rejection of recipient overrides and a throttled non-login probe using fake HTTP. QA independently reviewed the corrected implementation. Final acceptance awaits matching CI. Provider delivery remains owner-only.

The routing tests initially failed for misplaced external rows, invalid counts, role, missing receipt and absent context phase. The corrected router and validator passed all three scope tests. The synthetic dashboard test now labels its temporary receipt explicitly. Local shift, lease, safety, dashboard refresh, synthetic PostgreSQL and Redis restore and controlled rollback were exercised with verify_p0_05.py, verify_p0_06_07.py, verify_p0_08_09_10.py and verify_p0_14_16.py. No external acceptance follows.
