# P2-03 remediation and verification

The candidate replaces the handoff snapshot at 27c8018, where no authentication endpoint existed. That revision remains the P2-02 baseline. The 11 earlier tests had no login coverage. P2-03 stays pending until the revised evidence is accepted.

## Application path

- Single-host live mode uses production Laravel, a compiled React build and dedicated PostgreSQL and Redis data. The entry point is [documented in infra](../../infra/README.md). No public staging or second device is implied.
- The owner requires a real usable application throughout development. Only an Iranian mobile number and password can initiate login. A successful provider acknowledgement permits the server session to proceed to the OTP step. No public challenge identifier or sample token is used. New accounts and recovery remain separate P3 work.
- The one-time installation key protects initial provisioning. Database locking excludes a second bootstrap. Only the original administrator, outside support mode, may change the sender, pattern number, code variable, encoding and token after password confirmation. Credit lookup verifies token access before persistence. The token is encrypted and never returned.
- The owner authorized QmSMS transactional login use. The supplied REST v3 reference specifies POST sms/pattern-send with an Authorization header and a JSON string for message. The example uses an object. The administrator chooses one encoding. Dispatch attempts are persisted before the HTTP call, with no automatic retry after uncertain results. No general campaign or commercial operation is authorized.
- OTP expires in two minutes. Three failures block the current window across reissues. Issuance is limited to once per minute and three times per 15-minute window. Further request limits apply per session, source and normalized mobile. These are local defaults subject to operational review.
- Support access requires account-specific grants, an active target, a reason and the current support ID on reads. The ten-minute support context keeps the administrator as actor and logs decisions without message bodies. The server rechecks principal status, version, current grants and role. Account fields are explicitly projected.
- The installed Laravel SessionManager reads session.block. The API cookie is scoped to /api/v1. The UI requests session state from this API. The earlier template digest remains historical evidence only. The new login UI has separate smoke checks and has separate guest-screen approval.

## Evidence and limits

- All six migrations ran against a fresh PostgreSQL volume. The isolated suite passed 22 tests and 281 assertions, including two competing database clients, session revocation, account isolation, setup rollback, settings authorization, MFA and expiry. HTTP fakes are restricted to tests. The browser test in tools/panel_smoke.mjs checks the compiled form and real isolated API rejection. The earlier browser success using a fixture ID does not certify this new login flow.
- Production Nginx served the setup screen on loopback. A browser observed the secure HttpOnly cookie and populated non-secret fields. HTTPS connectivity to the public provider documentation was verified without a token. Actual account validation, first SMS delivery and successful live login require the owner's private input and are not claimed here.
- OpenCode reviewed the revised server code and two-step UI read-only and returned a static PASS. The reviewer did not execute PHPUnit or a live SMS transaction. Release approval, human handoff and a formal template review remain separate.
- Export the Laravel route list using `docker exec zeenet-test-app-1 php artisan route:list --path=api --json` to an ignored local JSON file. Run `python -B tools/check_contracts.py --oas-schema .zeenet/local/oas31.json --routes .zeenet/local/panel-routes.json`. All 15 method/path pairs matched OpenAPI 3.1 at this checkpoint.

## Guest UI review

QA and Police independently passed the guest login UI at web digest `ba1b11224292ad4d65ec6a473d5bedcc3231fc22b3018a4cecdda5a0d06d7f4e`. Nine widths from 320 to 1440 pixels passed the automated browser checks. The mobile and desktop result images show the guest login. The original and RTL baseline images are retained. The P1 result pair is archived locally under p1-0f67ba5. The corrected checks cover OTP field absence on validation failure, password toggle accessibility and a distinct network error message. Authenticated delivery is excluded from this visual verdict.
