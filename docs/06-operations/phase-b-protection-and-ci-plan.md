# Phase B GitHub Protection and CI Execution Plan (Draft Only)

## Status and authority

**Planning draft recorded 2026-12-19. No Phase B GitHub, repository, branch, organization, Actions, CI, ruleset, collaborator, or visibility setting is applied or authorized by this document.** Phase A classic protection on `main` (applied 2026-12-18 after explicit owner confirmation) remains the only remote protection change. Everything below is a proposal that requires separate, explicit owner authorization and a read-only capability/state probe before any remote mutation. The owner's 2026-12-19 sequencing decision ([ADR-0002](../02-architecture/adr-0002-local-docker-development-first.md)) defers Phase B and suspends second-device testing until the next developer joins; neither blocks local development or `P0-LDG-01`.

This plan supports pending rows P0-05 (repository access and server-side lease enforcement), P0-07 (real fault/recovery evidence), P0-08/P0-09 (watcher/CI and least-privilege evidence), and P0-18 (two-device handoff). It does not accept any row, close G-17, or replace the [repository access policy](../00-governance/repository-access-policy.md), [writer-lease workflow](writer-lease-workflow.md), or [delivery gates and evidence](delivery-gates-and-evidence.md). No row is accepted and no G-17 closure is claimed by this draft; local `P0-LDG-01` does not depend on it.

## Recorded baseline (no new remote probe in this change)

- Repository `starqom/ZeeNet` is public on a personal account with one collaborator/admin (`starqom`), no organizations, no rulesets, and no additional members, invitations, deploy keys, webhooks, environments, or Actions secrets/variables recorded in the 2026-12-18 read-only probe.
- Phase A classic branch protection on `main` blocks force-push and deletion, enforces administrators for those rules, and requires linear history. It does not require pull requests or status checks, restrict pushers, validate the writer lease, or prove unauthorized-push rejection.
- The writer lease (`zeenet/lease` branch), local session/device binding, shift lifecycle, and watcher guard are cooperative client-side controls. A write-authorized actor can bypass them with raw Git unless GitHub itself requires a protected merge path and an independent check.
- Real second-member/device viewer and unauthorized-push evidence is unavailable (G-17). No GitHub mutation may be simulated as that evidence.

## Objectives and acceptance boundary

Phase B must make the remote repository reject publication that does not satisfy the access policy, rather than only asking cooperative tools to stop. Success requires all of the following with real server-side evidence and independent review:

1. `main` accepts changes only through pull requests with an independent approval and required passing status checks; force-pushes and deletions stay blocked, administrators are enforced, and no actor can bypass the requirements.
2. A required CI check validates the active writer lease before a PR can merge: the PR's base is current `origin/main`, the lease is active and unexpired, the lease branch is protected, and the lease owner matches the authenticated PR author/actor. The check never grants write access and never receives repository secrets.
3. The lease branch (`zeenet/lease`) and workflow definitions are protected against unreviewed rewrite. A write-authorized member cannot rewrite history, delete the lease branch, or replace the check workflow to approve their own change.
4. Write capability is temporary and least-privilege: reviewers/viewers stay read-only, only the active shift holder receives write-capable access or credentials, and write access is removed or downgraded after the shift. Owner/admin access is break-glass only and cannot self-approve routine changes.
5. A real second developer on an independent device with their own MFA-protected account demonstrates: viewer cannot push directly to `main`; a direct push by a write-authorized member is rejected; a PR without the active lease fails the check; a stale-base, expired, released, or other-owner lease fails the check; a valid lease with independent review passes; self-approval is impossible; and temporary write access is removed at shift end.
6. No real customer data, secrets, raw screenshots, backups, or local state are placed in GitHub, CI logs, PRs, or artifacts.

## Feature and plan decisions (must be verified live before applying)

GitHub capabilities differ by repository owner type, visibility, and plan. The live read-only probe must confirm each item before the owner approves a path; the plan must not assume a capability because it exists in GitHub documentation.

### Option A — Personal repository (current structure) with required PR and lease check

- Keep the current public personal repository and refined-only guardrail; enable required pull-request review, required status checks, admin enforcement, stale-review dismissal, conversation resolution, and linear history on `main` if the current plan and visibility support them.
- Protect `zeenet/lease` too, ideally with equivalent protection or a ruleset that blocks force-push/deletion and requires the lease validation check/PR path.
- Limit: collaborator write permission is repository-wide, so "temporary write access" means granting and revoking repository write/collaborator or credential access per shift; branch-level actor restrictions, teams, custom roles, organization MFA, and organization-grade separation of duties are unavailable without moving to an organization.
- The required lease check must run from trusted workflow definitions (base branch, read-only token, no `pull_request_target` with untrusted PR code) and must read the lease branch via the API at the PR base. Because a repository writer can normally edit a workflow on a branch, protection of the default-branch workflow path and the lease branch is part of the security boundary; restricting who can modify Actions/workflows may require owner/organization controls.
- This option can close part of G-17 with a real second account as reviewer and temporary writer, but the reviewer cannot review if they are the only other writer and the PR author is the sole member. At least two additional accounts are needed for independent writer/reviewer testing, and the owner must not be forced to self-review.

### Option B — Organization-owned repository with teams and rulesets

- Transfer or create the repository under an owner-approved organization; require organization-level MFA, teams for viewer/writer/reviewer/owner roles, rulesets with restricted push/merge actors, and team-based review separation. Preserve public visibility under ADR-0003.
- Benefits: organization MFA enforcement, team-scoped permissions, rulesets that can target `main` and `zeenet/lease`, bypass lists that exclude routine writers, and cleaner onboarding/offboarding.
- Requirements: owner decision on account/organization ownership and billing/plan; GitHub plan capability verification; visibility decision; migration of existing Phase A protection state; refresh of the access policy, probe output, and all P0-05 evidence. This plan does not create an organization or transfer the repository.

**Recommendation:** authorize a read-only capability/state probe first, then choose the smallest path that satisfies objectives 1-6. Option A is the least disruptive pilot if the live probe confirms required PR review, required status checks, admin enforcement, and workflow/lease-branch protection are available and if at least two additional members can be onboarded. Move to Option B if the current plan lacks the required controls or if organization MFA/team separation is required for P0-05 acceptance.

## Proposed configuration (not applied)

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

## CI execution plan

No workflow file is added in this change. After owner authorization, the implementation should be a small protected workflow set with least privilege:

1. **Trigger and trust boundary:** run on `pull_request` targeting `main` with read-only permissions; never check out and execute untrusted PR code in a job that has write permissions or secrets. Workflow definitions live on the protected base branch, and `zeenet/lease` is read through the API. Avoid `pull_request_target` unless an independent threat review proves the job never executes PR-controlled content with elevated access.
2. **Lease validation job (`lease-guard`):** check out only trusted helper code from the base branch (or run a pinned standard-library script), fetch `lease.json` from `zeenet/lease` read-only, validate strict JSON schema/timestamps/owner/base, compare with PR base SHA and author login, emit a concise pass/fail summary without printing tokens or local paths, and fail closed on any API/network/parse error.
3. **Repository checks job:** validate changed files without mutation; run Python compile, `bash -n`, markdown-link check, `docs/07-plan/plan-status.json`/dashboard derivation check, and the local safety scanner on the diff. Docker-dependent verification may be a separate optional required job only after runner capability and timing are measured; it must use synthetic fixtures and never connect to VPS/production.
4. **Concurrency and supply chain:** cancel superseded PR runs, use a concurrency group keyed by PR, pin every third-party action to a full commit SHA, keep `permissions` minimal, avoid persistent self-hosted runners, and retain logs for review. No auto-merge, no workflow write, no registry push, no deployment, and no Git mutation from PR checks in this phase.
5. **Required checks:** mark only stable, deterministic checks as required on `main` after a pilot run; ensure renaming/replacing a required check cannot silently weaken protection, and keep a documented owner-only emergency procedure for changing protection (audited and evidenced).

## Owner-gated rollout steps

Each step requires explicit owner approval for the exact next action; no step automatically authorizes a later mutation.

1. **B0 — Read-only baseline and decision:** run the existing read-only probe (`tools/probe_github_access.py`) plus any read-only plan/org capability check; record repository visibility, owner type, plan limits, current protection/rulesets, actions permissions, and available reviewer/plan features. Owner selects Option A, B, or C and confirms budget/visibility implications. No mutations.
2. **B1 — Owner decision record:** record the chosen option, accounts to onboard (public handles only after consent), MFA attestation procedure, temporary write policy, required checks, and rollback/disable procedure in the access policy and P0-05 evidence. No mutations.
3. **B2 — Onboard accounts and pilot protection:** invite/authorize the minimum accounts; apply approved protections to `main` and `zeenet/lease`; add the owner-authorized workflow files through a reviewed PR; verify read-back state and negative cases. Every remote change is separately authorized and logged.
4. **B3 — Real multi-member/device verification:** second developer on their own device runs real viewer, unauthorized-push, lease-conflict/stale/expired, valid-PR, self-approval, and end-shift revocation checks; capture API snapshots, GitHub results, public-safe logs, and timestamps. No fixture result is substituted for this evidence.
5. **B4 — Evidence and independent acceptance:** update [P0-05 execution report](../07-plan/p0-05-execution-report.md), delivery gates, gaps register, and `plan-status.json` only if all required evidence exists and independent review passes; otherwise leave P0-05/P0-07 pending and record the remaining gap.

## Rollback and safety

- Before any change, capture the current read-only protection/probe snapshot and record the exact Phase A state; if a Phase B change causes unintended blocks, the owner can revert only to the recorded prior state after logging the incident. Never weaken protection silently to bypass a failing check.
- Keep all secrets out of Git, workflow files, PR comments, and logs. Use only synthetic data in CI fixtures.
- If a capability is unavailable, or onboarding/second-device testing is deferred (second-device testing is suspended until the next developer joins), stop at that node, keep the repository on the last verified protection state, and report the deferral rather than simulating enforcement.

## Non-claims

This draft is a plan only. It does not create organizations, transfer repositories, invite members, change visibility, apply rulesets/branch protection/actions permissions, add workflow files, run CI on GitHub, publish images, deploy to a VPS, or provide unauthorized-push or second-member evidence. P0-05, P0-07, and the G-17 gap remain open until authorized real configuration and evidence exist. Phase B is deferred and is not a `P0-LDG-01` blocker; no setting is applied.


## 2026-12-25 owner-authorized candidate update

The owner authorized implementation on an isolated PR and native CI without executing Codex or Docker for this round. [Engineering workflow](engineering-workflow.md) defines current check names, protected rollout, new six-role agreement and candidate-level proof boundaries. The prior proposed configuration remains historical until real server-side readback. The candidate must not enable branch protection until trusted base workflow and real green pilot/check source are verified and an eligible independent reviewer is available. If the lease check cannot be bound to the exact PR head, keep Phase B HOLD and correct the design. No second-member test or production deployment is claimed.

The candidate's base-only lease evaluator explicitly posts a check to the PR head using a narrowly scoped `checks: write` token; it never checks out/executes head code or uses deployment secrets. This supersedes the earlier read-only-token concept for the trusted metadata-only evaluator, not untrusted quality checks. Verify exact check source, head association and real negative cases on a post-bootstrap pilot before requiring it. No status is an atomic merge-time TTL guarantee; recheck immediately before merge.
