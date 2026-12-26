# P3-01 — Permitted operation matrix (accounts, identity, contacts, recipients)

Status: implementation baseline for P3-01..P3-09. This matrix is the execution allowlist for the P3 customer/admin API. Any operation not listed is denied; legacy organization, subuser, collaborator, branch and Act-As routes are not registered and must return 404. Synthetic data only; no real SMS, payment, identity document or commercial value is used in tests. Exact gift/commercial values remain archive-only and are never specified here.

Legend: **Auth** = actor/session requirement (`customer` = own account scope, `admin+perm` = admin with live independent permission, `support` = active 10-minute support context with `X-Support-Id`). **Errors** omit the always-applicable `401` (no session), `419` (CSRF/media error on writes) and `429` (rate limit). **Data effect** describes durable writes. Negative tests are implemented in the referenced PHPUnit test files.

## Accounts and authentication

| ID | Method / route | Auth | Request | Success | Errors | Data effect | Negative tests |
|---|---|---|---|---|---|---|---|
| A-01 | `GET /api/v1/csrf` | public session | — | `{csrf, setup, defaults}` | — | session token | existing `PanelAccessTest` origin/query tests |
| A-02 | `POST /api/v1/login` | active principal credentials | `{mobile, password}` JSON | `202 {expires_in:120, resend_after:60}` | 422 invalid, 401 wrong/disabled, 429, 503 provider | login challenge only after credentials verified | `PanelAccessTest`, `AccountLifecycleTest` |
| A-03 | `POST /api/v1/login/verify` | pending login session | `{code}` JSON | `200 PanelSession` (session rotated) | 422, 401 expired/reused/3 failures/disabled | consume challenge atomically, set `mobile_verified_at`, rotate session | `AccountLifecycleTest` |
| A-04 | `POST /api/v1/logout` | session | `{}` JSON | `204` | — | close support, invalidate session | `PanelAccessTest` |
| A-05 | `GET /api/v1/session` | session | — | `PanelSession` incl. `mobile_verified`, `identity_status`, `admin_permissions` | — | none | `AccountLifecycleTest` |
| A-06 | `POST /api/v1/register` | public session | `{mobile, password}` JSON (password 8..72) | `202 {expires_in:120, resend_after:60}` | 409 mobile exists, 422 invalid, 429, 503 provider unavailable | registration OTP challenge; no account yet; no OTP in response/log | `AccountLifecycleTest` |
| A-07 | `POST /api/v1/register/resend` | pending registration session | `{mobile}` matching pending session | `202 {expires_in:120, resend_after:60}` | 401 no pending, 422 mismatch/invalid, 409 exists, 429 | reissue challenge under 60s/3-per-15min/3-failure limits | `AccountLifecycleTest` |
| A-08 | `POST /api/v1/register/verify` | pending registration session | `{code}` JSON | `200 PanelSession` (auto-login, rotated session) | 401 invalid/expired/reused/3 failures | atomic consume; create account, customer principal, incomplete identity profile | `AccountLifecycleTest` |
| A-09 | `POST /api/v1/recovery/request` | public session | `{mobile}` JSON | `202 {expires_in:120, resend_after:60}` (same for unknown mobile) | 422 invalid, 429, 503 provider unavailable for known active principal | recovery OTP challenge only for known active principal | `AccountLifecycleTest` |
| A-10 | `POST /api/v1/recovery/verify` | pending recovery session | `{code, password}` JSON (password 8..72) | `204` | 401 invalid/expired/reused/3 failures, 422 invalid password | atomic consume, replace password hash, increment `session_version` (all prior sessions invalid) | `AccountLifecycleTest` |
| A-11 | `GET /api/v1/csrf`, registration/recovery delivery | simulated channel | no provider configured in local/testing | delivered out-of-band only to simulated encrypted delivery store | 503 in production/non-simulated without provider | OTP never returned in HTTP body or logs | `AccountLifecycleTest` asserts body and log absence |

OTP rules apply to every challenge (login, registration, recovery): 6 digits, 2-minute expiry, single use consumed atomically, 3 failed attempts invalidate the challenge, at most 3 issues per 15 minutes, 60-second resend interval.

### Owner OTP delivery settings and provider dispatch (2026-12-26 owner-authorized extension)

| ID | Method / route | Auth | Request | Success | Errors | Data effect | Negative tests |
|---|---|---|---|---|---|---|---|
| A-12 | `GET /api/v1/settings/otp` | owner admin, no support context | — | `{provider, enabled, from, mode, pattern_id, variable, format, template}`; `token` never returned; legacy/malformed rows normalize to valid public defaults (`mode=pattern`, `variable=verification-code`, positive integer `pattern_id`, `format=string`, default template) | 401, 403 | none | `PanelAccessTest`, `OtpDeliverySettingsTest` |
| A-13 | `PUT /api/v1/settings/otp` | owner admin + current password + CSRF header | `{provider?, enabled?, from, variable, password, mode?, pattern_id?, format?, template?, token?}`; omitted `mode` defaults to `pattern` for both validation and storage; `mode=pattern` requires `pattern_id` (1..2147483647) and `format` (`string|object`); `mode=text` requires non-empty `template` (≤500, contains the configured variable in braces or legacy `{code}`, no control chars); fields for the inactive mode are ignored and prior stored values retained (never stored as null); blank/omitted `token` preserves encrypted token; `variable` matches `[a-zA-Z_][a-zA-Z0-9_-]{0,63}` and defaults to `verification-code` | `200` public settings without token | 401, 403 wrong password/non-owner/support, 422 invalid/conditional field missing, 429, 503 provider credit lookup failed | provider `my/credit` must return status 200 and numeric credit before encrypted save of normalized whitelist; mode switch keeps stored token and inactive fields; `QmSms::save()` re-validates template/bounds directly; no token in response or audit | `PanelAccessTest`, `OtpDeliverySettingsTest` |
| A-14 | `POST /api/v1/setup` | uninitialized install + setup key + CSRF header | setup key, owner mobile/password, required OTP `token`, `from`, `variable` and mode fields (omitted `mode`/`pattern` default with `pattern_id`/`format`, or `mode=text` with `template`; inactive fields ignored) | `204` | 403 bad setup key, 404 already initialized/uninitialized, 422 invalid, 429, 503 provider credit lookup failed | creates owner principal + encrypted OTP settings atomically | `OwnerSetupTest`, `OtpDeliverySettingsTest` |
| A-15 | `POST /api/v1/settings/otp/test` | owner, current password, CSRF, no delegation | password only, no recipient override | 202 provider accepted, receipt unknown | 401,403,419,422,429,503 | one probe per five minutes to stored owner mobile, no auth challenge | `OtpDeliverySettingsTest` |

For every configured provider challenge (login, registration, recovery) credentials are validated before any dispatch. Pattern mode posts to fixed QmSms REST v3 path `sms/pattern-send` with `from`, `recipients`, `pattern_id`, `type: 0` and `message` containing `[variable => code]` as a JSON string (`format=string`) or object (`format=object`). Text mode posts to `sms/send` with `from`, `recipients`, `message` equal to the stored template after replacing `{code}` with the six-digit code, and `type: 0`. Before the HTTP POST an `otp_dispatches` row is inserted as `UNKNOWN`; it becomes `ACCEPTED` only when HTTP succeeds, provider `return.status` is 200 and `messageid` is positive numeric. Otherwise it remains `UNKNOWN` and the request returns 503 with no automatic retry. Automated tests use `Http::fake()` and synthetic fixtures only; no real provider token is printed or returned.

## Identity and document review

| ID | Method / route | Auth | Request | Success | Errors | Data effect | Negative tests |
|---|---|---|---|---|---|---|---|
| I-01 | `GET /api/v1/identity` | customer own; support masked read (`X-Support-Id`) | — | owner: profile with `bank_card_masked` (never raw bank card), status, docs metadata; support: `{status, masked_name, mobile_verified, support_read_only:true}` only | 403/404 for other scopes | none; sensitive support reads denied | `IdentityAccessTest` |
| I-02 | `PUT /api/v1/identity` | customer own | JSON fields `first_name, family_name, national_id, birth_certificate_number, address, birth_date, bank_card` (any subset; each validated) | `200` identity projection | 422 invalid, 409 duplicate national ID (even disabled account)/locked submitted or approved, 403 support or admin | encrypt national ID/birth certificate/bank card; HMAC national ID; last4 only for display; status remains incomplete/rejected | `IdentityAccessTest` |
| I-03 | `POST /api/v1/identity/documents` | customer own, multipart | `kind` in `national_id_card,birth_certificate`, `file` ≤5 MiB content-validated PDF/PNG/JPEG | `201 {id, kind, original_name, mime, size, uploaded_at}` | 422 type/size/content/missing, 409 submitted/approved, 403 support, 419 missing CSRF/origin | private random path under `storage/app/private/identity/{account}/`; metadata row | `IdentityAccessTest` |
| I-04 | `GET /api/v1/identity/documents/{document}` | customer owner | — | binary attachment, `application/pdf`/`image/png`/`image/jpeg`, `nosniff`, `private, no-store` | 404 other account/missing, 403 support/admin direct | audit not required for owner; access checked per request | `IdentityAccessTest` |
| I-05 | `POST /api/v1/identity/submit` | customer own | `{}` JSON | `200 {status:"submitted", submitted_at}` | 409 already submitted/approved or incomplete fields/documents, 403 support | status `submitted`; requires every mandatory field, verified mobile and both document kinds | `IdentityAccessTest` |
| I-06 | `GET /api/v1/admin/identity/reviews` | admin + live `identity.review` | optional `status` filter | `{items:[...], total}` (reviewer sees mandatory profile and document metadata, bank card masked only) | 403 missing permission or support | audit `identity.reviews.read` allowed/denied | `IdentityAccessTest` |
| I-07 | `GET /api/v1/admin/identity/documents/{document}` | admin + live `identity.review` | — | private attachment download | 403 missing permission/support, 404 missing | audit `identity.document.read` | `IdentityAccessTest` |
| I-08 | `POST /api/v1/admin/identity/reviews/{account}/decision` | admin + live `identity.review` | `{decision:"approve"|"reject", reason?}` (`reason` required for reject) | `200 {status, gift:{status, credit_issued}}` | 409 not submitted, 422 missing reason/docs, 403 permission/support, 404 unknown | transaction updates review fields; approve triggers Finance free-plan gift contract once; audit `identity.review` allowed/denied | `IdentityAccessTest`, `GiftWalletTest` |

Mobile verification (`mobile_verified_at`) is independent from `identity_profiles.status` (`incomplete|submitted|approved|rejected`). Operations requiring full verification check `approved` server-side each request.

## Admin permissions and legacy removal

| ID | Method / route | Auth | Request | Success | Errors | Data effect | Negative tests |
|---|---|---|---|---|---|---|---|
| P-01 | `GET /api/v1/admin/permissions/{principal}` | admin + live `admin.manage` | admin target UUID | `{principal_id, permissions:[...]}` | 403, 404 unknown/non-admin | audit | `IdentityAccessTest` |
| P-02 | `PUT /api/v1/admin/permissions/{principal}` | admin + live `admin.manage` | `{permissions:[known keys]}` | `200 {principal_id, permissions:[...]}` | 403, 422 unknown key, 404 | grant/revoke independent rows with actor/time; live check next request; audit `admin.permissions.update` | `IdentityAccessTest` |
| P-03 | `/api/v1/organizations*`, `/api/v1/subusers*`, `/api/v1/collaborators*`, Act-As routes | none | any | — | 404 (not registered) | none | `IdentityAccessTest` |
| P-04 | direct object ID to another account | customer | any P3 object route | — | 404 without existence leakage | denied audit where applicable | `IdentityAccessTest`, `ContactsTest`, `RecipientsTest` |

Known admin permission keys: `admin.manage`, `identity.review`, `contacts.restore`, `line.manage`, `inbox.read`, `audit.read`. `line.manage` and `inbox.read` are checked separately from each other; independent from account-scoped `panel_grants` used only for support target access.

## Support access (Act-As removed)

| ID | Method / route | Auth | Request | Success | Errors | Data effect | Negative tests |
|---|---|---|---|---|---|---|---|
| S-01 | `GET /api/v1/admin/support-targets` | admin + both account grants `support.open`,`account.read` | existing query filters | existing list payload | 403 customer/support/missing grants | audit allowed/denied | existing `PanelAccessTest` |
| S-02 | `POST /api/v1/accounts/{account}/support` | admin + grants, reason ≤160 | `{reason}` JSON | `200 PanelSession` with `support_id` and target `account_id` | 404 self/unknown/missing grants, 422 blank/long | 10-minute server-side context row, audit | existing `PanelAccessTest` + `IdentityAccessTest` |
| S-03 | `DELETE /api/v1/support` | admin sign-in + matching `X-Support-Id` | — | `200 PanelSession` no support | 404 stale/mismatch | close context, audit | existing `PanelAccessTest` |
| S-04 | support read of `GET /api/v1/identity`, `GET /api/v1/contacts`, `GET /api/v1/contacts/{id}`, `GET /api/v1/notebooks*` | active support + matching `X-Support-Id` | — | masked read-only projection; identity status/masked name only; contacts masked number/name, no custom values | 403 missing header or expired/revoked; 404 wrong id | audit `support.read` where applicable | `IdentityAccessTest` |
| S-05 | support mutation/private read: `PUT/POST/DELETE /identity*`, document downloads, contacts mutations, imports, recipients, wallet, admin queues | active support | any | — | 403 (or 404 for non-owned), never allowed by support alone | denied audit | `IdentityAccessTest`, `ContactsTest`, `RecipientsTest` |
| S-06 | admin actions under support | active support | admin review/permission routes | — | 403 | support never elevates admin permissions; audit actor remains admin | `IdentityAccessTest` |

All audits record actor, target account (nullable), action, time and outcome only — never OTP, password, bank card, national ID or document payload.

## Contacts, notebooks, custom fields

| ID | Method / route | Auth | Request | Success | Errors | Data effect | Negative tests |
|---|---|---|---|---|---|---|---|
| C-01 | `GET /api/v1/notebooks` | customer own; support masked read | optional `include_deleted=1` | `{notebooks:[{id,name,contact_count,fields,created_at,updated_at,deleted_at}]}` | 403 support mutation not applied | none | `ContactsTest` |
| C-02 | `POST /api/v1/notebooks` | customer own | `{name}` 1..100 | `201` notebook | 422 blank/long, 403 support | create account-scoped notebook | `ContactsTest` |
| C-03 | `PATCH /api/v1/notebooks/{notebook}` | customer owner | `{name}` | `200` notebook | 404 other account/deleted, 422, 403 support | rename | `ContactsTest` |
| C-04 | `DELETE /api/v1/notebooks/{notebook}` / `POST .../restore` | customer owner | `{}` | `204` / `200` | 404 other account | soft delete/restore notebook; memberships preserved | `ContactsTest` |
| C-05 | `POST /api/v1/notebooks/{notebook}/fields` / `DELETE .../fields/{field}` | customer owner | `{name}` 1..60; max 20 fields | `201 {id,name}` / `204` | 404 other account, 409 duplicate name, 422, 403 support | custom definition on notebook; delete removes key from memberships | `ContactsTest` |
| C-06 | `GET /api/v1/contacts?q=&notebook_id=&include_deleted=&page=&per_page=` | customer own; support masked read | — | paginated shared profiles; owner sees canonical mobile; phone search normalizes Persian/Arabic digits and preserves leading zero through canonicalization | 404 cross-account notebook filter, 422 bad query, 403 support mutation only | none | `ContactsTest` |
| C-07 | `POST /api/v1/contacts` | customer own | `{notebook_id?, mobile, first_name?, last_name?, custom_values?}` | `201` new shared profile; `200 {created:false}` attaches existing shared contact to notebook | 422 invalid mobile/value, 409 deleted contact requires restore, 404 other notebook, 403 support | shared profile + membership; duplicate create does not duplicate profile | `ContactsTest` |
| C-08 | `GET /api/v1/contacts/{contact}` | customer own; support masked | — | profile + notebooks + membership custom values (support omits custom values) | 404 cross-account/deleted? include deleted only owner with flag; default cross-account 404 | none | `ContactsTest` |
| C-09 | `PATCH /api/v1/contacts/{contact}` | customer own | `{first_name?, last_name?}` | `200` shared profile | 404 other account, 422, 403 support | edit appears in every notebook membership | `ContactsTest` |
| C-10 | `DELETE /api/v1/contacts/{contact}` / `POST /api/v1/contacts/{contact}/restore` | customer own | — / `{}` | `204` / `200` | 404 other account, 403 support | soft delete/restore shared profile; memberships retained | `ContactsTest` |
| C-11 | `DELETE /api/v1/notebooks/{notebook}/contacts/{contact}` | customer own | — | `204` | 404 other account/membership | remove membership only; shared profile stays | `ContactsTest` |
| C-12 | `PATCH /api/v1/notebooks/{notebook}/contacts/{contact}` | customer own | `{custom_values:{fieldId:string|null}}` | `200 {contact_id, notebook_id, custom_values}` | 422 unknown field/not member/too long, 404 cross-account, 403 support | membership custom values never share across notebooks | `ContactsTest` |
| C-13 | `POST /api/v1/admin/contacts/{contact}/restore` | admin + live `contacts.restore` | `{}` | `200` restored contact | 403 missing permission/support, 404 unknown | restore soft-deleted contact, audit | `ContactsTest` |
| C-14 | `POST /api/v1/contacts` duplicate in same notebook | customer own | same canonical mobile | `200 created:false`, no second profile/membership | — | idempotent attach | `ContactsTest` |

## Contact import

| ID | Method / route | Auth | Request | Success | Errors | Data effect | Negative tests |
|---|---|---|---|---|---|---|---|
| F-01 | `GET /api/v1/contacts/imports/sample` | customer own | — | `text/csv` sample header and `09XXXXXXXXX` placeholder (no valid phone literal) | 403 support | none | `ContactsTest` |
| F-02 | `POST /api/v1/contacts/imports` | customer own, multipart | `notebook_id`, `file` ≤10 MiB, ≤100,000 data rows; XLSX/CSV/TXT; optional `mapping` JSON | `201 {id, summary:{total,valid,invalid,duplicate,conflict}, columns, mapping, rows:[preview]}` | 422 bad type/size/content/rows/mapping/header, 404 other notebook, 419, 403 support | parse only; store import + row report; no contacts created; XLSX formulas never evaluated and marked/rejected | `ContactsTest` |
| F-03 | `GET /api/v1/contacts/imports/{import}` | customer owner | — | report summary/status/rows | 404 other account, 403 support | none | `ContactsTest` |
| F-04 | `GET /api/v1/contacts/imports/{import}/errors.csv` | customer owner | — | safe CSV attachment; cells starting `= + - @ tab CR` neutralized with leading apostrophe | 404 other account, 403 support | none | `ContactsTest` |
| F-05 | `POST /api/v1/contacts/imports/{import}/commit` | customer owner | `{strategy:"keep_existing"|"fill_empty"|"replace", confirm_replace?:bool}` | `200 {status:"committed", summary, committed:{...}}` | 422 replace without `confirm_replace:true`/bad strategy, 404, 409 already committed, 403 support | transaction: valid rows create profile+membership; conflict rows follow strategy; duplicates after first skipped; import committed once | `ContactsTest` |
| F-06 | file validation | customer own | fake extension/MIME mismatch, NUL/binary, >size, >rows, formula XLSX | — | 422 | no persisted contact/import side effects | `ContactsTest` |

Duplicate handling: first occurrence of a canonical mobile in the file is evaluated against existing contacts; later occurrences are `duplicate` and skipped. A canonical mobile matching a soft-deleted contact is a `conflict` with message `deleted contact requires restore` and its commit row is rejected without attaching, updating, or restoring the hidden contact. Conflict rows apply only on commit with the chosen strategy; `replace` requires explicit `confirm_replace=true`. CSV/TXT values are stored literally and never evaluated; XLSX cell formulas are detected from `<f>` without reading/executing cached results and the row is rejected.

## Recipient snapshots

| ID | Method / route | Auth | Request | Success | Errors | Data effect | Negative tests |
|---|---|---|---|---|---|---|---|
| R-01 | `POST /api/v1/recipients/snapshots` | customer own + admin-approved identity | `{notebook_ids?:[], contact_ids?:[], manual?:[string]}` | `201 {id, unique_count, duplicate_count, submitted_count, created_at, items:[{mobile, first_name, last_name, source}]}` | 403 identity not approved/support, 404 other-account notebook/contact/deleted, 422 invalid manual/empty | canonical dedupe across notebooks/contacts/manual; copy frozen encrypted mobile/name rows; count unique recipients once | `RecipientsTest` |
| R-02 | `GET /api/v1/recipients/snapshots` | customer own | — | `{snapshots:[{id,unique_count,duplicate_count,created_at}]}` | 403 support | none | `RecipientsTest` |
| R-03 | `GET /api/v1/recipients/snapshots/{snapshot}` | customer own | — | snapshot with frozen items | 404 other account, 403 support | none | `RecipientsTest` |
| R-04 | frozen snapshot after contact edits/deletes | customer own | — | still returns original mobile/names | — | none | `RecipientsTest` |
| R-05 | duplicate inputs | customer own | same canonical mobile via notebook, contact and manual | `unique_count == item count`, `duplicate_count == skipped`, no extra item/charge | — | enforced by unique `(snapshot_id, mobile_key)` | `RecipientsTest` |

## Wallet/gift contract boundary (no P5 spend engine)

| ID | Contract / operation | Auth/condition | Success | Denials/no effect | Data effect | Negative tests |
|---|---|---|---|---|---|---|
| G-01 | Finance `GiftEntitlements::issueFreePlanGift(account)` | active account + identity approved + secret gift config | `issued` once with 7-day expiry and one gift ledger entry | `not_eligible` before approval; `disabled`; `configuration_missing` records entitlement without credit; repeat `already_issued` | insert entitlement unique `(account, kind='free_plan', panel_key='')`; conditional ledger entry from secret amount | `GiftWalletTest`, `GiftRaceTest` |
| G-02 | Finance `GiftEntitlements::confirmPanelPurchaseGift(account, panelId, purchaseRef)` | active + approved + caller-confirmed successful purchase + secret config | `issued` once per distinct panel; same panel retry/purchase `already_issued`; distinct panels each eligible | incomplete identity/disabled; same `purchaseRef` reused for a different panel → `conflict`; missing config no credit | entitlement unique `(account, kind='panel_purchase', panel_key)`; purchaseRef uniqueness; one ledger per entitlement | `GiftWalletTest`, `GiftRaceTest` |
| G-03 | Finance `WalletBalance::availableRials(account)` | active account | sum of unexpired gift credits and never-expiring deposits | disabled returns 0 without deleting balance; restore re-exposes unexpired balance | read-only over ledger | `GiftWalletTest` |
| G-04 | Finance `recordDeposit` internal boundary | active account, positive integer rial ref idempotent | one deposit entry | duplicate ref `already_recorded`; disabled | deposit `expires_at` always null | `GiftWalletTest` |
| G-05 | expiry boundary | gift issued at `t` | active while `now < t+7d` | expired at `now >= t+7d`; deposits never expire | entitlement status stays issued; ledger row retained | `GiftWalletTest` |

Exact gift amounts are read only from `ZN_GIFT_FILE` secret JSON at runtime; missing/invalid file issues no gift and no amount is documented, returned by a public route, or written to a log. No top-up, spend, refund, panel purchase or payment route is added in P3; P5 consumes these contracts.

## Governance and open external gates

- `main` protection, independent GitHub approval and second-member evidence remain external gates; `P3` candidate publication stays PR-only under lease. No direct `main` push.
- VPS/staging, D6/commercial operations, D7/GF-05, real provider/SMS, PERF-05, Horizon, second device/member remain open; P4 is not started.
- Test commands and run results are recorded in the change delivery receipt; plan ledger rows stay non-accepted until independent review and evidence exist.

### Owner delivery probe
POST /api/v1/settings/otp/test accepts only the current password with session and CSRF. Deny delegated or non-owner sessions and recipient overrides. One call per five minutes to the stored owner's mobile. A 202 acknowledges provider acceptance only. Never retry an ambiguous result automatically. Test with synthetic HTTP transport.
