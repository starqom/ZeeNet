# Owner-authorized engineering workflow — 2026-12-25

## Authority and scope

**Current policy verified 2026-12-26.** GitHub readback requires PR, strict base, resolved conversations, linear history, administrator enforcement, no force push and no deletion. Five required checks from GitHub Actions app 15368 are static-gate, backend-gate, frontend-gate, lease-guard and trusted-lease-evaluator. Owner explicitly approved zero required human reviews until P11. Technical QA remains independent. Recheck the lease, base, check identity and head immediately before squash merge. Earlier rollout proposals and multi-member prerequisites below are historical. Never downgrade these controls with the legacy bootstrap helper.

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

### Public repository `pull_request_target` policy exception (2026-12-25)

GitHub's default Actions policy blocks `pull_request_target` in public repositories, which made the trusted `lease-guard` workflow end in `startup_failure` before any job started. The narrow repository Actions policy `ZeeNet lease guard event allowance` (`40933`, enforcement `active`) targets only `.github/workflows/lease-guard.yml` and allowlists only the `pull_request_target` event. It does not relax any other workflow or event. The workflow still checks out only the trusted base revision, never executes PR-head code or reads production secrets, and requests only `contents: read` plus `checks: write` to publish the exact-head metadata check. Verify the policy readback with `GET /repos/starqom/ZeeNet/actions/policies` and keep this exception scoped to the lease workflow; removing it returns the public-repository default block.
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

## Consolidated Phase B GitHub Protection and CI Execution Plan (Draft Only)

<a id="consolidated-phase-b-protection-and-ci-plan"></a>

Historical record; its dates, status and non-claims describe that original round. The current ledger and engineering workflow govern.  [Original version before consolidation](https://github.com/starqom/ZeeNet/blob/ab4d50ad4e7efc1c63c5b6bcb0ddeeae499ae0b6/docs/06-operations/phase-b-protection-and-ci-plan.md).

### Status and authority

**Planning draft recorded 2026-12-19. No Phase B GitHub, repository, branch, organization, Actions, CI, ruleset, collaborator, or visibility setting is applied or authorized by this document.** Phase A classic protection on `main` (applied 2026-12-18 after explicit owner confirmation) remains the only remote protection change. Everything below is a proposal that requires separate, explicit owner authorization and a read-only capability/state probe before any remote mutation. The owner's 2026-12-19 sequencing decision ([ADR-0002](../02-architecture/adr-0002-local-docker-development-first.md)) defers Phase B and suspends second-device testing until the next developer joins; neither blocks local development or `P0-LDG-01`.

This plan supports pending rows P0-05 (repository access and server-side lease enforcement), P0-07 (real fault/recovery evidence), P0-08/P0-09 (watcher/CI and least-privilege evidence), and P0-18 (two-device handoff). It does not accept any row, close G-17, or replace the [repository access policy](../00-governance/repository-access-policy.md), [writer-lease workflow](writer-lease-workflow.md), or [delivery gates and evidence](delivery-gates-and-evidence.md). No row is accepted and no G-17 closure is claimed by this draft; local `P0-LDG-01` does not depend on it.

### Recorded baseline (no new remote probe in this change)

- Repository `starqom/ZeeNet` is public on a personal account with one collaborator/admin (`starqom`), no organizations, no rulesets, and no additional members, invitations, deploy keys, webhooks, environments, or Actions secrets/variables recorded in the 2026-12-18 read-only probe.
- Phase A classic branch protection on `main` blocks force-push and deletion, enforces administrators for those rules, and requires linear history. It does not require pull requests or status checks, restrict pushers, validate the writer lease, or prove unauthorized-push rejection.
- The writer lease (`zeenet/lease` branch), local session/device binding, shift lifecycle, and watcher guard are cooperative client-side controls. A write-authorized actor can bypass them with raw Git unless GitHub itself requires a protected merge path and an independent check.
- Real second-member/device viewer and unauthorized-push evidence is unavailable (G-17). No GitHub mutation may be simulated as that evidence.

### Objectives and acceptance boundary

Phase B must make the remote repository reject publication that does not satisfy the access policy, rather than only asking cooperative tools to stop. Success requires all of the following with real server-side evidence and independent review:

1. `main` accepts changes only through pull requests with an independent approval and required passing status checks; force-pushes and deletions stay blocked, administrators are enforced, and no actor can bypass the requirements.
2. A required CI check validates the active writer lease before a PR can merge: the PR's base is current `origin/main`, the lease is active and unexpired, the lease branch is protected, and the lease owner matches the authenticated PR author/actor. The check never grants write access and never receives repository secrets.
3. The lease branch (`zeenet/lease`) and workflow definitions are protected against unreviewed rewrite. A write-authorized member cannot rewrite history, delete the lease branch, or replace the check workflow to approve their own change.
4. Write capability is temporary and least-privilege: reviewers/viewers stay read-only, only the active shift holder receives write-capable access or credentials, and write access is removed or downgraded after the shift. Owner/admin access is break-glass only and cannot self-approve routine changes.
5. A real second developer on an independent device with their own MFA-protected account demonstrates: viewer cannot push directly to `main`; a direct push by a write-authorized member is rejected; a PR without the active lease fails the check; a stale-base, expired, released, or other-owner lease fails the check; a valid lease with independent review passes; self-approval is impossible; and temporary write access is removed at shift end.
6. No real customer data, secrets, raw screenshots, backups, or local state are placed in GitHub, CI logs, PRs, or artifacts.

### Feature and plan decisions (must be verified live before applying)

GitHub capabilities differ by repository owner type, visibility, and plan. The live read-only probe must confirm each item before the owner approves a path; the plan must not assume a capability because it exists in GitHub documentation.

#### Option A — Personal repository (current structure) with required PR and lease check

- Keep the current public personal repository and refined-only guardrail; enable required pull-request review, required status checks, admin enforcement, stale-review dismissal, conversation resolution, and linear history on `main` if the current plan and visibility support them.
- Protect `zeenet/lease` too, ideally with equivalent protection or a ruleset that blocks force-push/deletion and requires the lease validation check/PR path.
- Limit: collaborator write permission is repository-wide, so "temporary write access" means granting and revoking repository write/collaborator or credential access per shift; branch-level actor restrictions, teams, custom roles, organization MFA, and organization-grade separation of duties are unavailable without moving to an organization.
- The required lease check must run from trusted workflow definitions (base branch, read-only token, no `pull_request_target` with untrusted PR code) and must read the lease branch via the API at the PR base. Because a repository writer can normally edit a workflow on a branch, protection of the default-branch workflow path and the lease branch is part of the security boundary; restricting who can modify Actions/workflows may require owner/organization controls.
- This option can close part of G-17 with a real second account as reviewer and temporary writer, but the reviewer cannot review if they are the only other writer and the PR author is the sole member. At least two additional accounts are needed for independent writer/reviewer testing, and the owner must not be forced to self-review.

#### Option B — Organization-owned repository with teams and rulesets

- Transfer or create the repository under an owner-approved organization; require organization-level MFA, teams for viewer/writer/reviewer/owner roles, rulesets with restricted push/merge actors, and team-based review separation. Preserve public visibility under ADR-0003.
- Benefits: organization MFA enforcement, team-scoped permissions, rulesets that can target `main` and `zeenet/lease`, bypass lists that exclude routine writers, and cleaner onboarding/offboarding.
- Requirements: owner decision on account/organization ownership and billing/plan; GitHub plan capability verification; visibility decision; migration of existing Phase A protection state; refresh of the access policy, probe output, and all P0-05 evidence. This plan does not create an organization or transfer the repository.

**Recommendation:** authorize a read-only capability/state probe first, then choose the smallest path that satisfies objectives 1-6. Option A is the least disruptive pilot if the live probe confirms required PR review, required status checks, admin enforcement, and workflow/lease-branch protection are available and if at least two additional members can be onboarded. Move to Option B if the current plan lacks the required controls or if organization MFA/team separation is required for P0-05 acceptance.

### Proposed configuration (not applied)

| Area | Proposed target | Verification |
|---|---|---|
| `main` protection | Require PR before merging; at least one independent approving review; dismiss stale approvals on new commits; require conversation resolution; require status checks `lease-guard` and the selected local-checks job; require branches up to date; enforce admins; block force-push/deletion; keep linear history | Read-only API/UI snapshot after apply; direct push rejected; stale approval dismissed; outdated branch rejected; admin bypass absent |
| `zeenet/lease` protection | Block force-push/deletion; require review/CI path or restrict updates so only the lease tool's fast-forward commits can land and no writer can rewrite lease history | Read-only snapshot; force-push/delete attempts rejected from second member; lease acquire/renew/release from cooperating holder still works |
| Required lease check | CI reads `zeenet/lease` `lease.json`; requires schema valid, state `active`, expiry in the future, branch `main`, base SHA equal current PR base/current `main`, and owner matching PR author login; fails closed on missing/corrupt/API errors | Positive valid-holder PR passes; stale base, expired, released, other-owner, malformed, and missing lease cases fail; no secret/token leakage in logs |
| Local checks CI | Read-only job: Python syntax/AST, Bash syntax, markdown links, JSON/status consistency, safety scan of changes, existing deterministic non-network verifiers where practical; Docker-dependent checks isolated if runner supports them | Passing PR check on a harmless fixture/docs PR; deliberate failing fixture blocks merge; logs contain no secrets |
| Permissions and tokens | PR jobs use `permissions: contents: read`; actions pinned to full commit SHAs; no repository secrets in PR/fork jobs; no write token or deployment; separate protected environment/manual approval for any future deploy job | Workflow review; permissions snapshot; run logs; fork PR cannot read secrets |
| Membership/onboarding | Owner plus at least two additional personal GitHub accounts (writer/primary reviewer and second reviewer/governance) for independent review; personal MFA attested; roles mapped to seats 2-5 as they are onboarded; no shared accounts or credentials | Invitation/access list; MFA attestation date/result only; reviewer identity different from PR author |
| Temporary write grant | Grant write/collaborator access only for an authorized shift, record grant and revocation time, verify viewer read-only outside shift; remove write at shift end | Real second-member viewer test before and after grant; push rejection while only viewer; access list after revocation |
| Visibility/P4 | Keep public refined-only; if Option B/C changes visibility or plan, record owner decision and execute the visibility checklist separately | Visibility snapshot matches owner decision; no forbidden data in history |

### CI execution plan

No workflow file is added in this change. After owner authorization, the implementation should be a small protected workflow set with least privilege:

1. **Trigger and trust boundary:** run on `pull_request` targeting `main` with read-only permissions; never check out and execute untrusted PR code in a job that has write permissions or secrets. Workflow definitions live on the protected base branch, and `zeenet/lease` is read through the API. Avoid `pull_request_target` unless an independent threat review proves the job never executes PR-controlled content with elevated access.
2. **Lease validation job (`lease-guard`):** check out only trusted helper code from the base branch (or run a pinned standard-library script), fetch `lease.json` from `zeenet/lease` read-only, validate strict JSON schema/timestamps/owner/base, compare with PR base SHA and author login, emit a concise pass/fail summary without printing tokens or local paths, and fail closed on any API/network/parse error.
3. **Repository checks job:** validate changed files without mutation; run Python compile, `bash -n`, markdown-link check, `docs/07-plan/plan-status.json`/dashboard derivation check, and the local safety scanner on the diff. Docker-dependent verification may be a separate optional required job only after runner capability and timing are measured; it must use synthetic fixtures and never connect to VPS/production.
4. **Concurrency and supply chain:** cancel superseded PR runs, use a concurrency group keyed by PR, pin every third-party action to a full commit SHA, keep `permissions` minimal, avoid persistent self-hosted runners, and retain logs for review. No auto-merge, no workflow write, no registry push, no deployment, and no Git mutation from PR checks in this phase.
5. **Required checks:** mark only stable, deterministic checks as required on `main` after a pilot run; ensure renaming/replacing a required check cannot silently weaken protection, and keep a documented owner-only emergency procedure for changing protection (audited and evidenced).

### Owner-gated rollout steps

Each step requires explicit owner approval for the exact next action; no step automatically authorizes a later mutation.

1. **B0 — Read-only baseline and decision:** run the existing read-only probe (`tools/probe_github_access.py`) plus any read-only plan/org capability check; record repository visibility, owner type, plan limits, current protection/rulesets, actions permissions, and available reviewer/plan features. Owner selects Option A, B, or C and confirms budget/visibility implications. No mutations.
2. **B1 — Owner decision record:** record the chosen option, accounts to onboard (public handles only after consent), MFA attestation procedure, temporary write policy, required checks, and rollback/disable procedure in the access policy and P0-05 evidence. No mutations.
3. **B2 — Onboard accounts and pilot protection:** invite/authorize the minimum accounts; apply approved protections to `main` and `zeenet/lease`; add the owner-authorized workflow files through a reviewed PR; verify read-back state and negative cases. Every remote change is separately authorized and logged.
4. **B3 — Real multi-member/device verification:** second developer on their own device runs real viewer, unauthorized-push, lease-conflict/stale/expired, valid-PR, self-approval, and end-shift revocation checks; capture API snapshots, GitHub results, public-safe logs, and timestamps. No fixture result is substituted for this evidence.
5. **B4 — Evidence and independent acceptance:** update [P0-05 execution report](../07-plan/p0-05-execution-report.md), delivery gates, gaps register, and `plan-status.json` only if all required evidence exists and independent review passes; otherwise leave P0-05/P0-07 pending and record the remaining gap.

### Rollback and safety

- Before any change, capture the current read-only protection/probe snapshot and record the exact Phase A state; if a Phase B change causes unintended blocks, the owner can revert only to the recorded prior state after logging the incident. Never weaken protection silently to bypass a failing check.
- Keep all secrets out of Git, workflow files, PR comments, and logs. Use only synthetic data in CI fixtures.
- If a capability is unavailable, or onboarding/second-device testing is deferred (second-device testing is suspended until the next developer joins), stop at that node, keep the repository on the last verified protection state, and report the deferral rather than simulating enforcement.

### Non-claims

This draft is a plan only. It does not create organizations, transfer repositories, invite members, change visibility, apply rulesets/branch protection/actions permissions, add workflow files, run CI on GitHub, publish images, deploy to a VPS, or provide unauthorized-push or second-member evidence. P0-05, P0-07, and the G-17 gap remain open until authorized real configuration and evidence exist. Phase B is deferred and is not a `P0-LDG-01` blocker; no setting is applied.


### 2026-12-25 owner-authorized candidate update

The owner authorized implementation on an isolated PR and native CI without executing Codex or Docker for this round. [Engineering workflow](engineering-workflow.md) defines current check names, protected rollout, new six-role agreement and candidate-level proof boundaries. The prior proposed configuration remains historical until real server-side readback. The candidate must not enable branch protection until trusted base workflow and real green pilot/check source are verified and an eligible independent reviewer is available. If the lease check cannot be bound to the exact PR head, keep Phase B HOLD and correct the design. No second-member test or production deployment is claimed.

The candidate's base-only lease evaluator explicitly posts a check to the PR head using a narrowly scoped `checks: write` token; it never checks out/executes head code or uses deployment secrets. This supersedes the earlier read-only-token concept for the trusted metadata-only evaluator, not untrusted quality checks. Verify exact check source, head association and real negative cases on a post-bootstrap pilot before requiring it. No status is an atomic merge-time TTL guarantee; recheck immediately before merge.

## Specialist activation and local migration (2026-12-25)

The role registry has exactly six logical specialists, not twelve: .github/agents canonical definitions generate the six .opencode/agents profiles. The project keeps the existing commander/primary agent separate. Profiles are compatible with OpenCode's documented V1 permission fields and V2 compatibility reader; they inherit the parent model instead of pinning a paid model. Read-only product/architect/QA roles deny edit and shell; backend/frontend/platform request approval before editing or executing. Every role denies child delegation and outside-project access in the OpenCode profile. These are client permissions, not an operating-system sandbox or server policy; global settings and the actual installed OpenCode version/runtime still require verification. Do not use blanket auto-approval; never bypass the writer lease or GitHub gates.

Retired IDs and replacement roles: zn-analyst/zn-product-manager/zn-prompt → zn-product; zn-database → zn-architect; zn-frontend-qa/zn-reviewer → zn-qa; zn-devops/zn-efficiency/zn-governance/zn-police → zn-platform. Four existing IDs remain, two new IDs replace the ten retired IDs. No extra agents are created for deterministic work.

After the reviewed revision is available locally, close OpenCode and run from the project root:

~~~text
python -B tools/zn_agents.py check
python -B tools/zn_agents.py audit
python -B tools/zn_agents.py migrate
python -B tools/zn_agents.py migrate --apply
python -B tools/zn_agents.py audit
~~~

Only the explicit apply command moves allowlisted **untracked** project-local files to a unique ignored .zeenet/local/agent-quarantine directory while preserving original paths/content and creating a manifest. Actively named OpenCode files whose content differs from the generated canonical profile are treated as stale legacy files and quarantined too; exact canonical files are preserved. Dry-run is read-only. Symlinks/reparse points, tracked legacy files or tracked ancestor paths, stale plans (including changed file metadata), and unexpected paths fail closed; on a partial failure the tool attempts to restore moves without overwriting data. Unrelated or unknown custom files and global configuration are not changed. The audit reports presence of project config overrides without reading their content; review those manually, and inspect effective agents in the actual OpenCode UI after restart. The metadata check is not an atomic concurrency lock: stop OpenCode and other local writers before applying. A backup can be restored by moving each file listed in its manifest back to its original absent path while OpenCode is stopped; never overwrite existing files. CI checks the canonical/profile registry and tests migration fixtures; it does not prove a user's local runtime is installed or cleaned. No Codex or Docker was run for this round.

References: [OpenCode agent profiles](https://opencode.ai/docs/agents), [V1 compatibility](https://opencode.ai/docs/migrate-v1), [GitHub custom agents](https://docs.github.com/en/copilot/reference/custom-agents-configuration).
