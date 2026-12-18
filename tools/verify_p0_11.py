#!/usr/bin/env python3
"""Deterministic local verification for the ZeeNet V5 P0-11 release pipeline.

Exercises the fixed-revision immutable-image pipeline against temporary local
Git fixtures and the real local Docker daemon. It never fetches, commits,
pushes, or mutates the source repository; generated fixture manifests/images
stay in temporary ignored state and are removed after verification. Local
fixture results are not registry/VPS deployment evidence.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "zn_release.py"
WRAPPER = ROOT / "tools" / "zn_release.sh"
PY = [sys.executable, "-X", "utf8", "-B"]
GIT = "git"
BASE_IMAGE = "php:8.5.14-fpm-alpine@sha256:4507451ecf88b13d3b00819654ed6e76e296253f618a8d84404761dcf8385a63"
FORBIDDEN = ["apk", "pecl", "pear", "phpize", "php-config", "gcc", "g++", "make", "autoconf", "composer", "node", "npm"]
FIXTURE_FILES = (
    ".gitattributes",
    ".gitignore",
    "release/runtime.lock.json",
    "tools/zn_release.py",
    "tools/zn_release.sh",
    "infra/php/Dockerfile",
    "infra/php/conf/zz-zn.ini",
    "infra/php/conf/zz-zn-fpm.conf",
    "infra/php/healthcheck.php",
)


def base_env():
    blocked = {
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_COMMON_DIR",
        "GIT_AUTHOR_NAME",
        "GIT_AUTHOR_EMAIL",
        "GIT_COMMITTER_NAME",
        "GIT_COMMITTER_EMAIL",
    }
    env = {key: value for key, value in os.environ.items() if key not in blocked}
    env.update(
        {
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "PYTHONUNBUFFERED": "1",
            "NO_COLOR": "1",
        }
    )
    return env


def run(args, cwd=None, check=True, timeout=300, env_extra=None):
    env = base_env()
    if env_extra:
        env.update(env_extra)
    proc = subprocess.run(
        [str(arg) for arg in args],
        cwd=str(cwd) if cwd else None,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        check=False,
    )
    stdout = proc.stdout.decode("utf-8", "replace")
    stderr = proc.stderr.decode("utf-8", "replace")
    if check and proc.returncode != 0:
        raise AssertionError(
            "command failed (exit %d): %s\nstdout: %s\nstderr: %s"
            % (proc.returncode, " ".join(str(arg) for arg in args), stdout, stderr)
        )
    return proc, stdout, stderr


def git(repo, *args, check=True):
    return run([GIT, "-C", str(repo)] + list(args), check=check)


def git_out(repo, *args):
    return git(repo, *args)[1].strip()


def sha256_file(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def write_json_lf(path: Path, data) -> None:
    path.write_bytes((json.dumps(data, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("utf-8"))


def copy_tree(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(src.read_bytes())


def init_repo(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    run([GIT, "init", "-q", "-b", "main"], cwd=path)
    git(path, "config", "user.name", "ZeeNet Verify")
    git(path, "config", "user.email", "verify@zeenet.invalid")
    git(path, "config", "core.autocrlf", "false")
    git(path, "config", "core.eol", "lf")


def commit_all(repo: Path, message: str) -> str:
    git(repo, "add", "--all")
    git(repo, "commit", "-q", "-m", message)
    return git_out(repo, "rev-parse", "HEAD")


def make_full_repo(tmp: Path) -> tuple:
    repo = tmp / "full"
    init_repo(repo)
    for rel in FIXTURE_FILES:
        copy_tree(ROOT / rel, repo / rel)
    sha = commit_all(repo, "fixture: locked release inputs")
    return repo, sha


def make_minimal_repo(tmp: Path, name: str, forbidden_commands, forbidden_paths, healthcheck_path, extra_dockerfile="") -> tuple:
    repo = tmp / name
    init_repo(repo)
    copy_tree(ROOT / ".gitattributes", repo / ".gitattributes")
    copy_tree(ROOT / ".gitignore", repo / ".gitignore")
    copy_tree(ROOT / "tools" / "zn_release.py", repo / "tools" / "zn_release.py")
    copy_tree(ROOT / "tools" / "zn_release.sh", repo / "tools" / "zn_release.sh")
    dockerfile = repo / "infra" / "php" / "Dockerfile"
    dockerfile.parent.mkdir(parents=True, exist_ok=True)
    dockerfile.write_text(
        "FROM %s\n%sCOPY marker.txt /opt/zn-marker.txt\nRUN true pecl install redis-6.3.0\n"
        % (BASE_IMAGE, extra_dockerfile),
        encoding="utf-8",
        newline="\n",
    )
    marker = repo / "infra" / "php" / "marker.txt"
    marker.write_text("pipeline-gate-fixture\n", encoding="utf-8", newline="\n")
    lock = {
        "schema": "zeenet-release-lock-v1",
        "image": {
            "repository": "zeenet/php-fpm",
            "version": "8.5.14-p0.11",
            "php_version": "8.5.14",
            "base_image": BASE_IMAGE,
            "base_digest": BASE_IMAGE.rsplit("@", 1)[1],
            "pecl_redis": "redis-6.3.0",
            "required_extensions": ["PDO", "pdo_pgsql", "redis"],
            "forbidden_extensions": ["xdebug", "pcov"],
        },
        "context": {
            "path": "infra/php",
            "dockerfile": "Dockerfile",
            "inputs": {
                "Dockerfile": sha256_file(dockerfile),
                "marker.txt": sha256_file(marker),
            },
        },
        "runtime": {
            "healthcheck_path": healthcheck_path,
            "forbidden_commands": forbidden_commands,
            "forbidden_paths": forbidden_paths,
            "max_image_bytes": 201326592,
        },
    }
    lock_path = repo / "release" / "runtime.lock.json"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    write_json_lf(lock_path, lock)
    sha = commit_all(repo, "fixture: minimal release inputs")
    return repo, sha


def tool_run(args, timeout=300):
    return run(PY + [str(TOOL)] + list(args), check=False, timeout=timeout)


def update_input_hash(repo: Path, rel: str) -> None:
    lock_path = repo / "release" / "runtime.lock.json"
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    lock["context"]["inputs"][rel] = sha256_file(repo / "infra" / "php" / rel)
    write_json_lf(lock_path, lock)


def image_exists(ref: str) -> bool:
    proc, _, _ = run(["docker", "image", "inspect", ref, "--format", "{{.Id}}"], check=False, timeout=60)
    return proc.returncode == 0


def remove_image(ref: str) -> None:
    run(["docker", "image", "rm", ref], check=False, timeout=120)


def assert_failed(proc, stdout, stderr, code: int, gate: str, label: str) -> None:
    combined = stdout + "\n" + stderr
    assert proc.returncode == code, "{}: expected exit {}, got {}: {}".format(label, code, proc.returncode, combined)
    assert "FAIL" in combined and "gate={}".format(gate) in combined, "{}: missing fail/gate output: {}".format(label, combined)


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="zn-p011-"))
    cleanup_refs = []
    try:
        full_repo, full_sha = make_full_repo(tmp)
        print("fixture_setup=PASS revision=%s files=%d" % (full_sha[:12], len(FIXTURE_FILES)))

        proc, out, err = tool_run(["inspect", "--repo", str(full_repo), "--revision", full_sha])
        assert proc.returncode == 0 and "inspect=PASS" in out and "lint=PASS" in out and "lock=PASS" in out, out + err
        print("inspect_positive=PASS lock=verified lint=PASS fixed_revision=verified")

        bash = shutil.which("bash")
        if not bash:
            raise AssertionError("bash is required to verify the shared zn_release.sh wrapper")
        repo_arg = full_repo.as_posix()
        script_arg = (full_repo / "tools" / "zn_release.sh").as_posix()
        if os.name == "nt":
            # Windows may only expose a WSL bash; convert drive paths for that shell.
            proc, uname, _ = run([bash, "-c", "uname -s"], check=False, timeout=30)
            if proc.returncode == 0 and uname.strip() == "Linux":

                def wsl_path(path: Path) -> str:
                    text = path.resolve().as_posix()
                    if len(text) >= 3 and text[1] == ":" and text[2] == "/":
                        return "/mnt/%s%s" % (text[0].lower(), text[2:])
                    return text

                repo_arg = wsl_path(full_repo)
                script_arg = wsl_path(full_repo / "tools" / "zn_release.sh")
        proc, out, err = run(
            [bash, script_arg, "inspect", "--repo", repo_arg, "--revision", full_sha],
            check=False,
            timeout=120,
        )
        if proc.returncode != 0:
            raise AssertionError("wrapper inspect failed: " + out + err)
        assert "inspect=PASS" in out, out + err
        print("wrapper_inspect=PASS script=zn_release.sh")

        # Fixed revision mismatch: a newer commit means the older fixed revision is refused.
        (full_repo / "fixture-note.txt").write_text("second commit\n", encoding="utf-8", newline="\n")
        second_sha = commit_all(full_repo, "fixture: second commit")
        proc, out, err = tool_run(["inspect", "--repo", str(full_repo), "--revision", full_sha])
        assert_failed(proc, out, err, 4, "source", "fixed_revision_mismatch")
        git(full_repo, "reset", "--hard", "-q", full_sha)
        print("fixed_revision_mismatch_blocked=PASS exit=4 gate=source")

        # Dirty worktree / untracked change is refused before any Docker build.
        dirty = full_repo / "dirty-note.txt"
        dirty.write_text("unpublished local change\n", encoding="utf-8", newline="\n")
        proc, out, err = tool_run(["release", "--repo", str(full_repo), "--revision", full_sha])
        assert_failed(proc, out, err, 4, "source", "dirty_worktree")
        dirty.unlink()
        assert not (full_repo / ".zeenet" / "local" / "release" / full_sha / "manifest.json").exists()
        print("dirty_worktree_blocked=PASS exit=4 gate=source")

        # Lock hash tamper is refused before build.
        lock_path = full_repo / "release" / "runtime.lock.json"
        original_lock = lock_path.read_bytes()
        tampered = json.loads(original_lock.decode("utf-8"))
        tampered["context"]["inputs"]["Dockerfile"] = "sha256:" + "0" * 64
        write_json_lf(lock_path, tampered)
        bad_lock_sha = commit_all(full_repo, "fixture: tampered lock")
        proc, out, err = tool_run(["inspect", "--repo", str(full_repo), "--revision", bad_lock_sha])
        assert_failed(proc, out, err, 2, "lock", "lock_tamper")
        git(full_repo, "reset", "--hard", "-q", full_sha)
        lock_path.write_bytes(original_lock)
        git(full_repo, "checkout", "--", "release/runtime.lock.json")
        print("lock_tamper_blocked=PASS exit=2 gate=lock")

        # Lint rejects forbidden Dockerfile instructions even when hashes match.
        dockerfile_path = full_repo / "infra" / "php" / "Dockerfile"
        original_dockerfile = dockerfile_path.read_bytes()
        dockerfile_path.write_bytes(original_dockerfile + b"\nADD marker.txt /tmp/fixture-add\n")
        update_input_hash(full_repo, "Dockerfile")
        lint_sha = commit_all(full_repo, "fixture: lint violation")
        proc, out, err = tool_run(["inspect", "--repo", str(full_repo), "--revision", lint_sha])
        assert_failed(proc, out, err, 5, "lint", "lint_violation")
        git(full_repo, "reset", "--hard", "-q", full_sha)
        dockerfile_path.write_bytes(original_dockerfile)
        git(full_repo, "checkout", "--", "infra/php/Dockerfile")
        print("lint_forbidden_instruction_blocked=PASS exit=5 gate=lint")

        # Lock-to-Dockerfile coupling: PECL version drift and missing locked healthcheck are refused.
        dockerfile_path.write_bytes(original_dockerfile.replace(b"pecl install redis-6.3.0", b"pecl install redis-6.2.0"))
        update_input_hash(full_repo, "Dockerfile")
        pecl_sha = commit_all(full_repo, "fixture: pecl drift")
        proc, out, err = tool_run(["inspect", "--repo", str(full_repo), "--revision", pecl_sha])
        assert_failed(proc, out, err, 5, "lint", "pecl_lock_drift")
        git(full_repo, "reset", "--hard", "-q", full_sha)
        dockerfile_path.write_bytes(original_dockerfile.replace(b"/usr/local/bin/zn-healthcheck.php", b"/usr/local/bin/other-healthcheck.php"))
        update_input_hash(full_repo, "Dockerfile")
        healthcopy_sha = commit_all(full_repo, "fixture: healthcheck path drift")
        proc, out, err = tool_run(["inspect", "--repo", str(full_repo), "--revision", healthcopy_sha])
        assert_failed(proc, out, err, 5, "lint", "healthcheck_path_drift")
        git(full_repo, "reset", "--hard", "-q", full_sha)
        git(full_repo, "checkout", "--", "infra/php/Dockerfile", "release/runtime.lock.json")
        print("pecl_lock_drift_blocked=PASS exit=5 gate=lint")
        print("healthcheck_path_drift_blocked=PASS exit=5 gate=lint")

        # Scan gate failure: a runtime image that still contains development tools is never promoted.
        scan_repo, scan_sha = make_minimal_repo(
            tmp,
            "scan",
            ["apk", "pecl"],
            ["/sbin/apk", "/usr/local/bin/pecl"],
            "/opt/zn-marker.txt",
        )
        scan_final = "zeenet/php-fpm:8.5.14-p0.11-%s" % scan_sha[:12]
        proc, out, err = tool_run(["release", "--repo", str(scan_repo), "--revision", scan_sha], timeout=1800)
        assert_failed(proc, out, err, 5, "scan", "scan_gate_incomplete")
        assert not image_exists(scan_final), "scan failure must not create immutable tag"
        assert not (scan_repo / ".zeenet" / "local" / "release" / scan_sha / "manifest.json").exists()
        print("scan_gate_incomplete_blocked=PASS exit=5 gate=scan immutable_tag=absent manifest=absent")

        # Health gate failure: build/scan pass, runtime extension health fails, promotion is refused.
        health_repo, health_sha = make_minimal_repo(
            tmp,
            "health",
            ["zn-absent-dev-tool"],
            ["/opt/zn-absent-dev-path"],
            "/opt/zn-marker.txt",
        )
        health_final = "zeenet/php-fpm:8.5.14-p0.11-%s" % health_sha[:12]
        proc, out, err = tool_run(["release", "--repo", str(health_repo), "--revision", health_sha], timeout=1800)
        assert_failed(proc, out, err, 5, "health", "health_gate_incomplete")
        assert not image_exists(health_final), "health failure must not create immutable tag"
        assert not (health_repo / ".zeenet" / "local" / "release" / health_sha / "manifest.json").exists()
        print("health_gate_incomplete_blocked=PASS exit=5 gate=health immutable_tag=absent manifest=absent")

        # Build gate failure: a lint-clean Dockerfile whose build fails never creates a final tag/manifest.
        build_repo, build_sha = make_minimal_repo(
            tmp,
            "build",
            ["zn-absent-dev-tool"],
            ["/opt/zn-absent-dev-path"],
            "/opt/zn-marker.txt",
            extra_dockerfile="RUN exit 42\n",
        )
        build_final = "zeenet/php-fpm:8.5.14-p0.11-%s" % build_sha[:12]
        proc, out, err = tool_run(["release", "--repo", str(build_repo), "--revision", build_sha], timeout=1800)
        assert_failed(proc, out, err, 5, "build", "build_gate_incomplete")
        assert not image_exists(build_final), "build failure must not create immutable tag"
        assert not (build_repo / ".zeenet" / "local" / "release" / build_sha / "manifest.json").exists()
        print("build_gate_incomplete_blocked=PASS exit=5 gate=build immutable_tag=absent manifest=absent")

        # Immutable tag conflict: an existing different image id is never overwritten or deleted.
        base_id = run(["docker", "image", "inspect", BASE_IMAGE, "--format", "{{.Id}}"])[1].strip()
        conflict_ref = "zeenet/php-fpm:8.5.14-p0.11-%s" % full_sha[:12]
        cleanup_refs.append(conflict_ref)
        run(["docker", "tag", base_id, conflict_ref])
        proc, out, err = tool_run(["release", "--repo", str(full_repo), "--revision", full_sha], timeout=1800)
        assert_failed(proc, out, err, 4, "manifest", "immutable_tag_conflict")
        conflict_id = run(["docker", "image", "inspect", conflict_ref, "--format", "{{.Id}}"])[1].strip()
        assert conflict_id == base_id, "existing immutable tag was modified by failed release"
        assert not (full_repo / ".zeenet" / "local" / "release" / full_sha / "manifest.json").exists()
        run(["docker", "image", "rm", conflict_ref])
        cleanup_refs.remove(conflict_ref)
        print("immutable_tag_conflict_blocked=PASS exit=4 gate=manifest existing_tag_preserved=yes")

        # Positive full fixture: build, scan, health, immutable tag, manifest and verification.
        proc, out, err = tool_run(["release", "--repo", str(full_repo), "--revision", full_sha], timeout=1800)
        assert proc.returncode == 0 and "release=PASS" in out, out + err
        combined = out + "\n" + err
        assert "gates=lock:PASS,lint:PASS,build:PASS,scan:PASS,health:PASS,manifest:PASS" in combined, combined
        assert "registry_push=no" in combined and "vps_deploy=no" in combined and "git_mutation=no" in combined, combined
        manifest_file = full_repo / ".zeenet" / "local" / "release" / full_sha / "manifest.json"
        assert manifest_file.exists(), "manifest was not written"
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
        assert manifest["schema"] == "zeenet-release-manifest-v1" and manifest["status"] == "complete"
        assert manifest["result"] == "PASS" and manifest["revision"] == full_sha
        assert manifest["source"]["code_sync"] == "separate" and manifest["source"]["git_push"] is False
        assert manifest["source"]["git_fetch"] is False and manifest["source"]["git_commit"] is False
        assert manifest["image"]["local_image_id"] == manifest["image"]["local_image_digest"]
        assert manifest["image"]["local_image_id"].startswith("sha256:")
        assert manifest["image"]["registry_digest"] is None and manifest["image"]["registry_published"] is False
        assert manifest["image"]["vps_deployed"] is False
        assert manifest["image"]["labels"]["zeenet.release.build_version"] == "8.5.14-p0.11"
        assert manifest["image"]["labels"]["org.opencontainers.image.revision"] == full_sha
        assert manifest["image"]["labels"]["zeenet.release.lock.sha256"] == manifest["lock"]["sha256"]
        assert "pecl_installs" in manifest["checks"]["lint"] and manifest["checks"]["lint"]["pecl_installs"] == ["redis-6.3.0"]
        assert manifest["checks"]["lint"]["healthcheck_installed"] is True
        assert manifest["checks"]["scan"]["forbidden_commands_found"] == 0
        assert manifest["checks"]["scan"]["forbidden_paths_found"] == 0
        assert manifest["checks"]["scan"]["secret_files"] == 0
        assert manifest["checks"]["health"]["php_version"] == "8.5.14"
        assert manifest["checks"]["health"]["fpm_listening"] is True
        assert manifest["checks"]["health"]["healthcheck_fail_closed"] is True
        final_ref = manifest["image"]["reference"]
        final_id = manifest["image"]["local_image_id"]
        cleanup_refs.extend([final_ref, final_id])
        assert git_out(full_repo, "status", "--porcelain") == "", "release mutated source worktree"
        assert git_out(full_repo, "rev-parse", "HEAD") == full_sha, "release moved HEAD"
        print("positive_release=PASS gates=lock,lint,build,scan,health,manifest revision=%s" % full_sha[:12])
        print("immutable_image=PASS reference=%s id=%s size_mb=%.2f" % (
            final_ref, final_id, manifest["image"]["size_mb"]))
        print("runtime_scan=PASS forbidden_commands=0 forbidden_paths=0 secret_files=0")
        print("runtime_health=PASS php=8.5.14 extensions=PDO,pdo_pgsql,redis fail_closed=yes")
        print("source_separation=PASS git_fetch=no git_commit=no git_push=no worktree_clean=yes")

        proc, out, err = tool_run(["verify-manifest", "--repo", str(full_repo), "--revision", full_sha])
        assert proc.returncode == 0 and "manifest_verify=PASS" in out and "manifest_sha256=" in out, out + err
        manifest_sha = hashlib.sha256(manifest_file.read_bytes()).hexdigest()
        assert ("manifest_sha256=" + manifest_sha) in out, out
        print("manifest_verify=PASS sha256=%s" % manifest_sha)

        tampered_manifest = tmp / "tampered-manifest.json"
        bad_manifest = dict(manifest)
        bad_manifest["status"] = "incomplete"
        write_json_lf(tampered_manifest, bad_manifest)
        proc, out, err = tool_run(["verify-manifest", "--repo", str(full_repo), "--manifest", str(tampered_manifest)])
        assert proc.returncode == 2 and "manifest_verify=FAIL" in (out + err), out + err
        print("manifest_tamper_blocked=PASS exit=2 gate=manifest")

        # Manifest copied under the wrong revision path is refused by revision binding.
        wrong_dir = full_repo / ".zeenet" / "local" / "release" / second_sha
        wrong_dir.mkdir(parents=True, exist_ok=True)
        wrong_manifest = wrong_dir / "manifest.json"
        wrong_manifest.write_bytes(manifest_file.read_bytes())
        proc, out, err = tool_run(["verify-manifest", "--repo", str(full_repo), "--revision", second_sha])
        assert proc.returncode == 2 and "manifest_verify=FAIL" in (out + err), out + err
        assert "manifest revision does not match requested revision" in (out + err), out + err
        wrong_manifest.unlink()
        print("manifest_revision_mismatch_blocked=PASS exit=2 gate=manifest")

        # Missing manifest is refused.
        proc, out, err = tool_run(["verify-manifest", "--repo", str(full_repo), "--revision", second_sha])
        assert proc.returncode == 2 and "manifest_verify=FAIL" in (out + err), out + err
        print("missing_manifest_blocked=PASS exit=2 gate=manifest")

        print("P0-11 deterministic verification: PASS scope=local_fixture_only git_mutation=no registry_push=no vps_deploy=no")
        return 0
    finally:
        for ref in reversed(cleanup_refs):
            remove_image(ref)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001
        print("P0-11 deterministic verification: FAIL reason=%s" % exc, file=sys.stderr)
        sys.exit(1)
