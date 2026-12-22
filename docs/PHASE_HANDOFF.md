# ZeeNet V5 — Phase Handoff

Prepared 2026-12-21 UTC (Tehran round 2026-12-22) against published base `6bc37111e27e0e379e0aa4a56981ccfd7bc0d56b` plus the uncommitted ZN-R1 panel, test, tooling, and documentation changes. The prior P2-03/P2-04 accepted tree was published through the official watcher at `2026-12-21T15:04:36Z`; the current ZN-R1 candidate is not yet published and no new plan row is accepted.

This is the working handoff between verification sessions and the product author/reviewer. It is not a status ledger: read [`plan-status.json`](07-plan/plan-status.json) as the sole authority for rows, counts, receipts, and percentages.

## State at handoff

- **Repository:** published base `HEAD` = `origin/main` = `6bc37111e27e0e379e0aa4a56981ccfd7bc0d56b`. The ZN-R1 candidate changes are uncommitted; publication goes only through `python -B tools/zn_ops.py watch --once` after final revalidation. Re-check `git status -sb`, `git rev-parse HEAD origin/main`, and `.zeenet/local/watch/last.json`.
- **Lease:** active `lease_id=c28024da-bf99-46fe-9b72-3a509d3dec9c`, owner `starqom`, base SHA `6bc37111e27e0e379e0aa4a56981ccfd7bc0d56b`, expiry `2026-12-22T13:46:19.402670Z`; the expired prior lease `5585d786-f8b4-4d25-9c9f-53e72eb8be7d` was recovered at `2026-12-22T09:46:19Z` for this owner-authorized ZN-R1 shift. Re-check with `python -B tools/zn_lease.py status`. An absent, expired, or non-held lease is a hard stop for publication; renew before expiry if needed.
- **Phase:** P2 active. P2-01 through P2-04 are accepted for their 2026-12-21 local scopes and published at `6bc3711`. P2-05..P2-10 are pending; all P3 rows are pending; no P2 phase-end protocol has been run; command ۰۴ awaits an explicit owner-selected P2 row ID; P3 requires an explicit owner command and P4 a new command.
- **Ledger snapshot (dated, re-read the ledger):** 118 total / 21 accepted / 97 pending / 17.8%; P0 7/18, P1 10/14, P2 4/10, P3 0/9. `snapshot_date=2026-12-22`; a note records this round's documentation/verification work and unchanged counts, with no fabricated receipt or status transition. Dashboard regenerated from the ledger: 12 phases, 118 tasks, 21 accepted, 97 pending, 17.80%, current task P2-05, 7 blockers; final regeneration follows frozen-tree gates.
- **Services:** Docker containers for live (`127.0.0.1:8282`), isolated test (`127.0.0.1:18080`), and dev report healthy; test API probes (`health`, `version`, `ready`, `csrf`) returned HTTP 200. Running images still report older revision `39616605d60d76cab1e964d52e3c0910ed27fad4` because images were not rebuilt/redeployed. Outbox `worker`/`scheduler` profile containers were not started.
- **Owner-facing report:** must be Persian and follow the real-execution report format; never claim tests, reviews, role verdicts, or publication not run. Full decision-vs-implementation matrix is in [project memory](PROJECT_MEMORY.md); current template/UI evidence is in [zn-r1-panel-review.md](07-plan/zn-r1-panel-review.md).

## What was verified in the current ZN-R1 round

| Check / role | Real result on base `6bc3711` plus current uncommitted changes | Evidence |
|---|---|---|
| Build | `tsc -b --pretty false` and `vite build` PASS after moving panel-users module and rebuilding `web/dist` | Local build output 2026-12-21 UTC; current `web_digest=ccb2251ffbf6848b3f1b2336473a3b6311744321f4d6def7c4c8c4080d040757` |
| `node tools/panel_smoke.mjs` | PASS on isolated test stack and compiled current build: guest states, owner admin users states/details, support validation/cancel/network/mismatch/late-response/double-submit/tamper/expiry/revoke/end/API boundaries, second-session isolation, two-tab sync/stale-tab 404, logout Back/Refresh, OTP token privacy/wrong-password, unauthorized admin, customer mobile logout/cancel/network/Back, private/no-store API responses | Direct run 2026-12-21 UTC; latest UI captures under ignored `.zeenet/local/ui/`; final official browser gate pending |
| `python -B tools/zn_ops.py scan --all` | `scan=PASS mode=all files=463 findings=0` after the users-page module move and the added current review report (no scanner exception) | Local command output 2026-12-21/22 UTC; final police gate pending |
| Earlier backend test run | `OK (47 tests, 871 assertions)` at `2026-12-21T15:44:09Z`, `same_head=true`, `tracked_clean=false`, on the current backend working tree | `.zeenet/local/opencode/runs/backend-1797867922680304300.json`; final backend gate pending |
| Documentation reconciliation | 56-file fresh inventory + 1 new current review file = 57 docs; link/anchor/UTF-8/no-BOM/LF/JSON checker: 629 relative links, 0 issues | `docs/README.md`; [zn-r1-panel-review.md](07-plan/zn-r1-panel-review.md); `.zeenet/local/linkcheck.py` |
| Template metadata | Current review report and screenshot captures prepared for the current digest; `.zeenet/template/review.json` is refreshed to the current commit/digest/delta/reasons/screenshots with genuine `qa: PASS` and `police: PASS`; pre-flight `zn_template.py verify --local` passed and is rerun as the final serial `template` gate on the frozen tree | `.zeenet/template/review.json`; `.zeenet/local/ui/` six PNGs; final template gate pending |
| Independent specialist roles | **Complete for this pre-freeze candidate; final gates still pending.** All 14 specialist roles executed at least once and every initial BLOCKED/FAIL/HOLD role was relaunched one at a time and rechecked PASS after fixes. Real results: `zn-efficiency` PASS; `zn-qa` PASS for the current candidate tree and `web_digest` (session `ses_d62dbe682ffejJFaHO2fqWagQy`, static review plus the successful browser-gate run `browser-1797933536017685500.json`; non-blocking observations in [zn-r1-panel-review.md](07-plan/zn-r1-panel-review.md)); `zn-analyst` PASS (static traceability; BLOCKED sandbox then stale QA/PENDING doc mismatch fixed and rechecked PASS); `zn-architect` PASS (static architecture; first attempt BLOCKED by sandbox, read retry succeeded); `zn-backend` PASS (static Laravel review); `zn-database` PASS (static PostgreSQL review with non-blocking transaction/retention/race observations); `zn-devops` PASS (static DevOps review with non-blocking revision-label/smoke/watch/rollback observations); `zn-frontend` PASS (static frontend review with non-blocking accessibility/focus/edge-case observations); `zn-frontend-qa` PASS (static frontend-QA review with non-blocking a11y/smoke-gap observations); `zn-police` PASS (static safety/permissions review after real official police run `police-1797937814386307700.json` at 2026-12-22T11:10:13Z, scan PASS files=463 findings=0; initial BLOCKED pending gate, scanner false positive fixed by wording only); `zn-governance` PASS static recheck after contradictory 628/621 link counts were corrected to 629 links/0 issues; `zn-prompt` PASS recheck after stale `review.json`, role/freeze and lease wording fixes; `zn-product-manager` PASS static product/scope review; `zn-reviewer` PASS static fresh review after initial HOLD on stale “product-manager/reviewer roles remaining” doc wording was corrected and rechecked. **Genuine QA and police PASS verdicts are recorded in `.zeenet/template/review.json`;** remaining work is final frozen-tree gates/publication. Static roles do not substitute for executed gates | [zn-r1-panel-review.md](07-plan/zn-r1-panel-review.md); real session results |
| Final serial gates and publication | NOT YET RUN on the final frozen tree; publish only via official watcher if all required gates pass while the lease is valid | Pending continuation step below |

**Not run / not verified:** real owner login, real QmSms credit lookup or SMS delivery, live provider calls, fresh-volume migration from scratch, Redis container-stop drill, SIGKILL worker drill, worker/scheduler container start in dev/live, Horizon/`ext-pcntl` supervisor (G-19 open), independent visual authenticity inspection of screenshots, performance/resource benchmarks, VPS/staging/second-device/Phase B/D6/D7/GF-05 external evidence, P2 phase-end, P3/P4 work, deployment.

## Continuation point

### 1. Final pre-publication revalidation (next step after specialist reviews)

1. Freeze the candidate tree after recording real review outcomes/evidence and refreshing `.zeenet/template/review.json`; no further code or docs edits once the final gate run starts. Freeze means one recorded working-tree digest and no screenshot regeneration: do not rerun `ZN_CAPTURE_TEMPLATE=1 node tools/panel_smoke.mjs` after freeze. Record the digest with `python -B .zeenet/local/freeze_tree.py` (sorted tracked and untracked non-ignored files -> per-file SHA-256 manifest -> manifest SHA-256 in `.zeenet/local/evidence/final-tree.sha256`/`.meta.json`). Any tracked edit after freeze is an unfreeze: stop, re-review the affected scope, re-freeze, and rerun **all** eight gates plus `template verify --local`, `scan --all`, and `guard`; no partial rerun is valid. The lease expiry `2026-12-22T13:46:19.402670Z` is a hard stop for publication; renew before expiry if needed.
2. Run `python -B tools/zn_template.py verify --local` as a preflight, then the eight official gates serially in the owner-required order `backend`, `browser`, `contracts`, `frontend`, `lint`, `template`, `police`, `diff` (never overlap `backend` and `browser`), then `python -B tools/zn_ops.py scan --all`, `python -B tools/zn_ops.py dashboard`, `python -B tools/zn_ops.py scan --all`, and `python -B tools/zn_lease.py guard`. Record exact run filenames, UTC times, counts, and a deterministic working-tree digest under `.zeenet/local/`. If any gate fails, do not publish; fix, re-review, and rerun the full frozen-tree sequence and record the real outcome.
3. The template result captures (`result-desktop.png`, `result-mobile.png`) were produced from the current compiled build with `ZN_CAPTURE_TEMPLATE=1 node tools/panel_smoke.mjs`; regular browser gates do not overwrite those two files, so the recorded hashes remain tied to the frozen digest. Regenerating them after freeze invalidates the freeze and requires the full sequence again.

### 2. Publication and lease release

- Publish only with `python -B tools/zn_ops.py watch --once` while the lease is valid.
- Verify `git rev-parse HEAD origin/main`, `.zeenet/local/watch/last.json` (`status: published`, `push: verified`, `scan: PASS`), and clean `git status`.
- After verified publication, run `python -B tools/zn_shift.sh end-shift` (preferred; refuses dirty/behind/ahead/diverged checkouts) or release the lease only after independently confirming a clean tree equal to `origin/main`. An expired or non-held lease is a hard stop.
- If publication fails, retain the lease only if it is still held, report the failure honestly, and do not claim publication. If the lease is expired or not held, do not publish, force, or release it. Publication is not deployment.

### 3. Later phases and deferred gates

- Command ۰۴ requires the owner to select one page-3 P2 row ID; no selection was given, so it was not started. P2-05 through P2-10 remain pending. P3-01 through P3-09 remain pending and require an explicit owner command before starting. P4 and later phases require a new explicit owner command.
- G-19 (Horizon/`ext-pcntl`) remains open; adopting Horizon needs approved dependency/lock change, rebuilt image with `ext-pcntl`/verified `ext-posix`, `config/horizon.php`, Horizon service, and outage/shutdown tests.
- External deferred gates remain un-simulated: VPS/staging/restore/rollback, second-device/member evidence, Phase B GitHub protection, D6 commercial/provider contracts, D7/GF-05.
- Owner-dependent: real provider/setup settings entered through the product UI; live owner login and first real SMS verification; explicit P3 command; commercial/finance decisions.

## Open items, blockers, and owner decisions

- **P2-03 (accepted 2026-12-21, local synthetic scope):** acceptance is recorded with its original receipt; real owner login/SMS are NOT RUN; password re-confirmation is not MFA; non-blocking observations are in [p2-access-review.md](07-plan/p2-access-review.md). ZN-R1 panels/UI changes are uncommitted candidate work and do not alter the accepted receipt.
- **P2-04 (accepted 2026-12-21, local PostgreSQL transport scope):** acceptance is recorded with its original receipt; Horizon/`ext-pcntl` absent (G-19); Redis outage test is real closed-port connection failure (not container stop); crash test is expired-lease recovery (not SIGKILL); worker/scheduler containers not started; non-blocking observations (a)–(k) are in [p2-04-outbox-review.md](07-plan/p2-04-outbox-review.md).
- **Current review evidence:** [zn-r1-panel-review.md](07-plan/zn-r1-panel-review.md) carries the current `web_digest` and screenshot hashes; do not confuse it with historical P1 UI digest `264d3373…` or old P2 receipt text.
- **Stale documentation watch:** historical `p0-*` reports keep their dated snapshots; G-16/G-19 and current docs were reconciled in this round. P2-02 receipt's older "PHPUnit 11 tests 67 assertions" is historical text only. Compose tag `zeenet/php-fpm:8.5.14-p0.4` and release-lock `8.5.14-p0.11` are distinct artifacts.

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

Publication goes through `python -B tools/zn_ops.py watch --once` only while holding a valid writer lease; after verified publication confirm local `HEAD` equals `origin/main`, clean status, and `.zeenet/local/watch/last.json`, then prefer `python -B tools/zn_shift.sh end-shift` (refuses dirty/behind/ahead/diverged) or release only after independently confirming a clean tree equal to `origin/main`. Never force or release an expired/non-held lease, and never manually commit or push.
