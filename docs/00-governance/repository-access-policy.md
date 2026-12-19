# Repository Access Policy (P0-05)

## Status and authority

**Policy candidate recorded 2026-12-18 for P0-05; P0-05 remains `pending`.** This document is the canonical access policy for the ZeeNet V5 repository and five-developer team. The companion [writer-lease workflow](../06-operations/writer-lease-workflow.md) defines the shared command protocol, and the [P0-05 execution report](../07-plan/p0-05-execution-report.md) records the local lease verification, the read-only GitHub capability snapshot, and the evidence that is deferred. Under the owner's 2026-12-19 sequencing decision ([ADR-0002](../02-architecture/adr-0002-local-docker-development-first.md)), local Docker development continues and second-device testing/second-member onboarding are suspended until the next developer joins; they do not block local development or `P0-LDG-01`.

This policy covers repository access, not product authentication or customer/admin application roles. It does not configure GitHub by itself. On 2026-12-18, after explicit owner confirmation (`starqom`), Phase A classic branch protection was applied to `main` through `tools/main_protection.py` and verified: force pushes and branch deletion are blocked, administrators are enforced, and linear history is required. The remaining baseline is unchanged: public repository, owner `starqom` as the only collaborator/admin, no rulesets, no additional members, no required PR review/status check or push-actor restriction, no CI lease check, and no server-side enforcement of the writer lease. Phase B remains deferred; no Phase B setting is applied.

A separate draft [Phase B protection and CI plan](../06-operations/phase-b-protection-and-ci-plan.md) records the proposed required PR review/status checks, lease-validation boundary, organization/private options, onboarding/MFA, temporary write grants, rollout, and evidence steps. It is planning only: no Phase B GitHub, CI, collaborator, ruleset, organization, or visibility setting has been applied or authorized. Under the owner sequencing decision, Phase B is not a local `P0-LDG-01` blocker; second-device testing is suspended until the next developer joins.

Related authority: [repository visibility](repository-visibility.md) (public-now/refined-only and private-before-P4), [delivery gates and evidence](../06-operations/delivery-gates-and-evidence.md) (single writer lease, Git safety, acceptance evidence), [conflicts register](conflicts-register.md) (C-02), and [gaps and missing items](gaps-and-missing-items.md).

## Five-developer access structure

Five developers use five distinct personal GitHub accounts. Seat 1 (owner `starqom`) is the only account currently provisioned; its MFA state still needs direct owner attestation. Seats 2-5 are the onboarding target and are **not yet provisioned** (no invitations exist). A developer may hold more than one V5 role, but write authority comes only from holding the active writer lease during a shift. Onboarding seats 2-5 and second-device testing are suspended until the next developer joins; the owner decision does not block local development or `P0-LDG-01`.

| Seat | V5 role coverage (examples) | Baseline GitHub access | Write eligibility | Separation-of-duty rule |
|---|---|---|---|---|
| 1 — owner/admin | Repository owner (`starqom` account and admin role verified), emergency admin, visibility authority | Admin; personal MFA required and direct attestation pending; phishing-resistant second factor preferred | Break-glass administration and lease recovery only; not a routine writer while another member holds the lease | Approves membership, visibility transition, and forced recovery; does not review their own changes |
| 2 — delivery writer | `zn-conductor`, with `zn-devops` as needed | View-only outside shift | Active shift holder only; primary `main` publisher | Another member reviews before acceptance; no self-approval |
| 3 — infrastructure writer | `zn-devops`, `zn-backend` as assigned | View-only outside shift | Active shift holder only for assigned infrastructure rows | Does not approve their own infrastructure evidence |
| 4 — product/analysis writer | `zn-analyst`, `zn-product-manager`, frontend/domain as assigned | View-only outside shift | Active shift holder only for assigned docs/specification rows | Requirements/evidence changes require independent review |
| 5 — reviewer/governance | `zn-governance`, `zn-api-qa`, `zn-frontend-qa` as assigned | View-only; read access for review | Active shift holder only for governance/review-process work | Never reviews changes they authored; reviewer role is independent of the writer lease |

Onboarding and access-grant rules:

1. Invite the developer's own GitHub account; never create or share a common team account. Record the mapping of seat to public GitHub handle once onboarding is approved; do not invent handles.
2. Grant the minimum baseline: read-only on a private repository (or default public read). Do not give repository-wide write permission to all five members. On a personal-account repository, collaborator `write` is repository-wide, not branch-scoped; granting it requires the server-side protections in this policy first.
3. Only the active shift holder may hold a write-capable credential or be granted `write` for that shift. Remove or downgrade temporary write access at shift end. Viewers keep read-only access.
4. Repository-owner/admin is an emergency role. The owner must not push directly to `main` while another developer holds an active lease except for recorded break-glass recovery, and admin bypass must be disabled where server-side protection supports it.
5. Repository transfer to an organization, if chosen later, must retain equivalent or stronger controls: organization-level MFA requirement, teams, rulesets, restricted push actors, and no shared roles. Current account has zero organizations, so those controls do not exist yet.

## Authentication, MFA, and personal credentials

- **Personal identity:** every developer authenticates with their own GitHub account. Shared passwords, shared personal access tokens, copied SSH keys, and shared agent sessions are forbidden.
- **MFA/2FA:** every developer enables MFA on their own account before receiving write eligibility. Prefer passkeys or hardware security keys for the owner/admin and for members who can recover leases. Store recovery codes offline outside the repository.
- **MFA evidence:** the GitHub probe cannot observe the authenticated account's MFA state (`viewer_2fa_observed=unknown` with the current token). MFA must be checked directly in GitHub account security settings during onboarding and before the private-before-P4 transition. Record only the verification date/result, never recovery codes or secrets.
- **Per-developer credentials:** use personal SSH keys (protected by a passphrase/OS keychain, with GPG/SSH signing where available) or a fine-grained personal access token limited to the required repository and permissions. Do not commit tokens, key material, credential-helper caches, or `.env` files. No long-lived classic token with broad scopes.
- **Per-device state:** each clone/device gets its own local lease device id under ignored `.zeenet/local/lease/`. Do not copy local lease state between devices; it is a session convenience, not an authentication secret. A second session on the same account is still blocked from treating itself as the holder.
- **Deploy keys, GitHub Apps, and CI credentials:** if added later, each must be least-privilege, separately documented, and never reuse a developer's personal credential. Deploy keys get write access only if publishing requires it; prefer read-only or short-lived scoped credentials. Current baseline has zero deploy keys, webhooks, Actions secrets/variables, and environments.
- **Offboarding/emergency:** revoke the member's collaborator access and personal credentials/keys for this repository, rotate any shared operational secret they could access (without placing secrets in Git), recover or release any lease they hold with a public-safe reason, and audit recent pushes and lease history.

## Publication visibility and private-before-P4 guardrail

- **Public now, refined-only:** the repository is currently public by owner decision. Only refined, public-safe material may be published. Never commit secrets or credentials; raw archive/private source copies; exact commercial prices, plan rates, gift values, provider costs, or margins; real customer, recipient, KYC, payment, invoice, or bank data; raw screenshots; database dumps/backups; or local Docker volumes. Use the full rules and publication matrix in [repository visibility](repository-visibility.md) rather than duplicating value lists here.
- **Must become private before P4:** public visibility is not permission for P4 or sensitive work. Before any P4 work or P4-dependent preparation, the owner executes the [private-before-P4 checklist](repository-visibility.md#private-before-p4-checklist) and records date, approver, and evidence:
  1. Explicit owner confirmation of the visibility change and effective date.
  2. GitHub visibility changed to private and confirmed by an authorized maintainer.
  3. Collaborator access, deploy keys, tokens, CI secrets, and runner permissions reviewed for least privilege.
  4. Full history and all open branches/tags checked for accidental sensitive material, recognizing that private visibility does not retract cloned/cached public history.
  5. Fresh public-safety scan on the would-be P4 branch before push or deployment.
  6. P0-05 access/lease evidence and P4 gate evidence updated to reflect the private state.
- Until that transition is executed and evidenced, the repository stays public and only public-safe material may be merged. The private transition is **not executed** as of this policy date.

## `main` as the reference and Git safety

- `origin/main` is the shared reference. Start every shift by fetching and synchronizing with `origin/main`; use fast-forward updates only.
- Keep the worktree clean; do not use destructive reset, force-push, auto-stash, branch deletion, or history rewriting on shared `main`. Stop and report on conflicts or unexpected divergence.
- Do not edit `main` outside the lease workflow. The publisher runs the lease guard immediately before pushing and stops on any nonzero result. Pushing is still not deployment; deployment gates remain separate.
- All committed material passes the public-safety scan and repository gates. No force-add of ignored files or local state.

## Writer lease and view-only rule

- **One active writer:** only the developer holding the active writer lease may modify and publish to `main`. The lease lives on the shared branch `zeenet/lease` (`lease.json`) and is updated by Git ref compare-and-swap (non-fast-forward push rejection), so two simultaneous acquisitions cannot both succeed.
- **Lease content:** public-safe schema `zeenet-lease-v1` with lease id, owner handle, device id, session id, branch `main`, base SHA, state (`active`/`released`), acquisition/heartbeat/expiry times, TTL, release time, and optional recovery metadata. `lease.json` never contains secrets, personal email addresses, personal paths, or private data; lease commits use the fixed non-personal placeholder identity `ZeeNet Lease <lease@zeenet.invalid>`.
- **TTL and renewal:** default TTL is 900 seconds (15 minutes); allowed range is 1 second to 24 hours. The holder renews before expiry (recommended by half-TTL) and after integrating any new `origin/main` commits, using an explicit `--base-sha` checkpoint.
- **View-only outside shift:** every other developer is a viewer. Viewers may read, inspect `status`, and review, but must not acquire/modify the lease, hold write credentials, run holder-only commands, or push to `main`. Viewer read access is not a write grant.
- **End of shift:** confirm the final local `HEAD` equals `origin/main`, the worktree is clean, and no watcher/agent is still publishing; then release the lease. The lease tool's release operation does not itself certify tree cleanliness, so the operator/agent must verify it.
- **Expiry and recovery:** an expired lease blocks the old holder's guard and renewal. Another member may acquire after expiry; the new lease records the previous lease/owner/expiry as recovery metadata. An unexpired active lease cannot be taken over without explicit `--force` break-glass, which is restricted to the owner/governance with a public-safe reason and incident note. After any takeover, the previous holder's session no longer matches the remote lease and cannot renew, release, or guard.
- **Server-side boundary:** the lease, session binding, and guard are cooperative controls. They do not prevent a write-authorized actor from bypassing the tool with raw Git. Unauthorized-push rejection must be enforced by GitHub settings and proven with a real second member—not simulated. See the next section and the [P0-05 report](../07-plan/p0-05-execution-report.md).

## Preventing simultaneous changes and stale publication

| Layer | Mechanism | What it proves | Limit |
|---|---|---|---|
| Lease compare-and-swap | `push` of a child commit to `zeenet/lease`; server rejects non-fast-forward ref updates | Only one lease line survives concurrent acquisition; history retained | Requires write permission to the lease branch; a later admin can still rewrite if unprotected |
| Session/device binding | `renew`, `release`, and `guard` require the local session and device id recorded in the leased commit | A second clone/session—even under the same owner handle—cannot act as holder without acquiring/recovering | Local files can be copied; not cryptographic authentication against a hostile push-authorized user |
| Stale-base guard | `guard` confirms active lease, matching holder, non-expired TTL, and `origin/main == lease.base_sha` | A writer whose base is stale is blocked before publication; renewal to a new base requires explicit `--base-sha` equal to current `origin/main` | Advisory unless called by the publisher; race window remains between guard and push |
| Git fast-forward | Normal push to `main` rejects a non-descendant commit as non-fast-forward | Stale/divergent local histories cannot fast-forward silently | Does not block a descendant commit made without the guard, force-push, or unauthorized push when unprotected |
| GitHub server-side controls | Protect `main`/rulesets, required PR/status checks, force-push/deletion blocks, restricted pushers, org roles/MFA where applicable | Actual server rejection of unauthorized or stale/bypassing pushes | **Phase A applied 2026-12-18** (force-push/deletion blocked, admins enforced, linear history); PR/status checks, restricted pushers, lease enforcement, and org/MFA controls remain **not configured/verified** |
| Real second-member evidence | Second developer/viewer attempts with their own account on their own device; owner observes GitHub result | Required viewer/unauthorized-push evidence for P0-05 acceptance | **Suspended (deferred):** second member/device is unavailable until the next developer joins; local fixtures are not a substitute and this does not block `P0-LDG-01` |

Target server-side minimum before granting a second writer or accepting P0-05:

1. Protect `main` against force pushes and deletion; require independent review/checks or restrict who may update it; apply protection to administrators where supported. Confirm exact GitHub feature availability for this personal public repository and after any private transition/plan change.
2. Decide and configure how the lease is enforced at publication (for example, a required server-side check validating the lease holder/base before a PR can merge, or a restricted merge path). Native GitHub permissions are repo-wide for collaborators on a personal account; branch-level actor restriction, team bypass, custom roles, and organization-level MFA requirements require an organization/eligible plan, and push rulesets are for private/internal repositories. Do not describe these as active until configured and evidenced.
3. Keep write grants temporary and least-privilege; verify a real viewer cannot push while the lease is held and cannot acquire while another lease is active.
4. Record server-side evidence (API snapshot plus real member/device results) in the P0-05 report; only then may P0-05 acceptance be considered.

### Phase A applied (2026-12-18; owner-confirmed) and Phase B gates

The owner confirmed applying only the non-disruptive Phase A protections on the current personal public repository. `tools/main_protection.py` (read-only plan by default; `--apply` requires `--confirm-owner`) applied classic branch protection on `main` with exactly:

```json
{
  "required_status_checks": null,
  "enforce_admins": true,
  "required_pull_request_reviews": null,
  "restrictions": null,
  "required_linear_history": true,
  "allow_force_pushes": false,
  "allow_deletions": false
}
```

The script's follow-up GET verification passed for `enforce_admins`, linear history, blocked force-push, and blocked deletion, with no PR/status-check or push-restriction requirements. The read-only probe at `2026-12-18T18:53:11Z` reports `main_protected=yes protection_detail=present`, still public, one collaborator (`starqom:admin`), zero rulesets/invitations/keys/webhooks/environments/Actions secrets/variables, and no remote mutation during probing. This does **not** close P0-05: it blocks force pushes and deletion but does not stop a write-authorized member's normal push, enforce the writer lease, or prove unauthorized-push rejection.

Phase B remains pending. The draft [Phase B protection and CI plan](../06-operations/phase-b-protection-and-ci-plan.md) records the proposed sequence: read-only capability/state probe, owner choice between the current personal repository with required PR/lease checks and an eligible organization/private path, onboarding of at least two additional personal accounts with MFA attestation, temporary write grants, protection of both `main` and `zeenet/lease`, a read-only lease-validation CI check, negative real second-member/device tests, and independent evidence review. Every step requires separate explicit owner authorization; no Phase B setting, workflow, invitation, organization, or visibility change has been applied. Re-probe availability after any visibility or plan change. Phase B and second-device testing are deferred by the owner sequencing decision and do not block local development or `P0-LDG-01`.

## Enforcement and evidence status

| Requirement | Current status |
|---|---|
| Policy covering five developers, MFA/personal credentials, least privilege | **Policy recorded; provisioning pending** (only owner exists) |
| Public-now refined-only publication and private-before-P4 checklist | **Guardrail recorded; private transition not executed/evidenced** |
| Central writer lease with expiry/recovery, stale-base and concurrent acquisition controls | **Tooling built and locally verified** in a temporary local Git fixture; no remote lease branch created |
| Shared OpenCode/Claude Code/Codex mechanism | **Agent-agnostic CLI, wrapper, and protocol delivered**; OpenCode available locally and wrapper exercised; Claude Code/Codex CLIs absent, so their execution is not claimed |
| GitHub server-side capability probe | **Read-only probe executed**; current snapshot recorded in the [P0-05 report](../07-plan/p0-05-execution-report.md) and [delivery gates](../06-operations/delivery-gates-and-evidence.md); follow-up read-only snapshot after Phase A recorded in [delivery gates](../06-operations/delivery-gates-and-evidence.md) |
| GitHub server-side `main` protection | **Phase A applied 2026-12-18 after owner confirmation**: classic branch protection blocks force-push/deletion, enforces admins, requires linear history; no PR review, status check, or push-actor restriction; no rulesets; no lease enforcement. Phase B remains pending; a draft plan is recorded but no Phase B setting is applied or authorized |
| Real viewer test for second member | **Suspended (deferred)** — no second member/account/device until the next developer joins; not simulated; not a `P0-LDG-01` blocker |
| Unauthorized-push rejection | **Suspended (deferred)** — Phase A does not block normal pushes by a write-authorized second member; no second writer exists to test rejection until the next developer joins; not claimed |
| MFA per developer | **Pending onboarding verification**; API currently cannot confirm the owner's MFA state |
| P0-05 plan row | Remains **`pending`** with `receipt: null`; current counts live in `docs/07-plan/plan-status.json` (`118` total / `8` accepted / `110` pending after the P0-10/P0-11/P0-17/P1-01 acceptances). A Phase B plan draft is recorded; no Phase B setting is applied. P0-05 remains pending and is not a `P0-LDG-01` blocker; `P0-LDG-01` was accepted 2026-12-19 and P1 entered local Docker scope with all P1 rows pending at entry; P1-01 was accepted 2026-12-20 for bounded local capacity measurement only after independent review, leaving 13 P1 rows pending. |

The shared commands, exit codes, recovery procedure, and agent protocol are in [writer lease and shared agent workflow](../06-operations/writer-lease-workflow.md).
