# P0-05 Execution Report — Repository Access Policy and Writer Lease (Independent Parts)

## Status

**Pending — independent P0-05 components delivered; required acceptance evidence is not complete.** P0-05 remains `pending` with `receipt: null` in [`plan-status.json`](plan-status.json); current plan counts live in `plan-status.json` (**`118` total / `8` accepted / `110` pending** after the P0-10/P0-11/P0-17/P1-01 acceptances). This report does not mark P0-05 accepted and does not authorize Laravel/product code, broader P0-06+ rows, or P1 work.

| Field | Value |
|---|---|
| Plan row | `P0-05` (`zn-governance`) — repository access policy for public-now/refined-only and mandatory private-before-P4; MFA/personal keys; `main` as reference; writer lease; view-only access for other members during an active shift |
| Plan generation | `laravel-docker-vps-01` (`zeenet-plan-v5`) |
| Synced baseline before work | `main` at `108c6c5b8a527ee004e92ec5e5cf9a571b5028b4` (`origin/main` equal; clean worktree) |
| Report date | 2026-12-18 (+03:30) |
| Plan counts at validation | `118` total / `4` accepted / `114` pending (unchanged — P0-05 pending) |
| Repository visibility | **Public** by owner decision; refined public-safe material only; the earlier private-before-P4 deadline is superseded by ADR-0003 (public across phases) |
| Scope | P0-05 governance policy, agent-agnostic writer-lease tooling, deterministic local lease verification, read-only GitHub capability probe, and evidence. Initial work made no GitHub setting, visibility, collaborator, branch-protection, or lease-branch change; follow-up after explicit owner confirmation applied only Phase A classic branch protection to `main` via `tools/main_protection.py` (see follow-up below). No visibility, collaborator, ruleset, Actions, or lease-branch change |
| Canonical policy | [`repository-access-policy.md`](../00-governance/repository-access-policy.md) |
| Shared workflow | [`writer-lease-workflow.md`](../06-operations/writer-lease-workflow.md) |

**Implementation entry points:** [`tools/zn_lease.py`](../../tools/zn_lease.py), [`tools/zn_lease.sh`](../../tools/zn_lease.sh), [`tools/verify_p0_05.py`](../../tools/verify_p0_05.py), [`tools/verify_p0_05.sh`](../../tools/verify_p0_05.sh), [`tools/probe_github_access.py`](../../tools/probe_github_access.py), and follow-up [`tools/main_protection.py`](../../tools/main_protection.py).

## Required-evidence record

| Required evidence | Result |
|---|---|
| Owner/repo access policy covering public-now refined-only publication | **Delivered (candidate).** [Access policy](../00-governance/repository-access-policy.md) defines five personal developer seats (owner + four to onboard), least privilege, baseline read access, temporary writer-only grants, no shared accounts/tokens, MFA/personal keys per developer, `main` reference, writer lease, view-only rule, and public-safe publication limits. Only the owner account is currently provisioned. |
| Mandatory private-before-P4 checklist | **Historical checklist, later superseded by ADR-0003** (G-15: repository stays public across all phases). The six-step checklist in [repository visibility](../00-governance/repository-visibility.md) was mapped into the access policy; no visibility transition is required now. |
| Viewer test for the second member | **BLOCKED — not executed and not simulated.** The real GitHub repository has one collaborator (`starqom`, admin), zero invitations, and no second member/device credential. The local fixture proves a separate clone/session cannot renew/release/guard or acquire while a lease is active, but that is local lease evidence, **not** a GitHub viewer test. |
| Lease expiry | **Verified locally** in a temporary local bare-remote fixture: active lease blocked a second writer; renewal extended expiry; after real TTL expiry the old holder's `guard`/`renew` returned exit 5, takeover recorded `recovery.mode=expired`, and the old holder could not release the new lease. No GitHub server-side lease exists. |
| Unauthorized-push rejection | **BLOCKED — not tested and not claimed.** At the read-only probe snapshot (`2026-12-18T18:26:02Z`), `main` was unprotected, had zero branch rules/rulesets, and only the owner had admin access (Phase A protection was applied later after owner confirmation; see follow-up below). Local `guard` stale-base rejection (exit 6) and compare-and-swap race rejection (exit 4) work in the fixture, but a write-authorized actor could bypass the CLI with raw Git unless GitHub server-side controls are configured. No second writer exists to attempt a real push. |
| GitHub server-side enforcement capability probe | **Executed read-only** on 2026-12-18 (see initial snapshot below). At that snapshot `main` was unprotected; the later owner-confirmed follow-up applied only Phase A classic branch protection (force-push/deletion blocked, admins enforced, linear history). The probe itself made no remote mutation; PR/status checks, restricted pushers, lease enforcement, and org/MFA controls remain unconfigured. |
| Shared mechanism for OpenCode, Claude Code, Codex | **Delivered as one agent-agnostic mechanism:** `tools/zn_lease.sh` wrapper + `tools/zn_lease.py` CLI + shared protocol in the workflow doc, with identical exit codes/JSON output. OpenCode `v2.5.1` was available in baseline environment validation and the wrapper/CLI were executed through Git Bash here. `claude` and `codex` CLIs are not installed on `PATH`; their execution is not claimed. No custom agent definitions were installed. |
| Local lease/lock/expiry/two-session verification | **PASS** (local Git fixture only; see transcript below). Covers local-state ignore rules, acquisition, public-safe lease blob/commit identity, second-writer/same-owner second-session conflict, outside-shift holder commands denied, renewal, stale-base block + explicit re-base, release crash-retry, expiry, expired takeover, forced break-glass, concurrent race, strict fail-closed corrupt-lease handling, and wrapper entry point. |
| Independent review and P0-05 acceptance | **Not complete for acceptance.** Candidate review is recorded below; acceptance remains blocked until missing real second-member viewer and unauthorized-push rejection evidence exists and independent reviewer approves the complete row. |

## Implemented deliverables

| Path | Purpose |
|---|---|
| `docs/00-governance/repository-access-policy.md` | Canonical access policy: five-developer structure, MFA/personal credentials, public-now/private-before-P4 mapping, `main`/Git safety, writer-lease/viewer rules, concurrent/stale-publication layers, GitHub server-side targets, onboarding/offboarding, evidence status |
| `docs/06-operations/writer-lease-workflow.md` | Shared operational runbook and agent contract usable from OpenCode, Claude Code, Codex, or a plain shell; commands, exit codes, shift/viewer/recovery procedures, limits |
| `tools/zn_lease.py` | Python 3.8+ standard-library CLI: `status`, `acquire`, `renew`, `release`, `guard`, `recover`; `zeenet/lease` branch CAS; strict fail-closed lease/JSON/tree validation; local session/device/session-id binding; TTL consistency; atomic local state writes |
| `tools/zn_lease.sh` | Shared Bash entry point for all agents; discovers Python 3.8+ and executes `zn_lease.py` |
| `tools/verify_p0_05.py`, `tools/verify_p0_05.sh` | Deterministic local verification in a temporary bare repository and clones; no GitHub or Docker dependency, removes temp state including read-only Git objects |
| `tools/probe_github_access.py` | Read-only `gh api --method GET` snapshot of repository, collaborators, invitations/keys/hooks/environments/Actions, branch protection/rulesets; never mutates remote or prints emails/tokens |
| Updated governance/operations/plan/index docs | Cross-links and honest pending status in `repository-visibility.md`, `delivery-gates-and-evidence.md`, `gaps-and-missing-items.md`, `conflicts-register.md`, `authority-and-change-control.md`, `v5-rebuild-plan.md`, `security-and-access-requirements.md`, `README.md`, and `docs/README.md`; `.gitattributes` adds LF for `*.py` |

`docs/07-plan/plan-status.json` was **not modified**: P0-05 stays `pending`, `receipt` stays `null`, and no acceptance counts changed.

## Access structure summary

The full policy is canonical in [repository-access-policy.md](../00-governance/repository-access-policy.md). In brief:

- **Five distinct personal GitHub accounts:** owner/admin break-glass (seat 1, `starqom` account and admin role verified; MFA attestation pending), delivery writer, infrastructure writer, product/analysis writer, and independent reviewer/governance (seats 2-5 not yet onboarded). Roles may overlap; write authority comes only from the active shift lease.
- **Least privilege:** read-only is the default for everyone outside the active shift. Only the active holder gets write capability; owner/admin does not push routinely during another's lease and avoids bypass. Collaborator `write` on a personal-account repository is repository-wide, so it must not be granted to a second writer until server-side `main` protections and the lease enforcement approach are configured and tested.
- **Independent authentication:** each developer uses their own account, MFA/2FA (passkey/security key preferred for owner), and personal SSH/GPG keys or fine-grained tokens; no shared accounts, passwords, tokens, or keys. The GitHub probe cannot observe MFA (`viewer_2fa_observed=unknown`), so onboarding must verify it directly in GitHub settings.
- **Viewers outside shift:** may read and run `status`; may not acquire during an active lease, write, renew/release/guard, or push. Local fixture verifies the tool rejects such holder attempts; real GitHub account-level denial remains part of the blocked second-member evidence.
- **Public-now/refined-only:** the access policy maps the public-safe publication guardrail. The earlier private-before-P4 checklist is historical and superseded by ADR-0003 (public across phases). Secrets, raw private/archive content, commercial values, real data, backups, and local volumes remain forbidden while public.

## GitHub server-side capability probe (read-only)

Command (Python 3.14.4, `gh` CLI with active admin account `starqom`; GET requests only):

```bash
py -3 -X utf8 -B tools/probe_github_access.py
```

Observed output (`2026-12-18T18:26:02Z`; time-sensitive snapshot):

```text
probe=github_read_only
observed_at=2026-12-18T18:26:02Z
repo=starqom/ZeeNet
visibility=public private=no default_branch=main archived=no disabled=no
viewer_login=starqom viewer_admin=yes viewer_2fa_observed=unknown user_orgs=0
collaborators=1 detail=starqom:admin
invitations=0 deploy_keys=0 webhooks=0 environments=0 actions_secrets=0 actions_variables=0
actions_enabled=yes actions_allowed=all actions_default_token=read actions_can_approve_pr=no sha_pinning_required=no
secret_scanning=enabled push_protection=enabled dependabot_security_updates=disabled
main_protected=no protection_detail=unprotected
branch_rules=0 types=none rulesets=0
merge_methods=merge,rebase,squash auto_merge=no delete_branch_on_merge=no update_branch=no
issues=yes projects=yes wiki=yes discussions=no
remote_mutations=none
scope_note=current server state snapshot only; not a second-member viewer or unauthorized-push rejection test
```

What this establishes and what it does not:

| Finding | Consequence for P0-05 |
|---|---|
| Repository is public, active, default branch `main`, viewer is admin; `main` returns "Branch not protected", branch rules `[]`, rulesets `[]` | No server-side push restriction, review requirement, force-push/deletion block, or ruleset currently protects `main`. Unauthorized-push rejection cannot be claimed. |
| Only collaborator is owner `starqom` (admin); zero invitations, deploy keys, webhooks, environments, Actions secrets/variables; zero organizations | Four developer seats are not provisioned; real second-member/viewer test and per-developer MFA/credential attestation are impossible in current state. Personal repo has no org teams/org-level MFA enforcement. |
| Actions enabled with all actions allowed, default workflow token permission `read`, Actions cannot approve PR reviews, SHA pinning not required | Useful safe defaults, but no CI check currently validates lease/access; `sha_pinning_required=false` is a hardening gap for future workflow pinning. No workflow files exist yet. |
| Secret scanning and push protection enabled; Dependabot security updates disabled | Push protection gives some server-side secret-leak blocking while public; Dependabot updates are not an access control. |
| Merge commit/rebase/squash allowed; auto-merge, update-branch, delete-branch-on-merge disabled | Consistent with current manual flow; merge settings are not branch protection. |
| Probe makes no changes (`remote_mutations=none`) | Probe is an observation/capability snapshot; configuring controls requires a separate authorized change. |

Read-only capability assessment against GitHub documentation at the initial probe (nothing was configured in that probe; the later owner-confirmed follow-up applied only Phase A classic `main` protection):

- **Available server-side controls on GitHub.com (eligibility depends on repository ownership/plan):** branch protection and rulesets can block force pushes/deletions, require pull requests/reviews/status checks/linear history/signed commits/lock branches, and restrict or bypass actors; push rulesets can block forbidden paths/extensions/sizes on private/internal repositories; required status checks can gate merges on a validated check. Some capabilities used for least-privilege actor restriction (bypass lists, "restrict who can push", teams, custom roles, organization-level required 2FA) require an organization/eligible plan; this repository is currently personal-account owned, so those are not currently available/verified. Exact availability after the repository becomes private (and any plan change) must be re-probed before relying on it.
- **Official references:** GitHub Docs — "About protected branches", "About rulesets", "Available rules for rulesets", and "Requiring two-factor authentication in your organization" (retrieved 2026-12-18). Links: `https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches`, `https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets`, `https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets`, `https://docs.github.com/en/organizations/keeping-your-organization-secure/managing-two-factor-authentication-for-your-organization/requiring-two-factor-authentication-in-your-organization`.
- **No native writer-lease awareness:** GitHub branch protection/rulesets do not know about `zeenet/lease`. A real server-side enforcement design needs an additional mechanism (for example, a required status check/PR gate that verifies an active lease holder/base, or an owner-mediated/automated merge path with write access limited accordingly). This is a design requirement, not implemented or claimed.
- **Why the initial probe made no remote mutation:** changing branch protection/rulesets or collaborators affects the workflow, requires the repository/plan decision and owner setup, and cannot be validated for unauthorized-push rejection without a real second member/device. Enabling controls without that validation would still not close P0-05. The initial policy therefore recorded the controls as required, observed as unconfigured, and left the row pending. The later owner-confirmed follow-up applied only Phase A classic branch protection (force-push/deletion blocked, admins enforced, linear history) and kept the row pending; Phase B restrictions, lease validation, and real second-member evidence remain open.

## Local deterministic verification

Command (Git Bash on Windows; Git `2.56.0.windows.4`; Python `3.14.4`; temporary local bare remote only):

```bash
./tools/verify_p0_05.sh
```

Final output (temporary paths omitted by design; fixture removed on exit):

```text
local_state_ignored=PASS
fixture_setup=PASS local_bare_remote=yes lease_absent=yes
baseline_status=PASS state=none
shared_wrapper_entrypoint=PASS
invalid_inputs_rejected=PASS exit=2
acquire=PASS schema=zeenet-lease-v1 base_matches_main=yes lease_blob_lf_only=yes
second_writer_and_same_owner_second_session_conflict=PASS exit=4
outside_shift_control=PASS guard=7 renew=7 release=7 lease_unchanged=yes
renew_and_guard=PASS
stale_publication_blocked=PASS exit=6 remote_main_unchanged=yes wrong_base_rejected=yes
sync_renew_guard_publish=PASS
release_and_crash_retry=PASS already_released=yes post_release_guard=7
active_lease_blocks_other_writer=PASS exit=4
lease_expiry_blocks_publication=PASS exit=5
expired_lease_recovery=PASS mode=expired previous_holder_locked_out=yes
forced_recovery=PASS mode=forced-active previous_holder_locked_out=yes
release_after_recovery=PASS
concurrent_acquire_race=PASS successes=1 conflicts=1 lease_consistent=yes
corrupt_local_state_fails_cleanly=PASS exit=2
corrupt_lease_fails_closed=PASS exit=2 variants=incomplete,crlf,duplicate_key,tampered_expiry main_unchanged=yes
scope=local_git_fixture_only github_mutation=no second_member_test=not_claimed
P0-05 local lease verification: PASS
```

What the checks demonstrate:

1. **Ignore/public-safe state:** `.zeenet/local/lease/device.json` and `session.json` are Git-ignored; the lease blob on the temporary remote is LF-only JSON containing exactly the schema's public-safe fields with no email, path, or secret, only `lease.json` is committed as a regular 100644 blob on `zeenet/lease`, and commit metadata uses the fixed placeholder identity `ZeeNet Lease <lease@zeenet.invalid>` rather than any local Git identity.
2. **Atomic acquisition and conflict:** A acquires at current `origin/main`; B and a second clone of A's owner both fail with exit 4; the remote lease commit is unchanged. A `guard` passes only at the leased base.
3. **Session binding/viewer control:** B has no local session and receives exit 7 for `guard`, `renew`, and `release`; A's lease remains active. The holder commands do not accept public lease metadata alone or `--lease-id`/`--owner` overrides—the clone's ignored session, session id, and device identity must match the remote lease.
4. **Renewal and stale publication:** A renews and extends expiry. While A holds the lease with local work, an external clone advances `origin/main`; A's `guard` fails stale (exit 6) and remote `main` is unchanged (no publication). Renewing to the old base also fails (exit 6). After rebase onto the new `origin/main`, explicit `renew --base-sha` checkpoints the lease and `guard` passes. A fast-forward push publishes, then `guard` fails stale (exit 6) until another explicit `renew --base-sha` checkpoints the new `origin/main` and `guard` passes again.
5. **Release/crash retry:** release marks the remote lease released and removes local session; restoring the saved session simulates a crash after remote release and returns `already_released=yes`, then clears session. Post-release `guard` is denied (exit 7). Release keeps the last heartbeat/expiry pair intact and records a separate release timestamp.
6. **Expiry:** B acquires with a 5-second TTL and renews; active lease blocks A (exit 4). After the real TTL elapses, status reports `expired`; B's `guard` and `renew` exit 5. A's `acquire` takes over and records `recovery.mode=expired`, `reason=lease-expired`, previous lease/owner/expiry; B's guard/release now exit 7 and cannot touch A's lease.
7. **Break-glass:** B cannot `recover` an unexpired active lease without `--force` (exit 4); whitespace-only, BEL/DEL, tab/newline, and bidi-format-control reasons are rejected (exit 2). With `--force` and a normalized public-safe reason, B receives a new lease with `recovery.mode=forced-active` and previous metadata; A's guard/release exit 7 and B's guard passes.
8. **Concurrent race:** two fresh clones start `acquire` simultaneously; server ref CAS yields exactly one success and one conflict (exit 4), remote lease matches the winner, winner guard passes, loser is denied.
9. **Fail-closed corruption:** four malformed `lease.json` commits pushed only to the temporary fixture's lease branch—incomplete schema/fields, CRLF line endings, duplicate JSON key, and tampered expiry/TTL—each make `status`, `acquire`, and `guard` exit 2 without changing `main`. Invalid UTF-8 local `session.json`/`device.json` state also exits 2 cleanly (no traceback).
10. **Shared wrapper and cleanup:** `tools/zn_lease.sh` is exercised through Bash and returns the same JSON state as direct Python execution; the temporary fixture (including read-only Git object files) is removed on exit.

**Fixes found during implementation:** earlier local runs exposed issues that were fixed before final validation: (a) Git 2.56 on Windows reports a lost lease-ref race as `remote rejected ... (incorrect old value provided)`/`cannot lock ref`; `push_lease` now classifies these CAS race markers as retryable conflicts. (b) The parser/validator was hardened to reject non-integer TTL input, unexpected fields, non-LF/duplicate-key JSON, inconsistent heartbeat/expiry/TTL, and unexpected lease-branch files; recovery reasons reject control/format characters (C0/C1, tab/newline, DEL, bidi overrides) before ordinary spacing is normalized; holder commands were bound to the local session/session-id/device so public `lease_id`/owner data alone cannot operate another holder's lease. (c) Release stopped overwriting the last heartbeat so expiry/TTL consistency remains verifiable; local state writes became atomic, and fixture cleanup handles read-only Git objects (verified no temp directories remain).

**Limits:** this verification is a local cooperative-protocol fixture, not a GitHub test. It does not prove server-side unauthorized-push rejection, cannot simulate the unavailable real second member/device, and does not create a remote lease branch. Local session/device binding is not cryptographic authentication; an agent or writer with shell/Git access and write credentials can bypass the CLI unless GitHub server-side controls prevent it. The wrapper test is skipped only when the discovered `bash` cannot access the workspace path (for example, invoking Python directly from PowerShell with WSL bash on `PATH`); running `./tools/verify_p0_05.sh` from Git Bash exercises it.

## Shared OpenCode / Claude Code / Codex mechanism

- **One mechanism, no agent fork:** all three agents invoke the same `tools/zn_lease.sh` wrapper (or the identical Python CLI) with the same subcommands, exit codes, and `key=value`/JSON output. The [workflow document](../06-operations/writer-lease-workflow.md#shared-agent-contract-opencode-claude-code-codex) is the contract to read at the start of any writer session. It is not an agent definition and adds no role installation.
- **Tool availability evidence:** `opencode v2.5.1` was available in the P0-03 environment validation; in this task the wrapper and CLI ran via Git Bash with Python 3.14.4. `claude` and `codex` commands were not found on `PATH` in this environment, so their execution is **not claimed**; compatibility rests on the shell/Python contract, not an installed integration.
- **Agent rules:** acquire only after sync; never run two active leases; stop on exit 4/5/6/7; run `guard` before push; renew/checkpoint after push or external `main` movement; release only when synced/clean; never bypass with raw Git/force-push or edit lease branch manually; use the developer's own credentials and never write secrets or `.zeenet/local/` into Git.
- **Broader tooling:** separate P0-06/P0-07 work delivers the independent `tools/zn_shift.*` shift subset (`bootstrap`, `sync`/`--check`, `stop`, `end-shift`, `recover`, `validate`, `status`, shared `launch`) with local fixture verification; `start`, `brief`, `whoami`, `check`, `finish`, watcher/CI/receipt automation remain pending P0 collaboration work (G-12). P0-05 itself delivers only the access policy, lease, probe, Phase A protection helper, verification, and shared protocol.

## Independent review (candidate — not row acceptance)

An independent candidate implementation review was run on 2026-12-18 over the staged diff and evidence (separate reviewer session; read-only inspection of the repository, plus a temporary local fixture check outside the repository). Verdict: **PASS for candidate implementation quality only — not P0-05 row acceptance**. Blocking findings: none. The row stays `pending` with `receipt: null` because the mandatory real second-member viewer and real unauthorized-push rejection evidence remain unavailable.

Non-blocking observations from that review and their disposition before publication:

1. **Exit-code table and lease field list in the workflow:** corrected `docs/06-operations/writer-lease-workflow.md` so no-session commands report exit 7, released-lease `renew`/`guard` exit 7 and `release` retry returns 0 with `already_released=yes`, `recover` on a released lease exits 3, session/device mismatch exits 2, and `schema` is listed as a required lease field.
2. **Transcript drift:** the report transcript was replaced with the verbatim final verification output (including the corrupt-local-state line and the full corruption-variant list).
3. **Local-state robustness:** invalid UTF-8 in `session.json`/`device.json` now fails cleanly with exit 2 (fixture assertions added), and first-time `device.json` creation uses atomic exclusive creation so two simultaneous `acquire` processes in a fresh same-clone checkout cannot overwrite each other's device identity.
4. **Probe hardening:** `summarize_protection` now distinguishes an unavailable/unprotected-unknown state (`present: null`, `main_protected=unknown`) from confirmed unprotected, non-dict payloads fail cleanly with exit 2, and rule/ruleset/collaborator entries are type-checked.
5. **Documentation nits:** added the missing "Available rules for rulesets" URL, made the post-push checkpoint wording match the fixture (a stale `guard` is asserted before the publication step, and post-push `guard` fails stale until re-checkpoint), and tightened the sync/renew/guard/publish check with an explicit stale-guard assertion.

Residual limits remain as stated under Limits below: the local protocol is cooperative, not server-enforced, and the reviewer did not re-run the live GitHub probe (snapshot values are the recorded script run).

## Explicitly not done and non-claims

- Initial P0-05 work made no change to GitHub repository visibility, collaborators, invitations, keys, webhooks, branch protection, rulesets, Actions, secrets, variables, or remote URLs, and created no lease branch on the real remote; probes were read-only GETs. The later owner-confirmed follow-up changed only Phase A classic branch protection on `main` (see below); visibility, collaborators, rulesets, Actions, and remote lease branch remain unchanged.
- No second developer onboarding, MFA verification, credential issuance, or real second-member/device viewer test; no unauthorized push attempt; Phase A does not block a write-authorized member's normal push, so unauthorized-push rejection is not claimed.
- No real MFA/2FA state confirmation (`viewer_2fa_observed=unknown`); no secret or personal recovery code recorded.
- No visibility transition is required: ADR-0003 keeps the repository public across phases with the refined-only public-safety guardrail.
- No Laravel install, product/application code, migrations, UI template seeding, agent definitions, Graphify work, Docker changes, VPS deployment, or P1 work. P0-05 itself added no P0-06+ work; the separate P0-06/P0-07 follow-up delivered only independent `tools/zn_shift.*` tooling and local fixture verification, with both rows still pending. P0-05 acceptance is not implied and would require complete required evidence plus independent review.
- D6, D7 Graphify, UI-BASE-01, and VPS/host/second-device gates remain open as recorded in [gaps and missing items](../00-governance/gaps-and-missing-items.md) and [delivery gates](../06-operations/delivery-gates-and-evidence.md); the earlier private-before-P4 transition is superseded by ADR-0003.
- **Follow-up (later on 2026-12-18):** after explicit owner confirmation (`starqom`), Phase A classic branch protection was applied to `main` via `tools/main_protection.py --apply --confirm-owner starqom`: force pushes/deletions blocked, administrators enforced, linear history required; no PR review/status check, push-actor restriction, ruleset, lease enforcement, member, or visibility change. Follow-up GET verification passed and the read-only probe at `2026-12-18T18:53:11Z` reported `main_protected=yes protection_detail=present`. P0-05 remains pending; the historical read-only snapshot above is retained at its original timestamp.

## Four-line status (P0-05)

- **Result:** Independent P0-05 policy and local writer-lease components delivered; Phase A `main` protection applied after owner confirmation; P0-05 remains `pending` (counts at delivery 118/4/114; current counts live only in `plan-status.json` after later acceptances), public-now/refined-only guardrail preserved (ADR-0003 supersedes private-before-P4).
- **Evidence:** [Access policy](../00-governance/repository-access-policy.md), [writer-lease workflow](../06-operations/writer-lease-workflow.md), `tools/zn_lease.*`, `tools/verify_p0_05.*` (local PASS transcript above), `tools/main_protection.py` apply/verify output, and read-only `tools/probe_github_access.py` snapshots (`2026-12-18T18:26:02Z` pre-change, `2026-12-18T18:53:11Z` post-Phase A).
- **Blocker:** Real second-member/device viewer test and unauthorized-push rejection evidence are unavailable; four developer seats/MFA are not provisioned; Phase A does not block normal pushes by a write-authorized member or enforce the lease, and no org/PR/status-check/restricted-pusher gate exists.
- **Next step:** Complete owner-approved Phase B protection/onboarding with a real second member/device, capture real viewer/unauthorized-push rejection evidence, re-check capabilities after any visibility/plan change, and obtain independent review before marking P0-05 accepted. A draft sequence is recorded in the [Phase B protection and CI plan](../06-operations/engineering-workflow.md#consolidated-phase-b-protection-and-ci-plan); it applies no setting.
