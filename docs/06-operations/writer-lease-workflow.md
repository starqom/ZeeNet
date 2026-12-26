# Writer Lease and Shared Agent Workflow (P0-05)

## Scope

This is the operational runbook and shared agent protocol for the single-writer lease defined in the [repository access policy](../00-governance/repository-access-policy.md). It is one agent-agnostic mechanism for OpenCode, Claude Code, Codex, and a normal shell: the same repository-local command, the same remote lease, the same exit codes. No agent-specific plugin, definition, or duplicate implementation is required.

**Status:** tooling and local deterministic verification are delivered as P0-05 candidate evidence. The lease is a cooperative client-side control; owner-confirmed Phase A classic branch protection now blocks force-push/deletion, enforces admins, and requires linear history on `main`, but there is no PR/status check, push-actor restriction, or server-side lease enforcement and no real second-member viewer/unauthorized-push evidence, so P0-05 remains `pending`. Second-device testing and Phase B server-side controls are suspended/deferred by the owner's 2026-12-19 sequencing decision ([ADR-0002](../02-architecture/adr-0002-local-docker-development-first.md)) and do not block local development or `P0-LDG-01`. See the [P0-05 execution report](../07-plan/p0-05-execution-report.md) and the [access policy](../00-governance/repository-access-policy.md).

## Files and storage

| Path | Purpose |
|---|---|
| `tools/zn_lease.sh` | Shared Bash wrapper (Python 3.8+ discovery) used by any shell or agent |
| `tools/zn_lease.py` | Standard-library lease CLI; atomic Git ref compare-and-swap, session binding, expiry, recovery, guard |
| `tools/verify_p0_05.sh`, `tools/verify_p0_05.py` | Deterministic local verification against a temporary bare remote; no GitHub or Docker access |
| `tools/probe_github_access.py` | Read-only `gh api` capability/state probe; never mutates the remote |
| `zeenet/lease` branch (`lease.json`) | Shared, **public-safe** lease record; one commit per acquire/renew/release/recover |
| `.zeenet/local/lease/` | Ignored per-clone local state (`device.json`, `session.json`); never commit or copy between devices |

Lease records use schema field `schema` (`zeenet-lease-v1`) and contain exactly: `schema`, `lease_id`, `session_id`, `owner`, `device_id`, `branch` (`main`), `base_sha`, `state` (`active`/`released`), `acquired_at`, `heartbeat_at`, `expires_at`, `ttl_seconds`, `released_at`, and `recovery` (`null` or matching mode/reason/previous lease/owner/expiry). Commit payloads are LF-only UTF-8 without BOM, ASCII JSON with a trailing newline, and the lease tree contains only `lease.json` as a regular 100644 blob. Owner handles use `[A-Za-z0-9][A-Za-z0-9_.-]{0,38}` (GitHub-login-style; no personal data). Use public-safe normalized recovery reasons only. `lease.json` never contains secrets, personal email addresses, personal paths, or private data; lease commit metadata uses the fixed non-personal placeholder identity `ZeeNet Lease <lease@zeenet.invalid>`.

On Windows, run the wrapper from Git Bash (same as the other repo scripts). If Bash is unavailable, invoke the same Python CLI directly, for example `py -3 -X utf8 -B tools/zn_lease.py` with identical arguments; this is the same implementation, not an alternate protocol.

Related independent P0-06/P0-07 team shift tooling (`tools/zn_shift.py`/`zn_shift.sh` and `tools/verify_p0_06_07.*`; `stop` preserves unpublished files, `end-shift` refuses unsafe states and delegates clean lease release to `zn_lease.py`, and `recover` handles expired local locks without touching files or the writer lease) and the owner-confirmed Phase A protection helper (`tools/main_protection.py`) are documented in [delivery gates and evidence](delivery-gates-and-evidence.md). The shift tooling's short-lived local operation lock is separate from, and does not replace or duplicate, the central writer lease. A separate draft [Phase B protection and CI plan](engineering-workflow.md#consolidated-phase-b-protection-and-ci-plan) records proposed server-side controls and CI checks; it applies no setting. Both Phase B and second-device testing are deferred; local lease/shift checks remain candidate evidence for `P0-LDG-01`, not row acceptance.

## Commands

Global options (`--repo`, `--remote`, `--state-dir`) precede the subcommand; command options follow it. `--repo` defaults to the current Git work tree, `--remote` defaults to `origin`. Add `--json` on any subcommand for machine-readable output.

| Step | Command | Effect |
|---|---|---|
| Inspect | `./tools/zn_lease.sh status` | Read-only: shows `origin/main`, lease branch holder/status (`none`/`active`/`expired`/`released`), expiry, base SHA |
| Start shift | `./tools/zn_lease.sh acquire --owner <github-handle> --ttl 900` | Creates/replaces only if no active lease; base becomes current `origin/main`; writes local session |
| Renew / checkpoint | `./tools/zn_lease.sh renew --ttl 900` | Holder only; extends expiry. Add `--base-sha <current-origin-main>` after syncing to a moved `main` |
| Pre-publish gate | `./tools/zn_lease.sh guard` | Holder only; exits nonzero unless active, non-expired, and lease base equals live `origin/main` |
| Publish | Normal fast-forward push **after** guard passes | Push is not deployment; never force-push |
| End shift | `./tools/zn_lease.sh release` | Holder only; marks lease released and clears local session |
| Recover expired | `./tools/zn_lease.sh recover --owner <github-handle> --reason "<public-safe reason>"` | Takes over an expired lease with explicit reason; writes new local session |
| Break-glass | `./tools/zn_lease.sh recover --owner <github-handle> --reason "<public-safe reason>" --force` | Owner/governance only; breaks an unexpired active lease; records `forced-active` |

An expired lease can also be taken over with `acquire`; that path automatically records `recovery.mode=expired` with reason `lease-expired`. `acquire` against an active lease exits conflict even when the same owner handle is used from another clone/device.

## Exit codes

| Code | Meaning | Required action |
|---:|---|---|
| 0 | Success | Continue; verify stdout (`key=value` or JSON) |
| 2 | Error, invalid input, corrupt/unreadable remote lease, or malformed local device/session state | Stop; fix input or escalate corruption; never overwrite the lease branch manually |
| 3 | No remote lease exists when a valid local session is present for `renew`/`guard`/`release`, or for `recover` | `status` reports `none` with exit 0; use `acquire` if starting fresh |
| 4 | Conflict: active lease held by someone else, or lost acquisition race | Do not retry in a loop; remain view-only or wait for release/expiry |
| 5 | Lease expired | Old holder stops and may not publish/renew; a new writer may acquire/recover |
| 6 | Stale base: requested checkpoint or live `origin/main` differs from lease base | Stop publication, sync/review, then renew with explicit `--base-sha` if the new base is legitimate |
| 7 | Not the current holder from this working copy: no local session, session/holder does not match the current remote lease, or `renew`/`guard` on a released lease | Do not bypass; use normal handoff or recorded recovery. `release` by the matching holder on an already released lease retries safely and returns 0 with `already_released=yes` |

## Shift procedure (writer)

1. **Sync and inspect:** `git fetch origin`, confirm `main` is clean and fast-forwarded to `origin/main`; run `./tools/zn_lease.sh status`. If an active lease exists, stay view-only.
2. **Acquire:** run `acquire --owner <handle> --ttl 900` (or chosen bounded TTL). Record the returned `lease_id`, `base_sha`, and `expires_at`. Other developers are now viewers.
3. **Work and renew:** before TTL expiry (about half-TTL is a safe cadence), run `renew`; keep local validation/testing running before any push. Do not let the lease expire while relying on it.
4. **Pre-publish guard:** run `guard`. Exit 0 is required immediately before `git push origin main`. Any nonzero exit stops publication.
5. **Push and checkpoint:** after a successful fast-forward push, `origin/main` advances to your new commit. To publish again in the same shift, run `renew --base-sha <new origin/main>` (and after integrating any external commits, rebase/merge, re-verify, then renew with the new base). A stale `guard` after any movement of `origin/main` is expected and must be resolved by synchronization plus explicit checkpoint.
6. **Finish:** fetch again, confirm `git rev-parse HEAD` equals `git rev-parse origin/main` and `git status --porcelain` is empty, stop any watcher/agent writer, and run `./tools/zn_shift.sh end-shift`. On a clean checkout equal to `origin/main`, it releases the writer lease via `zn_lease.py` and marks the local shift session stopped; it refuses dirty/behind/ahead/diverged checkouts without releasing the lease or session. The `release` command does not itself inspect the worktree, so `end-shift` performs the required safety checks; use `stop` to preserve unpublished files without releasing the lease.
7. **Unexpected stop:** if work cannot finish, either release cleanly when the published tree matches `origin/main`, or leave the lease to expire; never silently force-recover. If a local shift operation lock is left by a crash, wait for expiry and run `./tools/zn_shift.sh recover`; it preserves files and marks the session `unexpected_recovered` without touching the writer lease. State the situation in the handoff note.

## Viewer protocol

Outside the active shift, every other developer is a viewer:

- Allowed: read code/docs, inspect remote state with `status`, review, comment, and prepare local notes outside the shared branch.
- Not allowed: `acquire` while another lease is active, `renew`/`release`/`guard` without the holder's local session, write credentials, or pushing to `main`. A viewer attempting holder commands must receive exit 4 or 7 and stop.
- Handoff: wait for explicit `release` or expiry; if handoff is agreed, the outgoing holder finishes publishing and releases, then the incoming holder acquires on the new `origin/main`.

## Recovery and break-glass

- **Expired lease:** any authorized developer can take it over with `acquire` or `recover --reason "<public-safe reason>"`. Previous lease id/owner/expiry are recorded in `recovery`. The old holder's local session then fails with exit 7.
- **Lost local state while active:** if the holder's `.zeenet/local/lease/` is lost, holder-only commands fail (exit 7). Do not copy or forge session files; wait for expiry/recover or use owner/governance break-glass.
- **Break-glass:** only the owner/governance may use `recover ... --force` on an unexpired active lease, after attempting normal contact/handoff. Use a short public-safe reason, record the incident in the shift/evidence note, and have the previous holder stop. Reasons containing any control/format characters (including C0/C1, tab/newline, DEL, and bidi overrides) or empty/whitespace-only values are rejected; ordinary surrounding/extra spaces are normalized.
- **Lease branch is public:** never include sensitive details in recovery reasons or commit messages. Test local state is written atomically with owner-only file permissions where supported; it remains cooperative local state, not a secret.

## Shared agent contract (OpenCode, Claude Code, Codex)

All agents follow the same shell-level contract through `tools/zn_lease.sh` (or the identical Python CLI). No agent is trusted to enforce the policy on its own.

| Agent environment | How it invokes the shared mechanism | Evidence status in this repository |
|---|---|---|
| OpenCode | Shell tool calls `./tools/zn_lease.sh <command>` from the repo root | OpenCode `v2.5.1` was available in environment validation; the wrapper/CLI and local verification were executed here through Git Bash |
| Claude Code | Same shell command and protocol | CLI not found on `PATH` in this environment; protocol compatibility only, execution not claimed |
| Codex | Same shell command and protocol | CLI not found on `PATH` in this environment; protocol compatibility only, execution not claimed |
| Plain shell / owner tooling | Same command | Executed via Git Bash and Python 3.14.4 |

Agent rules:

1. Read the access policy and this workflow before acting as a writer. A session without shell access or Python 3.8+ cannot act as a writer.
2. At most one active lease. An agent that receives exit 4, 5, 6, or 7 stops the publication flow; it must not retry in a loop, edit the lease branch manually, bypass the guard, or force-push.
3. Run `guard` immediately before any push to `main` and only push after exit 0. After a push, checkpoint the lease base before another guarded push.
4. Use the developer's own GitHub authentication (credential helper/keychain). Never print, store, or reuse tokens in agent prompts, logs, or files; never commit `.zeenet/local/`.
5. Never change repository visibility, collaborators, branch protection, rulesets, Actions, or remote URLs unless the owner has given a specific authorized task; the default probe is read-only.
6. Output lines (`key=value`) and `--json` objects are the machine interface. Agent prose summaries never substitute for command exit codes or recorded evidence.
7. This mechanism adds no custom agent definitions, role installations, or per-agent state; the broader `start/sync/brief/whoami/check/finish` tooling remains separate pending work (G-12).

## Local verification and limits

Run from the repository root (Git Bash on Windows):

```bash
./tools/verify_p0_05.sh
```

The script creates a temporary bare remote and clones under the OS temp directory, then removes them including read-only Git object files. It verifies local-state ignore rules, acquisition/schema/public-safety, second-session and viewer denials, renewal, stale-base blocking and explicit checkpointing, release plus simulated crash-retry, real TTL expiry blocking, expired takeover metadata, forced break-glass with lockout of the previous holder, concurrent acquisition (one winner, one conflict), strict fail-closed corrupt-lease handling (incomplete, CRLF, duplicate-key, and tampered-expiry payloads), and the shared Bash wrapper. It never contacts GitHub or modifies the real remote.

Read-only GitHub capability snapshot (requires an authenticated `gh` with admin access; explicit GET requests only):

```bash
python3 tools/probe_github_access.py
# Windows PowerShell: py -3 -X utf8 -B tools/probe_github_access.py
```

`--repo owner/name` defaults to `starqom/ZeeNet`; add `--json` for the machine-readable snapshot. The probe performs GET requests only and prints no emails or tokens.

**Limits:** the lease relies on cooperative agents and writers calling the CLI. A write-authorized actor can still use raw Git to push normally or rewrite `main` or `zeenet/lease` if GitHub settings allow it. Local session/device binding is not cryptographic authentication. Phase A classic protection applied on 2026-12-18 now blocks force pushes and deletion on `main`, enforces administrators for those rules, and requires linear history; it does not block a write-authorized actor's normal fast-forward push, validate the lease, or restrict pushers. Guaranteed unauthorized-push rejection and true view-only enforcement require Phase B GitHub server-side configuration (required PR review/status check with lease validation and/or eligible organization/restricted pushers) plus a real second-member/device verification. A draft [Phase B protection and CI plan](engineering-workflow.md#consolidated-phase-b-protection-and-ci-plan) records the proposed controls and evidence sequence; no Phase B setting is applied. The P0-05 row remains pending until that evidence exists and passes independent review; under the owner 2026-12-19 sequencing decision, that evidence is deferred until the next developer joins and does not block local development or `P0-LDG-01`.
