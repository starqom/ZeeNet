# ZeeNet V5 — Phase Handoff

Prepared 2026-12-21 UTC against baseline `39616605d60d76cab1e964d52e3c0910ed27fad4`.

This is the working handoff between the OpenCode verification/memory session and Codex (sole product-code author) or the next OpenCode session. It is not a status ledger: read [`plan-status.json`](07-plan/plan-status.json) as the sole authority for rows, counts, receipts, and percentages.

## State at handoff

- **Repository:** `main` at `39616605d60d76cab1e964d52e3c0910ed27fad4`, equal to `origin/main`, tracked worktree clean before this docs-only memory update. `3961660` is the current baseline; `27c8018` is the historical baseline before the authentication changes landed.
- **Phase:** P2 active. P2-01 and P2-02 are accepted. **P2-03 is `pending` with `receipt: null`** and **P2-04 is `pending` with `receipt: null`**; all P3 rows are pending. No phase-end protocol has been run for P2.
- **Lease:** the previous lease was released at base `3961660`; this memory update is published through the official watcher by an authorized lease holder, and the lease is released again after publication. Confirm `python -B tools/zn_lease.py status` before any write.
- **Services:** live stack healthy at `127.0.0.1:8282`, isolated test stack healthy at `127.0.0.1:18080`; both `/api/v1/ready` report PostgreSQL and Redis ready and `/api/v1/version` reported revision `3961660` before this docs-only update. Live/test are separate Compose projects. Publishing docs does not restart or redeploy either service.
- **Owner-facing report:** must be Persian and follow the real-execution report format; never claim tests not run. Full read-only matrix of decisions vs implementation is in [project memory](PROJECT_MEMORY.md).

## What was verified in this round

| Check / role | Real result at `3961660` | Evidence |
|---|---|---|
| `zn-backend` / `zn-database`: `check.py backend` | exit 0, `OK (22 tests, 281 assertions)`, about 25.8s; `same_head=true`, `tracked_clean=true`; rerun by `zn-database` | `.zeenet/local/opencode/runs/backend-1797853452231334700.json` (latest; also `11:29`, `07:00`, `06:56` runs) |
| `zn-qa`: `check.py browser` | exit 0; PASS guest/responsive/password form, invalid login rejected, no session; script covers nine widths 320–1440, password toggle, no challenge/code after failure, network error, `/api/v1/session` 401 | `.zeenet/local/opencode/runs/browser-1797852557489979500.json`; screenshots `.zeenet/local/ui/login-*.png` |
| `zn-architect` / `zn-devops`: `check.py contracts` | exit 0; 15 Laravel operations match OpenAPI; OpenAPI 3.1 structure/component refs pass; `sms.result.v1` fixture and negative/missing-field checks pass | `.zeenet/local/opencode/runs/contracts-1797853420447634300.json` (latest) |
| `zn-frontend`: `check.py frontend` | exit 0; TypeScript build, empty error output | `.zeenet/local/opencode/runs/frontend-1797852757020912200.json` |
| `zn-reviewer`: `check.py lint` + read-only route review | lint exit 0; static PASS for `GET /api/v1/accounts/{account}` and its negative tests, limited to that route; reviewer did **not** run PHPUnit | `.zeenet/local/opencode/runs/lint-1797852766956293700.json` |
| `zn-frontend-qa`: `check.py template` | exit 0; `local_pngs_verified=true`, `metadata_verified=true`, `web_digest=ba1b1122…`; integrity check, not independent UI acceptance | `.zeenet/local/opencode/runs/template-1797852742937791200.json` |
| `zn-police`: `check.py police` | exit 0; `scan=PASS mode=all files=429 findings=0` (before this docs-only change; re-scan required before publish) | `.zeenet/local/opencode/runs/police-1797852550293877800.json` |
| `zn-governance` / `zn-efficiency`: `check.py diff` | exit 0, empty output, clean tracked tree; efficiency could not read local files due permission, so no savings estimate is claimed | `.zeenet/local/opencode/runs/diff-1797852894120975000.json` |
| `zn-analyst` | Static extraction of 3 supported claims and 3 gaps (shell blocked; no tests run) | Report in this session |
| `zn-product-manager` | Static decision-to-product matrix; shell/desktop superprompt blocked; no tests run | Matrix summarized in [project memory](PROJECT_MEMORY.md) |
| `zn-prompt` | Drafted P2-04 execution brief from repository files; desktop superprompt unread due permission; no code or tests | Brief below |
| Runtime readiness | live/test `/api/v1/ready` ready, `/api/v1/health` ok, `/api/v1/version` revision `3961660`; containers healthy | Read-only local HTTP checks |

**Not run / not verified:** real owner login, real QmSms credit call or SMS delivery, fresh-volume migration from scratch, authenticated browser flows (support banner/cache/tab isolation), performance/resource benchmarks, P2-04 transport tests, VPS/second-device/Phase B/D6/D7 external evidence, and P2 phase-end. The candidate document claims about the fresh volume/UI QA-Police review are document claims, not independently reproduced here. The check wrapper stores only the summary tail in its run JSON; per-test logs are not retained there.

## Continuation point

### 1. P2-03 — close evidence gaps before any acceptance receipt

P2-03 remains pending. Code exists at `3961660` and the local suite passes, but closure requires:

1. Add missing negative/security tests required by [ADR-0004](02-architecture/adr-0004-local-account-boundaries.md): cache isolation and cross-account tab switching; cover any other claimed session/revocation/concurrency scenario the evidence document lists. Keep existing direct-route, other-account, revocation, expiry, CSRF, logout, and setup tests passing.
2. Fix the review document's "MFA" claim: current tests re-confirm password for settings, not an independent second factor. Either correct the wording or implement/test a genuine independent factor if one is claimed. Also pin the reviewed revision and record actual counts.
3. Re-run the affected gates on the final candidate revision (PHPUnit, browser, contracts, police scan, lint/frontend as applicable) and obtain independent QA/Police/security review on that exact revision. A static review or author's local run alone is not acceptance.
4. Only then let an authorized writer update the ledger `receipt`/status per schema and regenerate the dashboard. Until then, keep `status: pending`, `receipt: null`, with a short factual `compliance_note` if the authorized writer records the gaps; do not change counts or claim phase progress.
5. Real owner login/first SMS delivery stays a separate, owner-performed live verification; never ask for or print secrets/OTP/phone data.

### 2. P2-04 — proposed bounded execution brief (not started; pending)

Current facts (`zn-devops`/`zn-database`): `composer.json` has only Laravel framework + `pdo_pgsql` + `redis` (no Horizon, no `ext-pcntl`/`ext-posix`); `config/queue.php` and `config/horizon.php` do not exist; no worker/scheduler/horizon Compose service; `infra/panel.sh` only migrates and checks readiness; no outbox/inbox/lease tables exist; Redis currently holds session/cache only; OTP delivery uses `DB::afterCommit` with no durable outbox. `sms.result.v1` JSON schema exists and is validated by `check.py contracts`. This does not prove async readiness.

Suggested target files (new work, subject to author/architect confirmation of module edges and composer/Compose changes):
- `app/Modules/Infrastructure/Contracts/{Outbox,Inbox,Lease}.php` (or an approved placement consistent with `docs/02-architecture/module-boundaries.md` and module boundary tests)
- `app/Modules/Infrastructure/{PostgresOutbox,RedisWakeup}.php` and `app/Modules/Infrastructure/Migrations/2026_12_21_000010_create_transport.php`
- `config/queue.php`, worker/scheduler services in `infra/compose.panel.yaml` (and a decision/record on Horizon vs a queue driver, since architecture names Horizon), plus scheduler/worker startup hooks
- `tools/verify_p2_04.py`, `tests/Feature/OutboxTransportTest.php`, `tests/Feature/TransportFailureTest.php`
- updates to `tests/Feature/ModuleBoundaryTest.php` and `docs/02-architecture/module-boundaries.md`

Acceptance criteria to prove with real tests, not documents:
- **Contract:** versioned JSON messages matching `sms.result.v1` (schema version 1, `id`, `account_id`, `correlation_id`, timestamps, payload `occurrence_id/attempt_id/idempotency_key/fence/outcome`); reject/quarantine unknown versions/extra fields; no PHP serialization; Redis wakeups carry IDs only and never message bodies or secrets.
- **Durability/idempotency:** one accepted event produces one outbox row; rollback produces zero; unique `(account_id, event_id)` and unique `(account_id, occurrence_id, effect_key)`; duplicate delivery yields one inbox row and one effect; attempt persisted before provider call; only unexpired lease/fence owner may complete; stale fence commits zero rows; `UNKNOWN` never auto-resends.
- **Positive:** commit → outbox row; two workers → one provider call/one effect; priority then FIFO; recovery after worker kill between claim/call/commit.
- **Negative:** wrong account, stale fence, mismatched correlation/attempt, duplicate event, unsupported version/extra field, direct cross-module access, secret/PII in Redis or logs all rejected with zero effects.
- **Outage/recovery:** real Redis stop keeps queue rows in PostgreSQL and resumes after restart; PostgreSQL outage preserves attempts/leases; expired lease can be claimed with a higher fence; backpressure/cap returns a clear error with no half-written rows.
- **Stop conditions:** schema/superprompt mismatch, unresolved Horizon decision, any failing baseline test, duplicate/missing effect, double execution, boundary breach, or payload/secret in Redis. **Rollback:** stop new workers/scheduler, revert code/queue config to prior commit, preserve volumes/data, drop only new tables after drain/backup and never `docker compose down -v`.

### 3. Later phases

- P2-05 through P2-10 remain pending; P3-01 through P3-09 remain pending and require an explicit owner command before starting. P3 work must follow ADR-0004 and the matrix in [project memory](PROJECT_MEMORY.md): registration/recovery, mandatory identity incl. bank-card number with masking, admin grants, controlled support UI, contacts/shared profile/custom fields, file import/recipients, single wallet balance with seven-day gift expiry. No P4 work without a new owner command.

## Open items, blockers, and owner decisions

- **P2-03:** pending acceptance; missing cache/tab tests and honest MFA wording; needs independent review + verified evidence. Not blocked on external VPS.
- **P2-04:** unimplemented; local work can proceed once author/architect chooses and records queue/Horizon approach and module edge; no real SMS during tests.
- **Owner-dependent:** explicit command for P3; real provider/setup settings and live login/SMS verification performed by the owner through the product UI; commercial/finance decisions remain P5/owner. Do not request secrets in chat.
- **Deferred external gates:** VPS/staging/restore/rollback, second-device/member and Phase B protection, D6 commercial contracts, D7/GF-05/human handoff, real provider capability mapping (G-06). These are not simulated.
- **Stale docs to reconcile at the proper checkpoint:** `docs/00-governance/authority-and-change-control.md` still has 8/110 and 13-pending-P1 text; historical P1 UI digest `264d3373…` must not be reused for the new login UI; `p2-access-review.md` needs candidate revision and claim corrections.

## Reproduction commands

```bash
git status -sb
git rev-parse HEAD origin/main
python -B tools/zn_lease.py status
python -B .zeenet/local/opencode/check.py backend
python -B .zeenet/local/opencode/check.py browser
python -B .zeenet/local/opencode/check.py contracts
python -B .zeenet/local/opencode/check.py frontend
python -B .zeenet/local/opencode/check.py lint
python -B .zeenet/local/opencode/check.py template
python -B .zeenet/local/opencode/check.py police
python -B .zeenet/local/opencode/check.py diff
python -B tools/zn_ops.py scan --all
python -B tools/zn_ops.py dashboard
```

Publication goes through `python -B tools/zn_ops.py watch --once` only while holding the valid writer lease; after publication verify local HEAD, `origin/main`, `.zeenet/local/watch/last.json`, and release the lease. This memory update changes documentation only; no product code, plan-status row, or dashboard was changed by it.
