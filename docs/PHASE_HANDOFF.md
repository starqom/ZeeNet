# ZeeNet V5 — Phase Handoff

Prepared 2026-12-21 UTC in the P2-03/P2-04 verification round against base `1286d67dde211da119c0cdeb3a4a99bef79959cb` plus the tested P2 changes. P2-03 and P2-04 are recorded as accepted in the ledger for their tested local scope; final pre-publication gate revalidation and watcher publication are the remaining steps.

This is the working handoff between verification sessions and the product author/reviewer. It is not a status ledger: read [`plan-status.json`](07-plan/plan-status.json) as the sole authority for rows, counts, receipts, and percentages.

## State at handoff

- **Repository:** verification base `HEAD` = `origin/main` = `1286d67dde211da119c0cdeb3a4a99bef79959cb`. The accepted P2-03/P2-04 tree is still uncommitted at this snapshot; it is published only via `python -B tools/zn_ops.py watch --once` after final revalidation. Re-check `git status -sb`, `git rev-parse HEAD origin/main`, and `.zeenet/local/watch/last.json`.
- **Lease:** active `lease_id=73a1c591-38fe-4be7-896c-4532f1f9864d`, owner `starqom`, expiry `2026-12-21T16:08:01.723701Z`, base SHA `1286d67dde211da119c0cdeb3a4a99bef79959cb`; re-check with `python -B tools/zn_lease.py status`; release only after verified publication.
- **Phase:** P2 active. P2-01 through P2-04 are accepted (P2-03/P2-04 accepted 2026-12-21 with receipts in the ledger). P2-05..P2-10 are pending; all P3 rows are pending; no P2 phase-end protocol has been run; P3 requires an explicit owner command and P4 a new command.
- **Ledger snapshot (accepted snapshot):** 118 total / 21 accepted / 97 pending / 17.8%; P0 7/18, P1 10/14, P2 4/10, P3 0/9. Ledger updated at `2026-12-21T14:54:55Z`; `next_action` = `P2-05..P2-10 pending; await owner direction. Formal D7 and VPS remain open.` Dashboard regenerated from it at `2026-12-21T14:55:04Z`: 12 phases, 118 tasks, 21 accepted, 97 pending, 17.80%, current task P2-05, 7 blockers.
- **Services:** Docker Desktop was restarted this round; live stack healthy on `127.0.0.1:8282`, isolated test stack healthy on `127.0.0.1:18080`, separate Compose projects. Both `/api/v1/ready` report PostgreSQL and Redis ready; both `/api/v1/version` still report `39616605d60d76cab1e964d52e3c0910ed27fad4` because the running images predate the accepted changes and were not rebuilt/redeployed. Outbox `worker`/`scheduler` profile containers were not started.
- **Owner-facing report:** must be Persian and follow the real-execution report format; never claim tests, reviews, or publication not run. Full decision-vs-implementation matrix is in [project memory](PROJECT_MEMORY.md).

## What was verified in this round

| Check / role | Real result on base `1286d67` plus P2 working tree | Evidence |
|---|---|---|
| Pre-acceptance gate batch A | All eight official gates exit 0; `same_head=true`, `tracked_clean=false` | Runs listed below in `.zeenet/local/opencode/runs/` |
| `check.py lint` | `2026-12-21T14:44:02Z`, exit 0 | `lint-1797864250552291400.json` |
| `check.py frontend` | `2026-12-21T14:44:10Z`, exit 0 | `frontend-1797864257342605400.json` |
| `check.py backend` | launch `14:44:02Z`, run `2026-12-21T14:44:17Z`, exit 0, `OK (42 tests, 658 assertions)` | `backend-1797864338571873400.json` |
| `check.py browser` | `2026-12-21T14:45:38Z`, exit 0, synthetic PASS at nine guest widths 320–1440 plus admin 1280 and customer 390; no real owner login/SMS | `browser-1797864476870947300.json`; screenshots `.zeenet/local/ui/` |
| `check.py contracts` | `2026-12-21T14:47:57Z`, exit 0; 16 Laravel operations match OpenAPI 3.1; `sms.result.v1` fixture/negatives/missing-field PASS | `contracts-1797864484143920900.json` |
| `check.py template` | `2026-12-21T14:48:04Z`, exit 0; `local_pngs_verified=true`, `metadata_verified=true`, `web_digest=ba1b11224292ad4d65ec6a473d5bedcc3231fc22b3018a4cecdda5a0d06d7f4e` | `template-1797864484736658400.json` |
| `check.py police` | `2026-12-21T14:48:04Z`, exit 0, `scan=PASS mode=all files=455 findings=0` | `police-1797864486313609400.json` |
| `check.py diff` | `2026-12-21T14:48:06Z`, exit 0 | `diff-1797864486655151000.json` |
| Targeted suites | `PanelAccessTest` `OK (17 tests, 379 assertions)`; `OutboxQueueTest` `OK (12 tests, 164 assertions)`; `ModuleBoundaryTest` `OK (2 tests, 46 assertions)` | Isolated test container runs during this round |
| Independent reviews/PASS | `zn-reviewer` code review PASS (`ses_d67375f3fffeKFEaKojAmTAe36`, read-only static+lint); `zn-database` static PASS (`ses_d67055aa7ffdGaXVHcBPsdkaLW`); `zn-devops` static PASS with commander-verified runtime facts (`ses_d67055aa6ffeF7FxzPypdNlhdE`); `zn-product-manager` PASS (`ses_d66f0e7ffffedK3aGdEQddcJxG`); `zn-governance` PASS after doc fixes (`ses_d66f0e801ffecUybJFBTd1SAly`) | Ledger receipts and `compliance_note`; the five listed reviewer roles executed no tests/gates except `zn-reviewer` lint; `zn-architect`/`zn-qa`/`zn-frontend-qa` ran contracts/browser/template independently at 13:22–13:29Z |
| Accepted-state ledger/dashboard | 118 total / 21 accepted / 97 pending / 17.8%; P2 4 accepted / 6 pending; dashboard 17.80%, current P2-05 | `docs/07-plan/plan-status.json`; `.zeenet/local/dashboard/index.html` |

**Not run / not verified:** real owner login, real QmSms credit lookup or SMS delivery, live provider calls, fresh-volume migration from scratch (migrations 000005–000008 applied to existing test DB only), Redis container-stop drill, SIGKILL worker drill, worker/scheduler container start in dev/live, Horizon/`ext-pcntl` supervisor (G-19 open), browser smoke OTP verify UI/first-run setup/settings PUT/support-expiry UI, independent visual inspection of screenshots, performance/resource benchmarks, VPS/staging/second-device/Phase B/D6/D7/GF-05 external evidence, P2 phase-end, P3/P4 work.

## Continuation point

### 1. Final pre-publication revalidation (next step)

1. Keep the accepted/ledger/docs tree frozen; no tracked edits after this point.
2. Run the eight official gates serially on this exact tree (`lint`, `frontend`, `backend`, `browser`, `contracts`, `template`, `police`, `diff`; never overlap `backend` and `browser`), then `python -B tools/zn_ops.py scan --all`, `python -B tools/zn_ops.py dashboard`, and `python -B tools/zn_lease.py guard`. Record exact run filenames, UTC times, counts, and a deterministic working-tree digest under `.zeenet/local/`. If any gate fails, do not publish; fix/review/re-run affected gates and record the real outcome.
3. Batch A is pre-acceptance evidence from `14:44–14:48Z`; some doc edits followed it, so only the fresh accepted-tree run counts as final evidence before publication.

### 2. Publication and lease release

- Publish only with `python -B tools/zn_ops.py watch --once` while the lease is valid.
- Verify `git rev-parse HEAD origin/main`, `.zeenet/local/watch/last.json` (`status: published`, `push: verified`, `scan: PASS`), and clean `git status`.
- Release the lease with `python -B tools/zn_lease.py release` only after verified publication.
- If publication fails, retain the lease, report the failure honestly, and do not claim publication. Publication is not deployment.

### 3. Later phases and deferred gates

- P2-05 through P2-10 remain pending; P3-01 through P3-09 remain pending and require an explicit owner command before starting. P4 and later phases require a new explicit owner command.
- G-19 (Horizon/`ext-pcntl`) remains open; adopting Horizon needs approved dependency/lock change, rebuilt image with `ext-pcntl`/verified `ext-posix`, `config/horizon.php`, Horizon service, and outage/shutdown tests.
- External deferred gates remain un-simulated: VPS/staging/restore/rollback, second-device/member evidence, Phase B GitHub protection, D6 commercial/provider contracts, D7/GF-05.
- Owner-dependent: real provider/setup settings entered through the product UI; live owner login and first real SMS verification; explicit P3 command; commercial/finance decisions.

## Open items, blockers, and owner decisions

- **P2-03 (accepted 2026-12-21, local synthetic scope):** acceptance is recorded with receipt; real owner login/SMS are NOT RUN; password re-confirmation is not MFA; non-blocking observations are in [p2-access-review.md](07-plan/p2-access-review.md).
- **P2-04 (accepted 2026-12-21, local PostgreSQL transport scope):** acceptance is recorded with receipt; Horizon/`ext-pcntl` absent (G-19); Redis outage test is real closed-port connection failure (not container stop); crash test is expired-lease recovery (not SIGKILL); worker/scheduler containers not started; non-blocking observations (a)–(k) are in [p2-04-outbox-review.md](07-plan/p2-04-outbox-review.md).
- **Stale documentation watch:** historical `p0-*` reports keep their dated snapshots; G-16/G-19 and P2 review docs were reconciled in this round. `docs/07-plan/p1-ui-review.md` digest `264d3373…` must not be reused for the new login UI. P2-02 receipt's older "PHPUnit 11 tests 67 assertions" is historical text only. Compose tag `zeenet/php-fpm:8.5.14-p0.4` and release-lock `8.5.14-p0.11` are distinct artifacts.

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

Publication goes through `python -B tools/zn_ops.py watch --once` only while holding the valid writer lease; after publication verify local `HEAD`, `origin/main`, `.zeenet/local/watch/last.json`, and release the lease. Never manually commit or push.
