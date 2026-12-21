# P0-17 Execution Report — Upstream shadcn-admin Provenance Verification

## Status

**Accepted 2026-12-19 — independent review PASS on the formal P0-17 evidence; the receipt is recorded in [`plan-status.json`](plan-status.json).** P0-17 verifies the upstream source identity and license only. No template source was copied into this repository, no `web/` directory was seeded, and no install/build/UI work was performed. Seeding remains a P1 action.

| Field | Value |
|---|---|
| Plan row | `P0-17` (`zn-frontend`) — verify the original `satnaing/shadcn-admin` source at the approved commit and license; no product seed until P1 |
| Required evidence | Upstream Git tree and IDs and valid license; witness snapshot, not an imitation UI |
| Plan generation | `laravel-docker-vps-01` (`zeenet-plan-v5`) |
| Synced baseline before work | `main` at `b9892b4195adf3ad8ad4ce7a36b24524ff415190` (`origin/main` equal; clean worktree) |
| Fixed implementation revision | `40eb10b9d67d251d7e3a5bbb69dc538c76c5bb8c` (`Add P0-11 immutable release pipeline and P0-17 template provenance tooling`) |
| Report date | 2026-12-19 (+03:30) |
| Plan counts when report written | `118` total / `5` accepted / `113` pending at evidence capture; current counts live only in `plan-status.json` after later acceptances |
| Repository visibility | **Public** by owner decision; refined public-safe material only; ADR-0003 later superseded the earlier private-before-P4 deadline (public across phases) |
| Scope | Read-only provenance inspection of the pinned upstream commit from an approved local Git mirror and an ignored local witness snapshot; no copy/seed/install/build/UI work |

**Implementation entry points:** [`tools/zn_template.py`](../../tools/zn_template.py), [`tools/verify_p0_17.py`](../../tools/verify_p0_17.py), and [`tools/verify_p0_17.sh`](../../tools/verify_p0_17.sh).

## Pinned upstream identity

| Field | Verified value |
|---|---|
| Repository | `satnaing/shadcn-admin` |
| Version / package | `2.2.1` (`package.json` name `shadcn-admin`, `private: false`, `type: module`) |
| Commit | `0217f8cb73af66f3cbf4141d5e0d00e1c5c30434` |
| Commit subject | `bump: version 2.2.0 → 2.2.1` |
| Commit author / committer | `satnaing` / `satnaing` |
| Tree | `c8e5f576543190e4f69d85ea27e2cfbc0935d1eb` |
| Parent commit | `3e7d44e8ca0eaaa2f38719698d6c01e08601f50a` |
| Tree entries | `247` files |
| License | `MIT`; `LICENSE` blob `63b1aedf88a65b5e99de5b9d61fe87eb8422dcb0`; MIT header and permission text verified |
| `package.json` blob | `f59aad354a9cbd08a01c6abab592e292c7e6e8e4` |
| `pnpm-lock.yaml` blob | `d36237c3a6984aaf728aa946e38b656608dbe704`; lockfile version `9.0` |
| Dependencies / devDependencies | `43` runtime / `21` development entries in `package.json` |
| Required root paths | `LICENSE`, `index.html`, `package.json`, `pnpm-lock.yaml`, `vite.config.ts`, `.env.example`, `.gitignore`, `README.md`, `public/`, `src/` all present with expected object types |
| Secret-file check | `.env` absent; `.env.example` present |
| Install lifecycle scripts | None (`scripts`: `build`, `dev`, `format`, `format:check`, `knip`, `lint`, `preview`) |
| Banned lock versions found | `vite@7.1.11`, `axios@1.12.2` present in the upstream `pnpm-lock.yaml`; `vite@7.3.7` absent |
| Install status | `blocked_before_P1_install_until_banned_versions_are_reviewed_and_replaced` |
| Write/seed side effects | `source_writes: none`, `seed_performed: false`, `web_dir_touched: false` |

The upstream source was read from an approved local Git mirror outside this repository. The mirror is read-only for this work: no checkout, copy, install, build, or write was performed against it. The approved mirror is a shallow single-commit bare snapshot: the parent object is not present, so the parent ID is verified from the pinned commit object itself, and provenance beyond the approved mirror is not independently re-established. The pinned commit's banned dependency versions are recorded as a **P1 install/dependency-review blocker**, not a P0 provenance failure; P1 must replace/review them before install.

## Inspector and witness snapshot

`tools/zn_template.py inspect --repo <approved-mirror> --commit 0217f8cb73af66f3cbf4141d5e0d00e1c5c30434 [--json]` reads local Git objects only and fails closed on any mismatch. It verifies commit ID, tree ID, parent, author/committer identity, subject, required root paths, exact regular-blob IDs for `LICENSE`/`package.json`/`pnpm-lock.yaml`, exact file count, MIT license text, package name/version/metadata, lockfile version, absence of `.env`, and absence of install lifecycle scripts. It never checks out, installs, copies, or seeds the template; it does not create `web/` or `.zeenet/template/base.json`.

The witness snapshot is written only to the Git-ignored path `.zeenet/local/template/witness.json` (ignored via `.zeenet/local/`); it records `witness_schema: zeenet-template-witness-v1`, method `read_only_local_git_objects`, and an embedded inspection `schema: zeenet-template-inspect-v1`. At evidence capture it had `witness_generated_at: 2026-12-18T22:02:07Z` and file sha256 `f1bcf407d38fb46c4bfbaa463c3cff0f36d0df634ab570952b7e5d667902d3c3`. Re-running the verifier refreshes `witness_generated_at` and therefore the local file digest; the pinned Git facts above are deterministic and unchanged.

## Deterministic verification

Command:

```text
py -3 -X utf8 -B tools/verify_p0_17.py --mirror <approved-local-mirror> --witness-out .zeenet/local/template/witness.json
```

Observed transcript (exit `0`):

```text
negative_mismatch_blocked=PASS exit=2 write_scope=read_only
negative_malformed_commit_blocked=PASS exit=2
upstream_inspect=PASS commit=0217f8cb73af66f3cbf4141d5e0d00e1c5c30434 tree=c8e5f576543190e4f69d85ea27e2cfbc0935d1eb files=247 license=MIT blobs=verified
witness_snapshot=PASS path=.zeenet/local/template/witness.json sha256=f1bcf407d38fb46c4bfbaa463c3cff0f36d0df634ab570952b7e5d667902d3c3 seed_performed=no source_writes=none
P0-17 deterministic verification: PASS scope=read_only_local_git_objects seed_performed=no source_writes=none
```

What each check proves:

| Check | Meaning |
|---|---|
| `negative_mismatch_blocked` | A synthetic repository whose commit does not match the approved pin fails closed with exit `2` and the inspected repository's tree, HEAD, and worktree remain byte-for-byte/Git unchanged |
| `negative_malformed_commit_blocked` | A malformed commit ID is rejected with exit `2` |
| `upstream_inspect` | The approved mirror contains the exact pinned commit/tree/parent/author/subject/blobs, `247` files, MIT `LICENSE`, and expected package/lock metadata; banned versions are reported rather than hidden |
| `witness_snapshot` | The ignored witness exists under `.zeenet/local/template/`, is readable JSON with `seed_performed: false`/`source_writes: none`/`web_dir_touched: false`, and its path is Git-ignored |
| `web/` and base-receipt guard | The harness aborts if `web/` or `.zeenet/template/base.json` exists during P0-17; both remained absent |

## P0-17 verification checklist

| Requirement | Result | Evidence |
|---|---|---|
| Authentic upstream commit/tree/parent/identity | **Verified read-only** | Commit `0217f8cb...`, tree `c8e5f576...`, parent `3e7d44e8...`, author/committer `satnaing`; object IDs in witness/transcript |
| Valid license | **Verified** | `LICENSE` blob `63b1aed...`, MIT license text verified |
| Structure and metadata | **Verified** | `247` files; required root paths/types; `package.json` blob, version `2.2.1`; `pnpm-lock.yaml` blob, lock version `9.0` |
| Dependency review inputs | **Recorded with blocker** | `43` dependencies / `21` devDependencies; no install lifecycle scripts; banned `vite@7.1.11` and `axios@1.12.2` present in lock and flagged for P1 review/replacement |
| Witness snapshot, not an imitation UI | **Verified** | Ignored `zeenet-template-witness-v1` snapshot; no template source copied; no UI shell/imitation created |
| No seeding before P1 | **Verified** | `web/` absent; `.zeenet/template/base.json` absent; `seed_performed: false`; `source_writes: none`; inspector has no seed/write command |
| Public-safe, no source copy in Git | **Verified** | Templates/source remain in the approved mirror only; public report contains metadata/IDs, not source code |
| Independent review and acceptance | **Accepted** | Independent reviewer PASS on 2026-12-19; receipt recorded in [`plan-status.json`](plan-status.json); author did not approve own work |

## Explicitly not done and non-claims

- No `web/` seeding, template copy, package install, build, dev server, screenshot, UI change, or P1 work; P1 seeding still requires a separate base receipt, dependency review replacing banned versions, and independent approval.
- No inspection of any unapproved or newer version as a substitute; the verified source is only the pinned commit/tree/license metadata from the approved mirror.
- No claim that the upstream dependency tree is installable/safe as-is: banned `vite@7.1.11` and `axios@1.12.2` are present and block P1 install until reviewed and replaced.
- No claim of full application security audit, license compatibility review beyond the MIT `LICENSE` verification, real-device/browser evidence, or UI acceptance.
- No change to P0-01/P0-03/P0-04 acceptance evidence, `web/`, agents, product code, or P1 scope; only current-count/status wording in those reports was updated.

## Independent review and acceptance evidence

- **Current status:** **Accepted** 2026-12-19 after independent review PASS. The receipt is recorded in [`plan-status.json`](plan-status.json).
- **Review record:** A fresh, read-only reviewer who did not author the work reviewed `HEAD` `6a5ade304e7263f15180f53af94c0fd5bbfe7cb2` against the fixed implementation revision `40eb10b9d67d251d7e3a5bbb69dc538c76c5bb8c`. The reviewer independently verified the pinned commit/tree/parent/author identity, `247` files, MIT license and exact blobs, package/lock metadata, dependency counts, banned versions, and absence of `.env`/install lifecycle scripts; re-ran the verifier (all PASS); confirmed the canonical witness sha256 `f1bcf407d38fb46c4bfbaa463c3cff0f36d0df634ab570952b7e5d667902d3c3` and its ignored status; confirmed `web/` and `.zeenet/template/base.json` are absent, no template source was copied, and the approved mirror remained read-only. The reviewer created only a temporary ignored witness and removed it; the canonical witness was unchanged.
- **Non-blocking review observations recorded:** (1) the approved mirror is a shallow single-commit snapshot, so provenance beyond the approved mirror is not re-established (now stated above); (2) the report wording about P0-01/P0-03/P0-04 evidence was clarified above; (3) `tools/verify_p0_17.sh` advertises Python 3.8+ while the verifier uses `Path.is_relative_to` (Python 3.9+), with no impact on the Python 3.14.4 evidence; (4) the inspector's `.env` guard checks only the root tree while an independent full-tree scan found no `.env` anywhere (future hardening); (5) `--witness-out` accepts arbitrary paths and writes before checking Git-ignore status, while the default/canonical path is ignored (future hardening); (6) the report's witness "schema" wording was clarified above. None blocks acceptance.
- **Acceptance scope:** read-only provenance verification only; seeding, dependency install/replacement, UI work, and P1 remain unauthorized.
