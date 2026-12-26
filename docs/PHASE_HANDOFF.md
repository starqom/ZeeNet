# ZeeNet V5 — current handoff

## Current checkpoint 2026-12-26

PR #2 merged at 7a59293. The owner authorized local P0–P3 completion via reviewed PRs. P4 remains out of scope. See the [P3 evidence](07-plan/p3-local-candidate-review.md) and [ledger](07-plan/plan-status.json). Older scope restrictions below describe historical rounds only. Main requires PR, strict status checks, conversation resolution and linear history. Independent technical review remains required. Second-member approval and external hosting move to P11. Real SMS verification is reserved for the owner in the UI. Port 8282 was served by the dev profile at 1215c2a on handoff. Preserve its database and distinguish it from the historical live profile.

## Prior evidence

2026-12-25 UTC; [ledger](07-plan/plan-status.json) is the only status source. Last verified public main before this documentation candidate: `ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6` (PR #1). Re-read live main/lease/ledger at each shift. [Prior full historical handoff](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/PHASE_HANDOFF.md).

## Historical baseline

- Engineering upgrade published on main. [CI run 51688664551](https://github.com/starqom/ZeeNet/actions/runs/51688664551): Static, Backend and Frontend PASS, Release Artifact PASS; Deploy SKIPPED. Verified production readiness is false. No actual host or live deployment changed. Owner-authorized docs consolidation preserves 118-row ledger, contracts and evidence. No status edit.
- Dated ledger snapshot 118 total / 27 accepted / 91 pending, P2 10/10 locally tested; P3 rows pending and no P3 start command in this documentation round. P4+ prohibited without specific authorization. Check live ledger rather than snapshot counts.
- Last historical local live evidence: `59e1508` at localhost:8282, not verified or mutated in this round; [deployment and performance record](06-operations/capacity-and-performance.md). [P2 access](07-plan/p2-access-review.md), [outbox](07-plan/p2-04-outbox-review.md), [panel](07-plan/p2-05-10-panel-review.md) are the accepted local evidence, not proof of real login, SMS, capacity or production.

## Archived candidate evidence (before integration)

### 2026-12-25 P3 local candidate handoff

- **Branch/base/commits:** isolated branch `p3/identity-contacts-recipients-20261225` from `main` `ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6`; candidate head includes `b4ba0f40` (P3-01..P3-09 code, UI, tests, contracts, matrix), `1454e83d` (soft-deleted contact import rejection fix) and `34c55a9e` (atomic approval+gift fix). PR creation/GitHub checks are the next platform step; do not merge while independent GitHub approval is absent.
- **Scope/status:** P3-01..P3-09 implemented locally and documented in [p3-local-candidate-review.md](07-plan/p3-local-candidate-review.md). `plan-status.json` unchanged; all P3 rows remain pending (ledger snapshot 118 total / 27 accepted / 91 pending / 22.9%). No live `localhost:8282` mutation, no real SMS/provider action, no VPS/staging, no second-member/device, D6, D7/GF-05, PERF-05, Horizon or P4 work.
- **Executed evidence:** backend PHPUnit `OK (84 tests, 3119 assertions)` with RED→GREEN logs for both fixes; contracts 56 operations/OpenAPI 1.3.0 PASS; `tsc`, lint, build, shared tests, harness build and isolated P2+P3 browser tests PASS locally (Edge channel; GitHub CI bundled Chromium `frontend-gate` PASS observed); `zn_ops.py scan --all` 574 files/0 findings; native quality gate PASS. Independent `zn-qa` session `ses_d5085f9c1ffeJ0BVr2359G7NUs`: initial FAIL on soft-deleted import mutation, re-review PASS on `1454e83d`, delta PASS on `34c55a9e`.
- **Residual non-blocking observations:** concurrent duplicate national-ID update 500-vs-409 race; OTP three-failure lockout until 15-minute window reset (confirm intended anti-abuse); unknown field/query tolerance on two identity endpoints; harness build ordering. See review document.
- **PR/checks:** [PR #3](https://github.com/starqom/ZeeNet/pull/3) published against `main`; exact-head GitHub `static-gate`, `backend-gate`, `frontend-gate`, `lease-guard` (and `trusted-lease-evaluator`) PASS; release/deploy jobs skipped for PR as intended. Merge remains **HOLD** due zero eligible independent GitHub reviews; Phase B protection apply remains blocked with only one collaborator. No self-approval or bypass.
- **Next:** after final docs commit/checks, observe exact-head GitHub required checks on [PR #3](https://github.com/starqom/ZeeNet/pull/3); independent GitHub approval remains external/HOLD, and no deployment follows from PR checks. Prior PR #2 merge remains HOLD for the same missing independent reviewer. Before any P3 acceptance or merge, re-check exact head, active lease, required checks and eligible independent review; then update the canonical ledger with real receipts only.


### 2026-12-26 owner-authorized OTP delivery extension

- **Branch/base/commit:** `p3/identity-contacts-recipients-20261225` on base `ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6`; backend/frontend/contracts commit `75afed89c4357e3a2349899340fe8b7db90109cd`; this docs and Windows quality-gate path fix follows it. PR #3 remains the only publication target; no merge/acceptance/deployment.
- **Delivered:** owner-authorized real-send enablement for pattern and custom-text OTP; editable variable default `verification-code`; mode/template settings with conditional validation, legacy normalization, inactive-field retention, service-level defense, dispatch `UNKNOWN`/`ACCEPTED` semantics, controlled UI state/cache update and token redaction; OpenAPI matrix/page-map/SMS contract updated.
- **Evidence:** TDD RED 4 PHPUnit failures and stale-template component failure; final PHPUnit `OK (93 tests, 3365 assertions)`; `p2_components.mjs`, `p2_shared_tests.mjs`, `tsc -b`, ESLint, builds and `panel_smoke.mjs` PASS on refreshed test image `zeenet/panel-test:1.0.0-1215c2a27949-modified-a746fae0` (`data_services_touched=no`); contracts PASS (56 operations); scan PASS (576 files/0 findings); tooling tests 12 OK; native quality gate PASS. Independent QA session `ses_d4e520131ffeduSXtSLokDXJVD`: initial FAIL on 3 blockers, re-review PASS (read-only).
- **Holds/limits:** merge HOLD for zero eligible independent GitHub reviews and single collaborator/Phase B protection; observe exact-head `static-gate`, `backend-gate`, `frontend-gate`, `lease-guard` after push. No real SMS/provider call or token exposure in tests; owner must configure/verify real delivery; no live/dev mutation, P3 acceptance, VPS/staging, second-member/device, D6, D7/GF-05, PERF-05, Horizon or P4.
