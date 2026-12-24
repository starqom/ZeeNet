# Owner-authorized engineering workflow — 2026-12-25

## Authority and scope

Owner authorized these six engineering improvements and requested no Codex or Docker execution for this round. Preserve PHP/Laravel, React/shadcn-admin, PostgreSQL, Redis, the 118-row ledger, all decisions and deployment boundaries. This candidate may be built on a separate GitHub branch under an active lease via equivalent guarded Git API operations (not a direct main push). No phase acceptance or public deployment follows from this authorization alone.

## Work cycle

1. Confirm row, scope, user outcome and testable acceptance criteria. For method/tooling use governance scope, not an invented plan row.
2. Run `python -B tools/zn_context.py --task <row-or-governance> --role <role>`. Read the returned source references on demand; use the authoritative row for its evidence. For an existing change, start from changed files and failing evidence.
3. Research only uncertain facts; keep architecture decisions explicit; split into small tasks.
4. RED: run an acceptance/regression test and observe the expected failure; GREEN: implement and rerun; refactor without changing behavior. Document command and actual result. For documentation-only changes mark TDD not applicable with reason. A test file paired with code is a mechanical check, not proof of the RED step.
5. Native quality checks and real tests run on the exact candidate. Keep one review independent from the implementer. No self-review or fictitious approvals.
6. Lease and base guard before publication; submit an isolated PR. Under Phase B required checks and independent approval must be configured on GitHub after an observed green pilot and an eligible reviewer. Do not bypass main protection or force push. Existing local watcher can generate a checked commit with `--push-mode none`; do not attempt direct main publication once Phase B is active.
7. For approved release, produce immutable artifact with checksum; protected deployment consumes only that artifact after gates. No direct PR deployment. Record verified revision, backup and rollback evidence; release is distinct from deployment.
8. Monitor health/readiness/version and latency. Stop on failure; avoid collecting private payloads. Resume from canonical ledger/handoff.

## Six roles

The [working agreement](../../AGENTS.md) is canonical. Former specialist functions are preserved within six scopes: analyst/product/prompt -> product; architect/database -> architect; backend -> backend; frontend -> frontend; frontend-QA/QA/reviewer -> QA; DevOps/governance/police/efficiency -> platform. The commander assigns work only when needed; no mandatory repeated calls for each small task. QA/review must be separate from the author. Existing local agent definitions are not assumed installed; configure an agent runner only when actually available.

## Native CI and rollout

- `quality-gates`: deterministic Python/static/ledger/safety/TDD gate; PHP tests against native isolated PostgreSQL/Redis; Laravel route/OpenAPI and SMS schema checks; frontend type/build/lint and shared test bundle; component browser checks without a production stack. Pin action SHAs, dependencies and versions; no production credentials in PRs.
- `lease-guard`: trusted base-branch helper, read-only API fetch, strict schema/owner/current main/base/expiry check and a metadata-only explicit check on the exact PR head. `pull_request_target` checks out only base, never evaluates head code or runs secrets. Its sole additional permission, checks:write, creates/completes the exact-head lease check; no contents write. Its initial bootstrap cannot run until the trusted workflow exists on main. The check is point-in-time; recheck current lease immediately before merge, never assume a green old run proves a live lease.
- Required status check names: `static-gate`, `backend-gate`, `frontend-gate`, `lease-guard`. Require independent PR approval, strict current base, stale approval dismissal, conversation resolution, linear history, administrator enforcement and no force/delete. Activate only after a green pilot, base workflow present and eligible independent reviewer. Keep lease branch fast-forward-only (no force/delete); requiring PR on the lease ref itself would break renew/release.
- `tools/zn_phase_b.py` is read-only by default; its apply path requires explicit confirmation, verified checks and existing authenticated owner/admin CLI. Do not invoke with inadequate permissions or lock out the team. Independently validate negative cases on a second real account; this is not supplied by synthetic tests.
- `release-artifact`: after verified main checks, creates source + production vendor + built frontend artifact, a digest and revision, with no live config/secrets; artifact does not prove deployment.
- Production handoff is opt-in. The `production` environment must have required owner approval and trusted runner/host integration. No production host, runner, credentials or independent reviewer are assumed available here. Until explicitly configured, auto-deployment is NOT RUN/HOLD. Existing official Docker runtime architecture is untouched; the native CI and health probe execute without it.

## Monitoring

`python -B tools/zn_health_probe.py --url https://example.invalid --revision <approved-commit>` performs bounded, read-only health/readiness/version requests, validates response shape and optionally latency budget; output contains only status, revision and elapsed times. Use a configured health target; never send customer/provider data. A probe cannot establish production capacity. Configure scheduling/alert routing on an authorized target and test alert/rollback before claiming operation.

## Evidence boundary

This change does not modify the [ledger](../07-plan/plan-status.json), accept a row, replace architecture, deploy a product or waive D6/D7/second-member/VPS/PERF-05 obligations. Historical 14-role and local Docker evidence remain historical. Report actual PR runs, controls and host evidence separately.

## Protected deploy integration

Set repository variable `ZN_DEPLOY_ENABLED` only after a real target has been provisioned and reviewed. Set `ZN_DEPLOY_HOST` and `ZN_DEPLOY_USER` in the protected production environment; add the dedicated SSH key and known-host line as environment secrets `ZN_DEPLOY_KEY` and `ZN_DEPLOY_KNOWN_HOSTS` (never in Git). Pin the verified host key. The dedicated authorized host command must accept exactly a 40-hex revision and 64-hex digest, consume the compressed artifact on stdin, verify size/digest, reject unsafe archive paths, install in a new revision directory, verify compatibility, take and verify a recovery backup, run approved additive migrations, atomically select the release, reload the authorized services, and verify health/readiness/version; restore previous healthy release on failures without automatic DB downgrade. It must not be a general shell or accept arbitrary commands. The hook remains external and unverified until real hosting access is available. Production readiness and environment protection are mandatory before toggling enablement; the workflow never creates them by itself.

For the read-only monitor set `ZN_MONITOR_URL` (HTTPS origin) and optionally `ZN_EXPECTED_REVISION` to the verified release revision. A skipped monitor is NOT RUN; the 1000 ms per-endpoint initial budget is a provisional operational alert threshold, not a capacity/SLO claim. Configure independent alert notifications and test a failed probe on the authorized deployment.

The six versioned GitHub custom-agent profiles live under `.github/agents/`. They implement the role split for supported runners. Historical local OpenCode profiles are not committed and cannot be removed or verified remotely; do not activate them alongside the new roles.

The frontend mechanical pairing gate recognizes the shared and component suites actually run by CI (`tools/p2_shared_tests.mjs`, `tools/p2_components.mjs`); add a new test runner to the required gate before relying on additional test-file naming conventions. Non-manual PR checks prevent empty-base manual dispatch from satisfying the gate.

## First native CI failure and regression fixes (2026-12-25)

The initial GH Actions pilot (run 51682448287, commit `57a326591f2a9e269a9e093509adc823276f0c35`) returned static PASS, backend FAIL (59 tests, one error and one failure: Redis restore hard-coded the container host/port, frozen Laravel time conflicted with PostgreSQL default grant time), frontend FAIL (build/lint/shared logic PASS; 320px money harness overflow in bundled Chromium). Correct the test fixture to restore its original configured Redis endpoint, explicitly give grants the fixture clock unless intentionally overridden, constrain the isolated money harness and make the full non-wrapping rial value independently scrollable. Keep exact amount assertions and mobile viewport criteria; do not modify product financial rules or claim a green rerun until observed.

The second pilot run 51682870481 on candidate `e4b54f3a14ae09103e60be2334b00e80984693db` passed all three native CI quality gates (backend 59 tests/2024 assertions, 17 operations checked; frontend build/lint, shared tests and isolated browser). Release/deployment skipped as intended. Additional protection-helper hardening selects latest queued/completed checks, reconciles current PR merge SHA, confirms check run source and rejects saturated API pages; no remote protection was applied.

## Bootstrap production interlock

Owner requested publication on main. The new `release/production-readiness.json` is deliberately committed with `enabled: false`; release artifact creation remains automatic, but production SSH deployment additionally needs the validated readiness output to equal true. This remains fail-closed even if an existing repository variable is true. Set the versioned boolean to true only in an independently reviewed PR after confirming actual host integration, protected production approval, rollback/backup and monitor evidence. Invalid or missing policy fails release generation; the environment flag alone cannot bypass it. This is a deployment guard, not a phase acceptance or live deployment claim.
