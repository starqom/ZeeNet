# P0-11 Execution Report — Immutable Runtime-Image Release Pipeline

## Status

**Accepted 2026-12-19 — independent review PASS on the formal P0-11 evidence; the receipt is recorded in [`plan-status.json`](plan-status.json).** P0-11 covers the local release pipeline and local immutable image only. It does not publish to a registry, deploy to a VPS, create CI workflows, automate code synchronization, or start Laravel/product/P1 work.

| Field | Value |
|---|---|
| Plan row | `P0-11` (`zn-devops`) — pipeline building immutable images from a fixed revision and locks; separate code sync from release stage |
| Required evidence | Build, lint, scan, lock, and manifest tests; no development tools or incomplete builds sent to runtime |
| Plan generation | `laravel-docker-vps-01` (`zeenet-plan-v5`) |
| Synced baseline before work | `main` at `b9892b4195adf3ad8ad4ce7a36b24524ff415190` (`origin/main` equal; clean worktree) |
| Fixed implementation revision | `40eb10b9d67d251d7e3a5bbb69dc538c76c5bb8c` (`Add P0-11 immutable release pipeline and P0-17 template provenance tooling`) |
| Report date | 2026-12-19 (+03:30) |
| Plan counts when report written | `118` total / `5` accepted / `113` pending at evidence capture; current counts live only in `plan-status.json` after later acceptances |
| Repository visibility | **Public** by owner decision; refined public-safe material only; ADR-0003 later superseded the earlier private-before-P4 deadline (public across phases) |
| Scope | Local immutable-image release pipeline, hardened single runtime Dockerfile, lock file, deterministic local fixtures, and one local release manifest; no registry/VPS/CI/Git mutation, no product code |

**Implementation entry points:** [`infra/php/Dockerfile`](../../infra/php/Dockerfile), [`release/runtime.lock.json`](../../release/runtime.lock.json), [`tools/zn_release.py`](../../tools/zn_release.py), [`tools/zn_release.sh`](../../tools/zn_release.sh), [`tools/verify_p0_11.py`](../../tools/verify_p0_11.py), and [`tools/verify_p0_11.sh`](../../tools/verify_p0_11.sh).

## Runtime image hardening

`infra/php/Dockerfile` remains the single runtime Dockerfile for the derived PHP-FPM image and is still compatible with the P0-04 Compose baseline (the P0-04 `app` service tag `zeenet/php-fpm:8.5.14-p0.4`, the digest-pinned base, and the `redis-6.3.0` PECL pin asserted by `infra/verify.sh` are unchanged). P0-04's accepted image/manifest evidence was not overwritten.

| Change | Verified effect |
|---|---|
| Digest-pinned single `FROM` | `php:8.5.14-fpm-alpine@sha256:4507451ecf88b13d3b00819654ed6e76e296253f618a8d84404761dcf8385a63` remains the only base image |
| Build dependencies | Builds `pdo_pgsql` and PECL `redis-6.3.0` using a virtual `.build-deps` set (`$PHPIZE_DEPS` plus `libpq-dev`), then removes `.build-deps` and package caches |
| Runtime tools removed | Removes PEAR/PECL/`phpize`/`php-config`/`docker-php-ext-*` helpers, PHP headers, PEAR libraries/state, and `/sbin/apk`, `/lib/apk`, `/etc/apk`, `/usr/share/apk`; asserts `apk` is not on `PATH` |
| Locked copies only | Copies only `conf/zz-zn.ini`, `conf/zz-zn-fpm.conf`, and `healthcheck.php` (to `/usr/local/bin/zn-healthcheck.php`) from the locked `infra/php` context |
| Resulting runtime image | `38.43 MiB` (`40,301,827` bytes) against the locked `192 MiB` (`201,326,592` bytes) budget; scan reports zero forbidden commands, paths, environment secrets, or secret files |

## Release lock

`release/runtime.lock.json` (`schema: zeenet-release-lock-v1`) pins:

| Field | Value |
|---|---|
| Image repository / version | `zeenet/php-fpm` / `8.5.14-p0.11` |
| PHP version / base image | `8.5.14` / `php:8.5.14-fpm-alpine@sha256:4507451ecf88b13d3b00819654ed6e76e296253f618a8d84404761dcf8385a63` |
| PECL extension | `redis-6.3.0` (must equal the single PECL install in the Dockerfile) |
| Required extensions / forbidden extensions | `PDO`, `pdo_pgsql`, `redis` / `xdebug`, `pcov` |
| Locked context inputs | `Dockerfile`, `conf/zz-zn-fpm.conf`, `conf/zz-zn.ini`, `healthcheck.php` under `infra/php` with SHA-256 hashes read from the fixed Git revision |
| Healthcheck path | `/usr/local/bin/zn-healthcheck.php` |
| Runtime scan policy | 18 forbidden commands, 12 forbidden paths, secret-file search in application directories, maximum image size `201,326,592` bytes |

Lock hash at `40eb10b9d67d251d7e3a5bbb69dc538c76c5bb8c`: `690350148ffd3b8fdd2abb5d802955de26f10036a46e4ee0939ff0427861dbf5` (`sha256` of the committed `release/runtime.lock.json` blob).

## Pipeline stages and fail-closed behavior

`tools/zn_release.py` (standard library + local Git/Docker CLI) supports `inspect`, `release`, and `verify-manifest`; [`tools/zn_release.sh`](../../tools/zn_release.sh) is the shared Bash wrapper.

1. **Source separation (`inspect` / `release` input):** reads files and lock bytes only from Git objects at the supplied full 40-hex revision; requires the revision to be `HEAD` and the worktree to be clean (no staged, modified, or non-ignored untracked files; the intentionally ignored `.zeenet/local/` release state is allowed). The tool never fetches, commits, pushes, merges, resets, or edits tracked files. Code sync/publication stays an external step.
2. **Lock gate:** strict JSON parsing, exact schema/key sets, digest-pinned base image, PECL/extension/healthcheck/path validation, and SHA-256 comparison of every locked context input against the fixed revision blobs.
3. **Lint gate:** Dockerfile instruction allowlist; exactly one `FROM` equal to the locked digest; no remote/pipe `RUN`; PECL installs must equal `redis-6.3.0`; `COPY` sources must be locked context inputs without wildcards/`--from`; destination must be safe and must include the locked healthcheck path; no secret assignments; the release tool itself must compile at the fixed revision.
4. **Build gate:** builds under a temporary tag with OCI/release labels (`org.opencontainers.image.revision`, `org.opencontainers.image.version`, `zeenet.release.base.digest`, `zeenet.release.build_version`, `zeenet.release.lock.sha256`), verifies the base image ID and labels, and verifies local image identity.
5. **Scan gate:** runs the built image non-root (`65534:65534`), network `none`, read-only root filesystem; rejects any of the 18 forbidden dev/build commands, 12 forbidden paths, `.env`/`*.pem`/`*.key`/`id_rsa` secret files, environment secret-like values, or image size over budget.
6. **Health gate:** verifies `PHP 8.5.14`, required extensions loaded, forbidden extensions absent, PHP/FPM config validity, PHP-FPM listening, and that the healthcheck exits non-zero with an `unhealthy:` category when services are absent (fail-closed).
7. **Manifest gate:** writes `manifest.json` atomically under ignored `.zeenet/local/release/<revision>/manifest.json`; tags the image with the revision-scoped tag `zeenet/php-fpm:8.5.14-p0.11-<revision12>` only after all gates pass; refuses to overwrite a conflicting existing tag; cleans up temporary tags/images/partial manifests on any failure and re-checks clean HEAD/worktree after health.

The local image ID is recorded as the local digest; `registry_digest` is `null`, `registry_published` is `false`, and `vps_deployed` is `false`. The pipeline does not claim a registry digest, registry push, CI run, or VPS deployment.

## Actual release run on the fixed revision

Command (run from the clean checkout at `40eb10b9d67d251d7e3a5bbb69dc538c76c5bb8c`; Windows Python shown, POSIX `python3`/wrapper equivalent):

```text
py -3 -X utf8 -B tools/zn_release.py release --repo . --revision 40eb10b9d67d251d7e3a5bbb69dc538c76c5bb8c
py -3 -X utf8 -B tools/zn_release.py verify-manifest --repo . --revision 40eb10b9d67d251d7e3a5bbb69dc538c76c5bb8c
```

Observed output (exit `0`):

```text
release=PASS
status=complete
revision=40eb10b9d67d251d7e3a5bbb69dc538c76c5bb8c
reference=zeenet/php-fpm:8.5.14-p0.11-40eb10b9d67d
image_id=sha256:351aac8681888d01729e14180a1fb3057ddbea275cfba0ac21265c9225ce0c77
base_image_id=sha256:4507451ecf88b13d3b00819654ed6e76e296253f618a8d84404761dcf8385a63
base_pulled=no
lock_sha256=690350148ffd3b8fdd2abb5d802955de26f10036a46e4ee0939ff0427861dbf5
os=linux
architecture=amd64
size_bytes=40301827
size_mb=38.43
gates=lock:PASS,lint:PASS,build:PASS,scan:PASS,health:PASS,manifest:PASS
manifest=.zeenet/local/release/40eb10b9d67d251d7e3a5bbb69dc538c76c5bb8c/manifest.json
manifest_action=written
manifest_sha256=ff1e30a651ef1ce77c2024faa6f00e132c17512768751e9d7169baca824289f9
registry_push=no
vps_deploy=no
git_mutation=no
```

`verify-manifest` re-read the manifest and fixed-revision lock and reported `manifest_verify=PASS` with the same sha256, revision, reference, image ID, and gate line.

Recorded manifest facts (`schema: zeenet-release-manifest-v1`, `generated_at: 2026-12-18T22:04:00Z`, ignored local file):

| Field | Value |
|---|---|
| Result / status | `PASS` / `complete` |
| Fixed revision | `40eb10b9d67d251d7e3a5bbb69dc538c76c5bb8c` |
| Image reference / local image ID | `zeenet/php-fpm:8.5.14-p0.11-40eb10b9d67d` / `sha256:351aac8681888d01729e14180a1fb3057ddbea275cfba0ac21265c9225ce0c77` |
| Base image | `php:8.5.14-fpm-alpine@sha256:4507451ecf88b13d3b00819654ed6e76e296253f618a8d84404761dcf8385a63` (`base_pulled: false`) |
| Lock | `release/runtime.lock.json`, `sha256:690350148ffd3b8fdd2abb5d802955de26f10036a46e4ee0939ff0427861dbf5` |
| Image labels | `org.opencontainers.image.revision=40eb10b9d67d251d7e3a5bbb69dc538c76c5bb8c`, `org.opencontainers.image.version=8.5.14-p0.11`, `zeenet.release.build_version=8.5.14-p0.11`, `zeenet.release.base.digest=sha256:4507451ecf88b13d3b00819654ed6e76e296253f618a8d84404761dcf8385a63`, `zeenet.release.lock.sha256=690350148ffd3b8fdd2abb5d802955de26f10036a46e4ee0939ff0427861dbf5` |
| Size / platform | `40,301,827` bytes (`38.43 MiB`), `linux/amd64`; Docker server `29.6.1` |
| Gates | `lock`, `lint`, `build`, `scan`, `health`, `manifest` all `PASS` |
| Source separation | `code_sync: separate`, `snapshot: git_objects_at_fixed_revision`, `clean_worktree: true`, `git_fetch/git_commit/git_push/git_worktree_mutations: false` |
| Publication flags | `registry_digest: null`, `registry_published: false`, `vps_deployed: false`; mutations only `docker_local` |

The manifest and derived image are local, ignored runtime state; they are not committed and are not registry/VPS evidence.

## Deterministic local verification

Command: `py -3 -X utf8 -B tools/verify_p0_11.py` (the shared wrapper was exercised via `bash tools/zn_release.sh inspect ...` on the same fixture; the wrapper mode is committed executable `100755`). The harness uses only temporary local Git fixtures and the local Docker daemon, cleans up fixture images/state, and never mutates the source repository. Each fixture commit embeds its creation timestamp, so the fixture revision and derived image/manifest hashes are per-run values while every gate outcome is deterministic; the transcript below is the recorded implementation-time run:

```text
fixture_setup=PASS revision=1977bfc199a4 files=9
inspect_positive=PASS lock=verified lint=PASS fixed_revision=verified
wrapper_inspect=PASS script=zn_release.sh
fixed_revision_mismatch_blocked=PASS exit=4 gate=source
dirty_worktree_blocked=PASS exit=4 gate=source
lock_tamper_blocked=PASS exit=2 gate=lock
lint_forbidden_instruction_blocked=PASS exit=5 gate=lint
pecl_lock_drift_blocked=PASS exit=5 gate=lint
healthcheck_path_drift_blocked=PASS exit=5 gate=lint
scan_gate_incomplete_blocked=PASS exit=5 gate=scan immutable_tag=absent manifest=absent
health_gate_incomplete_blocked=PASS exit=5 gate=health immutable_tag=absent manifest=absent
build_gate_incomplete_blocked=PASS exit=5 gate=build immutable_tag=absent manifest=absent
immutable_tag_conflict_blocked=PASS exit=4 gate=manifest existing_tag_preserved=yes
positive_release=PASS gates=lock,lint,build,scan,health,manifest revision=1977bfc199a4
immutable_image=PASS reference=zeenet/php-fpm:8.5.14-p0.11-1977bfc199a4 id=sha256:0ff58ef224c4e3306c06a78d7dd5f2cea0d2c6c8f8d4b4920a8f8ca050a8540e size_mb=38.43
runtime_scan=PASS forbidden_commands=0 forbidden_paths=0 secret_files=0
runtime_health=PASS php=8.5.14 extensions=PDO,pdo_pgsql,redis fail_closed=yes
source_separation=PASS git_fetch=no git_commit=no git_push=no worktree_clean=yes
manifest_verify=PASS sha256=d7536f6923668d7eea98d81b62888802b2a8adf86ee1c56371bd90023f5508e4
manifest_tamper_blocked=PASS exit=2 gate=manifest
manifest_revision_mismatch_blocked=PASS exit=2 gate=manifest
missing_manifest_blocked=PASS exit=2 gate=manifest
P0-11 deterministic verification: PASS scope=local_fixture_only git_mutation=no registry_push=no vps_deploy=no
```

What the fixture checks prove:

| Check | Meaning |
|---|---|
| `inspect_positive`, `wrapper_inspect` | Lock hashes, Dockerfile lint, and fixed-revision binding pass through both Python and shared wrapper entry points |
| `fixed_revision_mismatch_blocked`, `dirty_worktree_blocked` | Non-HEAD revision and dirty/untracked worktree are refused before any Docker build (exit 4, gate `source`) |
| `lock_tamper_blocked` | A lock hash that does not match the fixed-revision input blob is refused (exit 2, gate `lock`) |
| `lint_forbidden_instruction_blocked` | A forbidden `ADD` instruction is refused even when the lock hash matches (exit 5, gate `lint`) |
| `pecl_lock_drift_blocked`, `healthcheck_path_drift_blocked` | Lock-to-Dockerfile coupling is enforced for the PECL version and healthcheck installation path (exit 5, gate `lint`) |
| `scan_gate_incomplete_blocked`, `health_gate_incomplete_blocked`, `build_gate_incomplete_blocked` | Failing scan, health, or build gates never create the immutable tag or manifest (exit 5) |
| `immutable_tag_conflict_blocked` | An existing different image under the immutable tag is never overwritten or deleted (exit 4, gate `manifest`) |
| `positive_release` | Complete pipeline creates the immutable tag, manifest, labels, and manifest binding with exit 0 |
| `manifest_verify`, `manifest_tamper_blocked`, `manifest_revision_mismatch_blocked`, `missing_manifest_blocked` | Manifest verifies at its fixed revision; tampered, misbound, or missing manifests are refused (exit 2, gate `manifest`) |

Local fixture results are not registry, CI, or VPS deployment evidence.

## P0-11 verification checklist

| Requirement | Result | Evidence |
|---|---|---|
| Fixed commit and lockfile drive the build | **Verified locally** | Git-object-only input checks; lock hashes and fixed revision in `release/runtime.lock.json` / manifest |
| Standard reproducible pipeline with clear stages | **Verified locally** | `inspect`, `release`, `verify-manifest`; actual release run on `40eb10b9d67d`; deterministic fixture transcript above |
| Immutable revision-scoped image | **Verified locally** | Tag `zeenet/php-fpm:8.5.14-p0.11-40eb10b9d67d`; `org.opencontainers.image.revision`, build-version and lock labels; immutable tag conflict test |
| Digest, manifest, build version | **Verified locally** | Local image ID/digest `sha256:351aac...`, manifest sha256 `ff1e30a6...`, build version `8.5.14-p0.11`; `registry_digest` is `null` by design |
| Build/lint/scan/security/health gates | **Verified locally** | All six gates PASS in actual release; negative fixture tests for build, lint, scan, health |
| Incomplete release blocked | **Verified locally** | Failing build/scan/health gates create no immutable tag or manifest; temp state cleaned |
| No development tools in runtime | **Verified locally** | Dockerfile strips PEAR/PECL/build tools/headers/apk; scan finds 0 forbidden commands/paths |
| Minimal image and request resource budget | **Verified locally** | `38.43 MiB` image vs `192 MiB` lock budget; FPM pool limits remain in locked `zz-zn-fpm.conf`; P0-04 compose limits unchanged |
| Code sync separated from release | **Verified locally** | Tool never runs network/registry/Git mutations; source snapshot from fixed Git objects; manifest records `code_sync: separate`, `git_*: false` |
| No registry push / VPS deployment / CI run claimed | **Verified** | Manifest `registry_published: false`, `vps_deployed: false`; no registry/VPS/CI credentials or workflows used |
| Independent review and acceptance | **Accepted** | Independent reviewer PASS on 2026-12-19; receipt recorded in [`plan-status.json`](plan-status.json); author did not approve own work |
| Commit/push scope | **Scoped** | P0-11/P0-17 tooling, release lock/Dockerfile hardening, and reports only; no product/Laravel/P1 changes |

## Explicitly not done and non-claims

- No container registry push, registry digest, image signing, CI workflow (GitHub Actions), CVE/vulnerability scanner, SBOM, or attestation service; these remain later CI/release work.
- No VPS/staging deployment, TLS/DNS/firewall change, production release, or deploy-rollback evidence (P0-12..P0-16 remain blocked on a real host, G-04).
- No automatic code synchronization inside the release pipeline; the pipeline refuses non-HEAD/dirty worktrees rather than pulling, committing, or pushing. Pushing code is not deployment.
- No claim of bit-for-bit reproducible image builds: the base image is digest-pinned and all context inputs are locked, but Alpine packages and PECL `redis-6.3.0` are fetched during the build as in P0-04, so only the pipeline inputs/gates/manifest binding are deterministic in this local scope.
- No P0-04 accepted evidence overwrite: `zeenet/php-fpm:8.5.14-p0.4`, its image/tag, and its acceptance evidence remain intact; only current-count wording in the P0-04 report was updated. The new local P0-11 image is versioned separately.
- No Laravel/product code, UI, agents, D6/D7 resolution, real data, secrets, or P1 work.

## Independent review and acceptance evidence

- **Current status:** **Accepted** 2026-12-19 after independent review PASS. The receipt is recorded in [`plan-status.json`](plan-status.json).
- **Review record:** A fresh, read-only reviewer who did not author the work reviewed `HEAD` `6a5ade304e7263f15180f53af94c0fd5bbfe7cb2` against the fixed implementation revision `40eb10b9d67d251d7e3a5bbb69dc538c76c5bb8c`. The implementation files were unchanged between those revisions; the reviewer verified the clean worktree, canonical manifest (`ff1e30a651ef1ce77c2024faa6f00e132c17512768751e9d7169baca824289f9`), image ID `sha256:351aac8681888d01729e14180a1fb3057ddbea275cfba0ac21265c9225ce0c77`, lock hash `690350148ffd3b8fdd2abb5d802955de26f10036a46e4ee0939ff0427861dbf5`, P0-04 Dockerfile assertions, all six gates, and the full deterministic fixture harness (all PASS). The reviewer also independently confirmed a mismatched-image manifest fails closed, the runtime healthcheck fails closed without services, no fixture tags remain, and the canonical witness/manifest were not altered.
- **Non-blocking review observations recorded:** (1) the P0-04 report wording was clarified above (its image/tag and acceptance evidence were never changed); (2) the clean-worktree requirement means no non-ignored untracked files, since `.zeenet/local/` is intentionally ignored; (3) `verify-manifest` enforces the critical revision/lock/image/label/gate/source/mutation bindings but does not re-derive every descriptive field such as `os`/`architecture`/`size_mb` (future hardening); (4) the runtime image has no `USER` directive and retains `PHPIZE_DEPS` environment metadata while the binaries themselves are removed (future runtime hardening). None blocks acceptance.
- **Acceptance scope:** local release pipeline and one local non-deployed image only; registry publication, CI execution, VPS deployment, signing/SBOM, and cross-environment reproducibility remain unclaimed.
