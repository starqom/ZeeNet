#!/usr/bin/env python3
"""ZeeNet V5 local watcher, safety scanner, and A4 progress dashboard.

This is the independent P0-08/P0-09/P0-10 tooling subset. It uses only the
Python standard library and existing repository scripts. The watcher is
agent-agnostic and never force-pushes, auto-stashes, deletes local changes, or
bypasses branch protection. It requires an active writer lease via the P0-05
`zn_lease.py guard` command, scans candidate files for secrets/sensitive data,
runs affected local checks, rejects stale or changing worktrees, and only then
commits and fast-forward pushes to the configured branch. Auto-commit metadata
uses a fixed non-personal placeholder identity.

The dashboard is generated only from `docs/07-plan/plan-status.json` (plus the
canonical blocker register for labels); it never creates a second status file.
Generated HTML and watcher receipts stay under ignored `.zeenet/local/`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

EXIT_OK = 0
EXIT_ERROR = 2
EXIT_REMOTE = 3
EXIT_CONFLICT = 4
EXIT_LOCK = 6
EXIT_SESSION = 7

WATCH_DIR = ".zeenet/local/watch"
DASHBOARD_DIR = ".zeenet/local/dashboard"
PLACEHOLDER_NAME = "ZeeNet Watcher"
PLACEHOLDER_EMAIL = "watcher@zeenet.invalid"
MAX_SCAN_BYTES = 2 * 1024 * 1024
MAX_TEXT_BYTES = 8 * 1024 * 1024

SECRET_RULES = (
    ("private-key", re.compile(r"-----BEGIN(?: [A-Z0-9]+)? PRIVATE KEY-----")),
    ("github-token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})\b")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("stripe-live-key", re.compile(r"\bsk_live_[0-9A-Za-z]{20,}\b")),
    ("bearer-token", re.compile(r"(?i)\bauthorization\s*:\s*bearer\s+[A-Za-z0-9._~+/=-]{20,}")),
    (
        "generic-secret-assignment",
        re.compile(
            r"(?i)\b(?:password|passwd|secret|token|api[_-]?key|private[_-]?key)\b"
            r"\s*[:=]\s*[\"']?([A-Za-z0-9_./+=-]{20,})"
        ),
    ),
    (
        "credential-url",
        re.compile(r"\b(?:postgres(?:ql)?|mysql|redis)://[^/\s:]+:[^@\s]+@"),
    ),
)

PERSONAL_PATH = re.compile(
    r"(?i)(?:[A-Z]:\\Users\\[^\\\s]+|" + "/" + r"home/[^/\s]+|" + "/" + r"Users/[^/\s]+)"
)
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
PHONE = re.compile(r"(?<!\d)(?:\+98|0)9\d{9}(?!\d)")
NATIONAL_ID = re.compile(r"(?i)\b(?:national[_-]?id|melli[_-]?code)\b\s*[:=]\s*\d{10}\b")
CARD_NUMBER = re.compile(r"(?i)\b(?:card[_-]?number|pan)\b\s*[:=]\s*(?:\d[ -]?){16}")

SAFE_EMAIL_DOMAINS = {
    "example.com",
    "example.org",
    "example.net",
    "invalid",
    "localhost",
    "users.noreply.github.com",
}

ALLOWED_ENV_PATHS = {
    "infra/env/dev.env",
    "infra/env/test.env",
    "infra/env/staging.env",
}
ALLOWED_ENV_SUFFIXES = (".env.example", ".env.sample")

DATA_SUFFIXES = {
    ".csv",
    ".tsv",
    ".sql",
    ".dump",
    ".bak",
    ".sqlite",
    ".sqlite3",
    ".xls",
    ".xlsx",
    ".doc",
    ".docx",
    ".ppt",
    ".pptx",
    ".pdf",
    ".rtf",
    ".odt",
    ".eml",
    ".msg",
}
ARCHIVE_SUFFIXES = {
    ".zip",
    ".gz",
    ".tgz",
    ".tar",
    ".7z",
    ".rar",
    ".xz",
    ".bz2",
    ".zst",
    ".iso",
}
SECRET_SUFFIXES = {
    ".pem",
    ".key",
    ".p12",
    ".p8",
    ".pfx",
    ".jks",
    ".keystore",
    ".ppk",
    ".kdbx",
    ".ovpn",
    ".mobileconfig",
    ".mobileprovision",
    ".provisionprofile",
}
ARTIFACT_DIRS = (
    ".zeenet/local/",
    ".zeenet/tmp/",
    ".zeenet/cache/",
    "backups/",
    "exports/",
    "uploads/",
    "private-files/",
    "private/",
    "customer-data/",
    "kyc/",
    "receipts/",
    "invoices/",
    "imports/",
    "archives/",
    "dist/",
    "build/",
    "out/",
    "coverage/",
    "node_modules/",
    "vendor/",
    ".venv/",
    "venv/",
)
SECRET_DIRS = (
    "secrets/",
    ".secrets/",
    "credentials/",
    "infra/secrets/",
)


class OpsError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def run(args, cwd=None, env_extra=None, timeout=120, input_data=None):
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env.setdefault("NO_COLOR", "1")
    if env_extra:
        env.update(env_extra)
    command = args if isinstance(args, str) else [str(arg) for arg in args]
    try:
        proc = subprocess.run(
            command,
            cwd=str(cwd) if cwd else None,
            env=env,
            input=input_data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
            shell=isinstance(args, str),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise OpsError(EXIT_ERROR, "command could not be completed: %s" % type(exc).__name__) from exc
    return proc


def git(repo, *args, check=True, timeout=120, input_data=None):
    proc = run(["git", "-C", str(repo)] + list(args), timeout=timeout, input_data=input_data)
    if check and proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).decode("utf-8", "replace").strip()
        detail = detail.replace("\r", " ").replace("\n", " ")[:300]
        raise OpsError(EXIT_ERROR, "git %s failed: %s" % (args[0], detail or "no detail"))
    return proc


def git_text(repo, *args):
    return git(repo, *args).stdout.decode("utf-8", "replace").strip()


def repo_root(repo):
    path = Path(repo).resolve()
    proc = run(["git", "-C", str(path), "rev-parse", "--show-toplevel"])
    if proc.returncode != 0:
        raise OpsError(EXIT_ERROR, "not a Git worktree: %s" % path)
    return Path(proc.stdout.decode("utf-8", "replace").strip()).resolve()


def parse_status_z(data):
    entries = []
    tokens = data.split("\0")
    index = 0
    while index < len(tokens):
        token = tokens[index]
        index += 1
        if not token:
            continue
        if len(token) < 4:
            continue
        code = token[:2]
        path = token[3:]
        if code[0] in "RC" or code[1] in "RC":
            if index < len(tokens) and tokens[index]:
                path = tokens[index]
                index += 1
        entries.append((code, path))
    return entries


def status_entries(repo):
    data = git(repo, "status", "--porcelain=v1", "--no-renames", "-z", "--untracked-files=all").stdout.decode("utf-8")
    return parse_status_z(data)


def changed_paths(repo):
    result = []
    for _code, path in status_entries(repo):
        if path not in result:
            result.append(path)
    return sorted(result)


def tracked_paths(repo):
    data = git(repo, "ls-files", "-z").stdout.decode("utf-8", "replace")
    return sorted(item for item in data.split("\0") if item)


def staged_paths(repo):
    data = git(repo, "diff", "--cached", "--no-renames", "--name-only", "-z").stdout.decode("utf-8")
    return sorted(item for item in data.split("\0") if item)


def hash_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest


def worktree_signature(repo, entries=None, *, content_only=False):
    if entries is None:
        entries = status_entries(repo)
    digest = hashlib.sha256()
    # Staging changes status codes and can reorder a mix of new and modified files.
    for code, path in sorted(entries, key=lambda entry: (entry[1], entry[0])):
        if not content_only:
            digest.update(code.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.encode("utf-8", "surrogateescape"))
        digest.update(b"\0")
        target = repo / path
        if target.is_symlink():
            digest.update(b"symlink\0")
            digest.update(os.readlink(target).encode("utf-8", "surrogateescape"))
        elif target.is_file():
            digest.update(b"file\0")
            file_digest = hash_file(target)
            digest.update(file_digest.digest())
        elif target.is_dir():
            digest.update(b"dir\0")
        else:
            digest.update(b"missing\0")
        digest.update(b"\0")
    return digest.hexdigest()


def fetch_remote(repo, remote, branch):
    if not remote or remote.startswith("-"):
        raise OpsError(EXIT_ERROR, "invalid remote name")
    if not re.match(r"^[A-Za-z0-9._/-]+$", branch) or branch.startswith("-"):
        raise OpsError(EXIT_ERROR, "invalid branch name")
    proc = git(repo, "fetch", "--quiet", remote, branch, check=False, timeout=120)
    if proc.returncode != 0:
        raise OpsError(EXIT_REMOTE, "remote fetch failed; no publication attempted")
    ref = "refs/remotes/%s/%s" % (remote, branch)
    value = git_text(repo, "rev-parse", "--verify", ref)
    if not value:
        raise OpsError(EXIT_REMOTE, "remote branch reference is unavailable")
    return value


def ensure_synced(repo, remote, branch):
    branch_now = git_text(repo, "symbolic-ref", "--short", "HEAD")
    if branch_now != branch:
        raise OpsError(EXIT_CONFLICT, "watcher must run on branch %s, not %s" % (branch, branch_now))
    base = fetch_remote(repo, remote, branch)
    head = git_text(repo, "rev-parse", "HEAD")
    if head != base:
        raise OpsError(EXIT_CONFLICT, "local HEAD is not origin/%s; sync before watching" % branch)
    return base


def normalize_path(path):
    return PurePosixPath(path.replace("\\", "/")).as_posix()


def is_allowed_env(path):
    if path in ALLOWED_ENV_PATHS:
        return True
    name = PurePosixPath(path).name
    if name.endswith(ALLOWED_ENV_SUFFIXES):
        return True
    if name.startswith(".env.") and name.endswith((".example", ".sample")):
        return True
    return False


def path_rule(path):
    normalized = normalize_path(path)
    lower = normalized.lower()
    name = PurePosixPath(normalized).name.lower()
    suffix = PurePosixPath(normalized).suffix.lower()

    if any(part.startswith(".zeenet/local") for part in lower.split("/")):
        return "local-state"
    if any(lower.startswith(prefix) or ("/" + prefix) in ("/" + lower) for prefix in ARTIFACT_DIRS):
        return "artifact-path"
    if any(prefix in lower.split("/") for prefix in ("secrets", ".secrets", "credentials")):
        return "secrets-path"
    if "infra/secrets/" in lower or lower.startswith("infra/secrets/"):
        return "secrets-path"
    if suffix in SECRET_SUFFIXES:
        return "secret-file"
    if name in {"id_rsa", "id_ed25519", "id_ecdsa", "id_dsa", "auth.json", ".npmrc", "google-services.json", "googleservice-info.plist"}:
        return "secret-file"
    if suffix in ARCHIVE_SUFFIXES:
        return "archive-file"
    if suffix in DATA_SUFFIXES:
        return "private-data-file"
    if name == ".env" or (name.startswith(".env.") and not is_allowed_env(normalized)):
        return "env-file"
    if name.endswith(".env") and not is_allowed_env(normalized):
        return "env-file"
    if suffix == ".log" or name.endswith(".log"):
        return "log-file"
    return None


def looks_like_secret_value(value):
    lowered = value.lower()
    safe_markers = (
        "example",
        "placeholder",
        "change-me",
        "changeme",
        "redacted",
        "dummy",
        "mock",
        "synthetic",
        "not-a-secret",
        "your-",
        "<",
        ">",
        "${",
        "{{",
        "%s",
    )
    return not any(marker in lowered for marker in safe_markers)


# Approved upstream 0217f8cb73af66f3cbf4141d5e0d00e1c5c30434 only.
# Public author contact, example profiles, user routes and five shipped PNGs.
# The generated provenance manifest contains the same user route paths.
# A review applies to one detector for one exact path and SHA-256 pair.
REVIEWED_TEMPLATE = {
    "web/README.md": ("personal-email", "4013216b6f6f55bbe59a884fac10c6f0dc08567731319852b7d625f1247ce6b8"),
    "web/public/images/favicon.png": ("binary-file", "44b38ce62fb7378236158f37cea0382652c589f6ace3a0ba8b62487673c1ff76"),
    "web/public/images/favicon_light.png": ("binary-file", "9c5aa10037f89c8768ad8ae17756c30f5f71c5be38ded2d927dca35a15f5a9c4"),
    "web/public/images/shadcn-admin.png": ("binary-file", "3612a02a666d683295df533460e6cc5c2e3343f81a8ff63748036121f9b2a60e"),
    "web/src/components/layout/data/sidebar-data.ts": ("personal-email", "5b1fcb85008f6c3ddffe42ec7e08181514a492063bd33a8977ce223c664c5770"),
    "web/src/components/profile-dropdown.tsx": ("personal-email", "2a0f9bfb42783c997227c7253debe80f09b743e37cc3c974aca933bccf720cd0"),
    "web/src/features/auth/sign-in/assets/dashboard-dark.png": ("binary-file", "fbe95cac774f32de6f55f163a8b520154512dc477f71d9d9ac338d38afa26478"),
    "web/src/features/auth/sign-in/assets/dashboard-light.png": ("binary-file", "453e85f6336645a3b01a2607ac1b97a5168ad6ab29ace6ce93b7c23ba6b565ea"),
    "web/src/features/dashboard/components/recent-sales.tsx": ("personal-email", "58bc53e83f337a7613c3cac4967afc27b7dd3543f1db8279c1d0947406474d63"),
    "web/src/features/settings/profile/profile-form.tsx": ("personal-email", "f32cf16c0222c790ae863449c46163884c4aa9d8c59325fbf179c0ad3e7c1007"),
    "web/src/features/" "users/components/users-action-dialog.tsx": ("personal-email", "00dcda99bf96af2811e4cdaf9b0f5bb31b54bc16f9018b34c258f7758a7e038a"),
    "web/src/features/" "users/components/users-invite-dialog.tsx": ("personal-email", "0a70411f52eb60af3a3decbbe1e9f3232b15a8b1007c5c65ebe1c1bcb2463299"),
    "web/src/features/" "users/index.tsx": ("personal-path", "0ca6ba766098288fc853de1e1205176c3dc767235d02d0d9c32096d660a8cd98"),
    "web/src/routeTree.gen.ts": ("personal-path", "a6c5f4411c166f91c60cba81af3e8b2d19eaf2aadf3dfbe380880417ec91e2d7"),
    "web/src/routes/_authenticated/" "users/index.tsx": ("personal-path", "1ed5206fbe7c6584332dad9c0c599cdfd2c748e58e3e0163683995c52388a29d"),
    "web/src/routes/clerk/(auth)/sign-in.tsx": ("personal-email", "0a18e06c804680505686ceb868f3a22392f56b4e77f25d2597327c735c67fb97"),
    "web/src/routes/clerk/_authenticated/user-management.tsx": ("personal-path", "be0ce5fba9756f31ff80325d956034d91c2f0a8d0ac0151865f21af6727ec857"),
    ".zeenet/template/base.json": ("personal-path", "c79f18dd622b8ed60043583694e26261ff6d0b45d9d1723ef8c678df65a313cc"),
}


def reviewed_template_rule(path, data):
    entry = REVIEWED_TEMPLATE.get(path)
    if entry and hashlib.sha256(data).hexdigest() == entry[1]:
        return entry[0]
    return None


def scan_text(path, text, findings):
    for rule, pattern in SECRET_RULES:
        for match in pattern.finditer(text):
            if rule == "generic-secret-assignment" and not looks_like_secret_value(match.group(1)):
                continue
            findings.append((path, rule))
            break
    reviewed = reviewed_template_rule(path, text.encode("utf-8")) if path in REVIEWED_TEMPLATE else None
    if PERSONAL_PATH.search(text) and reviewed != "personal-path":
        findings.append((path, "personal-path"))
    for match in EMAIL.finditer(text):
        domain = match.group(1).lower()
        if reviewed != "personal-email" and domain not in SAFE_EMAIL_DOMAINS and not domain.endswith(".invalid"):
            findings.append((path, "personal-email"))
            break
    suffix = PurePosixPath(path).suffix.lower()
    if suffix in {".csv", ".tsv", ".json", ".txt", ".sql", ".log"}:
        if PHONE.search(text):
            findings.append((path, "customer-phone"))
        if NATIONAL_ID.search(text):
            findings.append((path, "national-id"))
        if CARD_NUMBER.search(text):
            findings.append((path, "card-number"))


def scan_bytes(path, data, findings):
    if b"\0" in data[:4096]:
        if reviewed_template_rule(path, data) != "binary-file":
            findings.append((path, "binary-file"))
        return
    try:
        scan_text(path, data.decode("utf-8"), findings)
    except UnicodeDecodeError:
        findings.append((path, "non-utf8"))


def scan_paths(repo, paths):
    findings = []
    files = 0
    for raw_path in sorted(set(paths)):
        path = normalize_path(raw_path)
        if path.startswith("../") or path == ".." or path.startswith("/"):
            findings.append((path, "unsafe-path"))
            continue
        rule = path_rule(path)
        if rule:
            findings.append((path, rule))
            continue
        target = repo / path
        if not target.exists():
            continue
        if target.is_symlink():
            findings.append((path, "symlink"))
            continue
        if not target.is_file():
            continue
        files += 1
        try:
            size = target.stat().st_size
        except OSError:
            findings.append((path, "unreadable"))
            continue
        if size > MAX_SCAN_BYTES:
            findings.append((path, "large-file"))
            continue
        try:
            data = target.read_bytes()
        except OSError:
            findings.append((path, "unreadable"))
            continue
        scan_bytes(path, data, findings)
    return files, findings


def print_findings(findings):
    seen = set()
    for path, rule in findings:
        token = "%s:%s" % (path, rule)
        if token in seen:
            continue
        seen.add(token)
        print("finding=%s" % token)


def scan_index(repo, paths):
    """Scan exact index objects, including files modified after staging."""
    wanted = set(paths)
    findings = []
    files = 0
    for record in git(repo, "ls-files", "--stage", "-z").stdout.split(b"\0"):
        if not record:
            continue
        meta, raw = record.split(b"\t", 1)
        path = raw.decode("utf-8")
        if path not in wanted:
            continue
        mode, oid, stage = meta.decode("ascii").split()
        rule = path_rule(path)
        if stage != "0" or mode not in {"100644", "100755"}:
            findings.append((path, "unsafe-index-entry"))
        elif rule:
            findings.append((path, rule))
        elif int(git_text(repo, "cat-file", "-s", oid)) > MAX_SCAN_BYTES:
            findings.append((path, "large-file"))
        else:
            files += 1
            data = git(repo, "cat-file", "blob", oid).stdout
            scan_bytes(path, data, findings)
    return files, findings


def cmd_scan(args):
    repo = repo_root(args.repo)
    if args.all:
        paths = sorted(set(tracked_paths(repo)) | set(changed_paths(repo)))
        mode = "all"
    elif args.staged:
        paths = staged_paths(repo)
        mode = "staged"
    else:
        paths = changed_paths(repo)
        mode = "worktree"
    files, findings = scan_index(repo, paths) if mode == "staged" else scan_paths(repo, paths)
    if findings:
        print_findings(findings)
        print("scan=FAIL mode=%s files=%d findings=%d" % (mode, files, len(findings)))
        return EXIT_ERROR
    print("scan=PASS mode=%s files=%d findings=0" % (mode, files))
    return EXIT_OK


def find_bash():
    candidates = []
    if os.name == "nt":
        program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
        for rel in ("Git/bin/bash.exe", "Git/usr/bin/bash.exe"):
            candidate = Path(program_files) / rel
            if candidate.exists():
                candidates.append(str(candidate))
    candidates.append(shutil.which("bash"))
    for candidate in candidates:
        if not candidate:
            continue
        proc = run([candidate, "-c", "exit 0"], timeout=10)
        if proc.returncode == 0:
            return candidate
    return None


def compile_python(paths):
    for path in paths:
        target = Path(path)
        if not target.is_file():
            continue
        compile(target.read_text(encoding="utf-8"), str(path), "exec")


def check_markdown_links(repo, paths):
    checked = 0
    missing = []
    for path in paths:
        target = repo / path
        if not target.is_file() or target.suffix.lower() != ".md":
            continue
        text = target.read_text(encoding="utf-8")
        for match in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", text):
            raw = match.group(1).strip().split("#", 1)[0]
            if not raw or re.match(r"^[a-z]+://", raw) or raw.startswith("mailto:"):
                continue
            checked += 1
            candidate = (target.parent / raw).resolve()
            if not candidate.exists():
                missing.append((path, raw))
    if missing:
        raise OpsError(EXIT_CONFLICT, "markdown link check failed for %d local link(s)" % len(missing))
    return checked


def run_affected_tests(repo, paths, override=None):
    names = []
    python_paths = [p for p in paths if p.endswith(".py") and (repo / p).is_file()]
    if python_paths:
        try:
            compile_python(repo / path for path in python_paths)
        except (SyntaxError, UnicodeError) as exc:
            raise OpsError(EXIT_CONFLICT, "Python syntax check failed") from exc
        names.append("python-syntax")

    shell_paths = [p for p in paths if p.endswith(".sh") and (repo / p).is_file()]
    if shell_paths:
        bash = find_bash()
        if not bash:
            raise OpsError(EXIT_CONFLICT, "Bash is required to validate changed shell scripts")
        for path in shell_paths:
            proc = run([bash, "-n", "--", path], cwd=repo, timeout=60)
            if proc.returncode != 0:
                raise OpsError(EXIT_CONFLICT, "shell syntax check failed")
        names.append("bash-syntax")

    markdown_paths = [p for p in paths if p.endswith(".md")]
    if markdown_paths:
        checked = check_markdown_links(repo, markdown_paths)
        names.append("markdown-links:%d" % checked)

    if any(p.startswith("infra/") for p in paths):
        bash = find_bash()
        if not bash:
            raise OpsError(EXIT_CONFLICT, "Bash is required to validate infra changes")
        proc = run([bash, "infra/stack.sh", "--env", "dev", "config", "--quiet"], cwd=repo, timeout=180)
        if proc.returncode != 0:
            raise OpsError(EXIT_CONFLICT, "infra Compose config validation failed")
        names.append("infra-config")

    if "docs/07-plan/plan-status.json" in paths:
        generate_dashboard(repo, repo / "docs/07-plan/plan-status.json", repo / "docs/00-governance/gaps-and-missing-items.md", repo / DASHBOARD_DIR / "index.html", offline=True)
        names.append("plan-status-dashboard")

    if (repo / "infra/panel.sh").is_file() and any(
        p in {"artisan", "composer.json", "composer.lock", "phpunit.xml", "infra/compose.panel.yaml",
              "infra/panel.sh", "infra/nginx/panel.conf"}
        or (p.endswith(".php") and p.startswith(("app/", "bootstrap/", "config/", "database/", "public/", "routes/", "tests/")))
        for p in paths
    ):
        bash = find_bash()
        if not bash or run([bash, "infra/panel.sh", "test", "test"], cwd=repo, timeout=300).returncode:
            raise OpsError(EXIT_CONFLICT, "Laravel checks failed. Start the isolated test panel and run PHPUnit.")
        names.append("laravel-phpunit")

    if not names:
        proc = git(repo, "diff", "--check", check=False)
        if proc.returncode != 0:
            raise OpsError(EXIT_CONFLICT, "git diff --check failed")
        names.append("git-diff-check")
    if override:
        proc = run(override, cwd=repo, timeout=300)
        if proc.returncode != 0:
            raise OpsError(EXIT_CONFLICT, "custom affected test failed (exit %d)" % proc.returncode)
        names.append("custom")
    return names


def lease_guard(repo, remote):
    script = Path(__file__).resolve().with_name("zn_lease.py")
    if not script.is_file():
        raise OpsError(EXIT_SESSION, "writer lease guard is unavailable")
    proc = run(
        [sys.executable, "-X", "utf8", "-B", str(script), "--repo", str(repo), "--remote", remote, "guard", "--json"],
        timeout=120,
    )
    if proc.returncode != 0:
        raise OpsError(EXIT_SESSION, "writer session/lease guard failed (exit %d)" % proc.returncode)
    try:
        data = json.loads(proc.stdout.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise OpsError(EXIT_SESSION, "writer lease guard returned unreadable state") from exc
    if not isinstance(data, dict):
        raise OpsError(EXIT_SESSION, "writer lease guard returned unexpected state")
    return data


def lease_renew(repo, remote, base_sha):
    script = Path(__file__).resolve().with_name("zn_lease.py")
    if not script.is_file():
        return False
    proc = run(
        [
            sys.executable,
            "-X",
            "utf8",
            "-B",
            str(script),
            "--repo",
            str(repo),
            "--remote",
            remote,
            "renew",
            "--base-sha",
            base_sha,
            "--json",
        ],
        timeout=120,
    )
    return proc.returncode == 0


def acquire_watch_lock(repo):
    lock_dir = repo / WATCH_DIR
    try:
        lock_dir.mkdir(parents=True, exist_ok=True)
        lock_path = lock_dir / "lock.bin"
        handle = open(lock_path, "a+b")
    except OSError as exc:
        raise OpsError(EXIT_LOCK, "local watcher lock could not be opened") from exc
    try:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        if os.name == "nt":
            import msvcrt

            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        handle.close()
        raise OpsError(EXIT_LOCK, "another watcher already holds the local watcher lock") from exc
    metadata = {"pid": os.getpid(), "started_at": utc_now()}
    write_json_atomic(lock_dir / "owner.json", metadata)
    return handle


def release_watch_lock(repo, handle):
    try:
        if os.name == "nt":
            import msvcrt

            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    except OSError:
        pass
    try:
        handle.close()
    except OSError:
        pass
    owner = repo / WATCH_DIR / "owner.json"
    try:
        owner.unlink()
    except OSError:
        pass


def write_json_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    payload = json.dumps(data, ensure_ascii=True, sort_keys=True, indent=2) + "\n"
    with open(temp, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(payload)
    os.replace(temp, path)


def write_receipt(repo, data):
    write_json_atomic(repo / WATCH_DIR / "last.json", data)


def commit_paths(repo, base, diff_hash, tests, paths):
    if (repo / git_text(repo, "rev-parse", "--git-path", "MERGE_HEAD")).exists():
        raise OpsError(EXIT_CONFLICT, "pending merge; staging and publication blocked")
    git(repo, "--literal-pathspecs", "add", "-A", "--", *paths)
    tree = git_text(repo, "write-tree")
    staged = staged_paths(repo)
    if sorted(staged) != sorted(paths):
        raise OpsError(EXIT_CONFLICT, "staged paths do not match scanned paths; publication blocked")
    current_entries = status_entries(repo)
    if worktree_signature(repo, current_entries, content_only=True) != diff_hash:
        raise OpsError(EXIT_CONFLICT, "worktree changed while staging; publication blocked")
    _, findings = scan_index(repo, staged)
    if findings:
        print_findings(findings)
        raise OpsError(EXIT_ERROR, "index safety scan rejected publication")
    if git_text(repo, "write-tree") != tree:
        raise OpsError(EXIT_CONFLICT, "index changed during scan")
    message = "watcher: publish %d file%s\n\nbase: %s\ndiff_sha256: %s\ntests: %s\nscan: PASS\n" % (
        len(staged),
        "" if len(staged) == 1 else "s",
        base,
        diff_hash,
        ",".join(tests),
    )
    proc = git(
        repo,
        "-c",
        "user.name=" + PLACEHOLDER_NAME,
        "-c",
        "user.email=" + PLACEHOLDER_EMAIL,
        "commit",
        "--quiet",
        "-m",
        message,
        check=False,
    )
    if proc.returncode != 0:
        raise OpsError(EXIT_CONFLICT, "automatic commit failed; no push attempted")
    head = git_text(repo, "rev-parse", "HEAD")
    if git_text(repo, "rev-parse", head + "^{tree}") != tree:
        raise OpsError(EXIT_CONFLICT, "committed tree differs from scanned index; push blocked")
    ancestry = git_text(repo, "--no-replace-objects", "rev-list", "--parents", "-n", "1", head)
    if ancestry.split() != [head, base]:
        raise OpsError(EXIT_CONFLICT, "publication requires origin/main as the sole parent")
    return head, staged


def publish_once(repo, remote, branch, push_mode, test_command=None):
    base = ensure_synced(repo, remote, branch)
    lease_guard(repo, remote)
    entries = status_entries(repo)
    paths = sorted({path for _code, path in entries})
    if not paths:
        return {"status": "no_changes", "base": base, "files": 0}
    files, findings = scan_paths(repo, paths)
    if findings:
        print_findings(findings)
        raise OpsError(EXIT_ERROR, "safety scan rejected publication (%d finding(s))" % len(findings))
    digest = worktree_signature(repo, entries, content_only=True)
    before = worktree_signature(repo, entries)
    tests = run_affected_tests(repo, paths, test_command)
    after_entries = status_entries(repo)
    after = worktree_signature(repo, after_entries)
    if before != after:
        raise OpsError(EXIT_CONFLICT, "worktree changed during build; publication blocked")
    base_after_tests = fetch_remote(repo, remote, branch)
    if base_after_tests != base:
        raise OpsError(EXIT_CONFLICT, "origin/%s moved during build; publication blocked" % branch)
    lease_guard(repo, remote)
    confirm_entries = status_entries(repo)
    confirm_paths = sorted({path for _code, path in confirm_entries})
    if confirm_paths != paths or worktree_signature(repo, confirm_entries) != after:
        raise OpsError(EXIT_CONFLICT, "worktree changed before staging; publication blocked")
    _recheck_files, recheck_findings = scan_paths(repo, paths)
    if recheck_findings:
        print_findings(recheck_findings)
        raise OpsError(EXIT_ERROR, "safety scan rejected publication before commit (%d finding(s))" % len(recheck_findings))
    head, staged = commit_paths(repo, base, digest, tests, paths)
    receipt = {
        "schema": "zeenet-watch-receipt-v1",
        "status": "committed",
        "generated_at": utc_now(),
        "base": base,
        "head": head,
        "files": len(staged),
        "diff_sha256": digest,
        "tests": tests,
        "scan": "PASS",
        "push": "not_attempted",
        "lease": "active_at_gate",
    }
    if push_mode == "direct":
        base_before_push = fetch_remote(repo, remote, branch)
        if base_before_push != base:
            receipt["status"] = "push_blocked_stale"
            receipt["push"] = "blocked"
            write_receipt(repo, receipt)
            raise OpsError(EXIT_CONFLICT, "origin/%s moved before push; commit kept locally" % branch)
        try:
            lease_guard(repo, remote)
        except OpsError:
            receipt.update(status="push_blocked_lease", push="blocked", lease="guard_failed")
            write_receipt(repo, receipt)
            raise
        proc = git(repo, "push", "--porcelain", remote, "%s:refs/heads/%s" % (head, branch), check=False, timeout=120)
        if proc.returncode != 0:
            receipt["status"] = "push_failed"
            receipt["push"] = "rejected"
            write_receipt(repo, receipt)
            raise OpsError(EXIT_CONFLICT, "push rejected by remote or protection; no force attempted")
        try:
            remote_head = fetch_remote(repo, remote, branch)
        except OpsError:
            remote_head = git_text(repo, "rev-parse", "refs/remotes/%s/%s" % (remote, branch))
        if remote_head != head:
            receipt["status"] = "push_verification_failed"
            receipt["push"] = "unverified"
            write_receipt(repo, receipt)
            raise OpsError(EXIT_REMOTE, "push could not be verified against the remote branch")
        receipt["status"] = "published"
        receipt["push"] = "verified"
        receipt["remote_head"] = remote_head
        if not lease_renew(repo, remote, head):
            receipt["status"] = "published_lease_stale"
            receipt["lease"] = "renew_failed"
            write_receipt(repo, receipt)
            raise OpsError(EXIT_SESSION, "push succeeded but writer lease checkpoint failed")
        receipt["lease"] = "renewed"
    else:
        receipt["status"] = "committed_local_only"
        receipt["push"] = "skipped"
    write_receipt(repo, receipt)
    return receipt


def cmd_watch(args):
    repo = repo_root(args.repo)
    if args.interval <= 0 or args.debounce < 0:
        raise OpsError(EXIT_ERROR, "watch interval must be positive and debounce non-negative")
    lock = acquire_watch_lock(repo)
    try:
        if args.once:
            result = publish_once(repo, args.remote, args.branch, args.push_mode, args.test_command)
            print("watch=%s files=%d" % (result.get("status", "unknown"), result.get("files", 0)))
            if result.get("head"):
                print("head=%s" % result["head"])
            if result.get("push"):
                print("push=%s" % result["push"])
            return EXIT_OK
        ensure_synced(repo, args.remote, args.branch)
        lease_guard(repo, args.remote)
        print("watch=started debounce=%ss interval=%ss push_mode=%s" % (args.debounce, args.interval, args.push_mode))
        last_signature = None
        last_change = time.monotonic()
        failed_signature = None
        while True:
            entries = status_entries(repo)
            signature = worktree_signature(repo, entries) if entries else ""
            now = time.monotonic()
            if signature != last_signature:
                last_signature = signature
                last_change = now
            if signature and signature != failed_signature and (now - last_change) >= args.debounce:
                try:
                    result = publish_once(repo, args.remote, args.branch, args.push_mode, args.test_command)
                except OpsError as exc:
                    failed_signature = signature
                    print("watch=blocked code=%d reason=%s" % (exc.code, exc.message))
                    if exc.code == EXIT_SESSION:
                        return exc.code
                else:
                    failed_signature = None
                    last_signature = None
                    last_change = time.monotonic()
                    print("watch=%s files=%d head=%s push=%s" % (
                        result.get("status", "unknown"),
                        result.get("files", 0),
                        result.get("head", "-"),
                        result.get("push", "-"),
                    ))
            time.sleep(args.interval)
    finally:
        release_watch_lock(repo, lock)


STATUS_FA = {
    "accepted": "پذیرفته",
    "pending": "در انتظار",
    "working": "در حال انجام",
    "blocked": "مسدود",
}


def load_plan(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise OpsError(EXIT_ERROR, "plan-status file is missing") from exc
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise OpsError(EXIT_ERROR, "plan-status file is not valid UTF-8 JSON") from exc
    validate_plan(data)
    return data


def validate_plan(data):
    if not isinstance(data, dict):
        raise OpsError(EXIT_ERROR, "plan-status root is not an object")
    phases = data.get("phases")
    if not isinstance(phases, list) or len(phases) != 12:
        raise OpsError(EXIT_ERROR, "plan-status must contain exactly 12 phases")
    seen = set()
    total = 0
    accepted = 0
    for phase in phases:
        if not isinstance(phase, dict):
            raise OpsError(EXIT_ERROR, "plan phase is not an object")
        rows = phase.get("rows")
        if not isinstance(rows, list):
            raise OpsError(EXIT_ERROR, "plan phase rows are missing")
        if phase.get("row_count") != len(rows):
            raise OpsError(EXIT_ERROR, "plan phase row_count does not match rows")
        for row in rows:
            if not isinstance(row, dict):
                raise OpsError(EXIT_ERROR, "plan row is not an object")
            row_id = row.get("id")
            status = row.get("status")
            if not isinstance(row_id, str) or not row_id or row_id in seen:
                raise OpsError(EXIT_ERROR, "plan row id is missing or duplicated")
            if status not in STATUS_FA:
                raise OpsError(EXIT_ERROR, "plan row has an unknown status")
            seen.add(row_id)
            total += 1
            if status == "accepted":
                accepted += 1
    roles = {"zn-product", "zn-architect", "zn-backend", "zn-frontend", "zn-qa", "zn-platform"}
    external = {"P0-12", "P0-18", "P1-14"}
    if [phase.get("id") for phase in phases] != ["P%d" % i for i in range(12)]:
        raise OpsError(EXIT_ERROR, "phase order changed")
    for phase in phases:
        pid = phase["id"]
        rows = phase["rows"]
        count = sum(r["status"] == "accepted" for r in rows)
        if (phase.get("accepted") != count or phase.get("pending") != len(rows) - count
                or data.get("phase_counts", {}).get(pid) != len(rows)):
            raise OpsError(EXIT_ERROR, "stale phase counts: " + pid)
        for row in rows:
            expected = "P11" if row["id"] in external else row["id"].partition("-")[0]
            if expected != pid or row.get("role") not in roles:
                raise OpsError(EXIT_ERROR, "invalid routing: " + row["id"])
            if row["status"] == "accepted" and not row.get("receipt"):
                raise OpsError(EXIT_ERROR, "missing acceptance receipt: " + row["id"])
    if not external <= seen:
        raise OpsError(EXIT_ERROR, "missing transferred row")
    if total != data.get("total"):
        raise OpsError(EXIT_ERROR, "plan total does not match row count")
    if accepted != data.get("accepted"):
        raise OpsError(EXIT_ERROR, "plan accepted count does not match rows")
    if total - accepted != data.get("pending"):
        raise OpsError(EXIT_ERROR, "plan pending count does not match rows")
    if total != 118:
        raise OpsError(EXIT_ERROR, "plan must contain exactly 118 rows")


def parse_blockers(path):
    target = Path(path)
    if not target.is_file():
        return []
    blockers = []
    for line in target.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| G-"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 4:
            continue
        gap_id, item, impact = cells[0], cells[1], cells[2]
        if not re.search(r"\b(?:block|blocks|blocked|cannot start|hard gate)\b", impact + " " + item, re.IGNORECASE):
            continue
        label = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", item)
        label = label.replace("**", "")
        label = label.split(". ")[0]
        if len(label) > 180:
            label = label[:177] + "..."
        blockers.append((gap_id, label))
    return blockers


def short_sha(value):
    return value[:12] if value else "نامشخص"


def local_version(repo):
    try:
        sha = git_text(repo, "rev-parse", "HEAD")
        dirty = bool(git_text(repo, "status", "--porcelain=v1"))
        return short_sha(sha), "آلوده" if dirty else "پاک", sha
    except OpsError:
        return "نامشخص", "نامشخص", ""


def github_version(repo, offline=False):
    if not offline:
        try:
            proc = run(["git", "-C", str(repo), "ls-remote", "--heads", "origin", "main"], timeout=5)
        except OpsError:
            proc = None
        if proc is not None and proc.returncode == 0:
            line = proc.stdout.decode("utf-8", "replace").strip().splitlines()
            if line:
                value = line[0].split()[0]
                if re.fullmatch(r"[0-9a-f]{40}", value):
                    return short_sha(value), "زنده", value
    try:
        value = git_text(repo, "rev-parse", "--verify", "refs/remotes/origin/main")
        return short_sha(value), "آخرین fetch محلی", value
    except OpsError:
        return "نامشخص", "در دسترس نیست", ""


def render_dashboard(repo, data, blockers, offline=False):
    phases = data["phases"]
    total = data["total"]
    accepted = data["accepted"]
    pending = data["pending"]
    percent = (accepted * 100.0 / total) if total else 0.0
    local_rows = [row for phase in phases if phase["id"] in {"P0", "P1", "P2", "P3"} for row in phase["rows"]]
    local_accepted = sum(row["status"] == "accepted" for row in local_rows)
    active_phase = data.get("active_phase") or phases[0]["id"]
    current = None
    for phase in phases:
        if phase["id"] == active_phase:
            for row in phase["rows"]:
                if row["status"] != "accepted":
                    current = row
                    break
    if current is None:
        for phase in phases:
            for row in phase["rows"]:
                if row["status"] != "accepted":
                    current = row
                    break
            if current:
                break
    local_sha, local_state, local_full = local_version(repo)
    github_sha, github_state, github_full = github_version(repo, offline)
    generated = utc_now()
    plan_snapshot = data.get("snapshot_date", "نامشخص")

    def esc(value):
        return (
            str(value)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&#39;")
        )

    out = []
    out.append('<!doctype html>')
    out.append('<html lang="fa" dir="rtl">')
    out.append('<head>')
    out.append('<meta charset="utf-8">')
    out.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    out.append('<title>داشبورد پیشرفت ZeeNet V5</title>')
    out.append(
        '<style>'
        '@page{size:A4;margin:10mm}'
        '*{box-sizing:border-box}'
        'body{margin:0;background:#eef2f6;color:#17212b;font-family:Tahoma,"Segoe UI",Arial,sans-serif;font-size:10.5pt;line-height:1.55}'
        'main{max-width:210mm;margin:0 auto;background:#fff;padding:12mm}'
        'h1{font-size:20pt;margin:0 0 4mm;color:#0f3d5e}'
        'h2{font-size:13pt;margin:7mm 0 2mm;color:#0f3d5e;border-bottom:1px solid #cbd7e2;padding-bottom:1.5mm}'
        '.meta{color:#526170;font-size:9pt;margin:0 0 4mm}'
        '.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:2.5mm;margin:4mm 0}'
        '.card{border:1px solid #cbd7e2;border-radius:3mm;padding:3mm;background:#f8fbfd}'
        '.card span{display:block;color:#526170;font-size:8.5pt}.card strong{display:block;font-size:18pt;color:#0f6b4f}'
        '.card small{color:#526170;font-size:8pt}'
        '.version-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:3mm}'
        '.version{border:1px solid #cbd7e2;border-radius:3mm;padding:3mm;background:#f8fbfd}'
        '.version b{display:block;color:#0f3d5e}.version code{display:block;direction:ltr;text-align:left;font-size:11pt;margin:1mm 0}'
        '.version small{color:#526170}'
        '.notice{border-right:4px solid #b7791f;background:#fffaf0;padding:3mm;margin:3mm 0;border-radius:2mm}'
        '.current{border-right:4px solid #0f6b4f;background:#f0fbf6;padding:3mm;border-radius:2mm}'
        'ul{margin:2mm 0;padding-right:5mm}li{margin:1mm 0}'
        '.phase{break-inside:avoid;margin-top:4mm}'
        'table{width:100%;border-collapse:collapse;font-size:8.5pt}'
        'th,td{border:1px solid #cbd7e2;padding:1.5mm;vertical-align:top}'
        'th{background:#eaf1f7;color:#0f3d5e;text-align:right}'
        'td.id{white-space:nowrap;direction:ltr;text-align:center;width:18mm}'
        'td.status{white-space:nowrap;width:22mm}'
        '.accepted td.status{color:#0f6b4f;font-weight:bold}.pending td.status{color:#8a5a00}.blocked td.status{color:#a61b1b}'
        'input[type=checkbox]{width:4mm;height:4mm}'
        '.no-print{display:inline-block;margin:3mm 0;padding:2mm 4mm;border:0;border-radius:2mm;background:#0f3d5e;color:#fff;cursor:pointer}'
        '@media print{body{background:#fff}main{max-width:none;padding:0}.no-print{display:none}.phase{break-inside:avoid}table{font-size:8pt}}'
        '</style>'
    )
    out.append('</head>')
    out.append('<body><main>')
    out.append('<h1>داشبورد پیشرفت پروژه ZeeNet V5</h1>')
    out.append('<p class="meta">تولید خودکار از <code>docs/07-plan/plan-status.json</code> — تاریخ snapshot: %s — تولید: %s</p>' % (esc(plan_snapshot), esc(generated)))
    out.append('<button class="no-print" onclick="window.print()">چاپ A4</button>')
    out.append('<div class="cards">')
    out.append('<div class="card" data-card="progress"><span>پیشرفت رسمی کل پروژه</span><strong>%.2f%%</strong><small>%d از %d ردیف</small></div>' % (percent, accepted, total))
    if local_rows:
        out.append('<div class="card" data-card="local-progress"><span>پیشرفت مأموریت محلی P0 تا P3</span><strong>%.2f%%</strong><small>%d از %d ردیف پذیرفته‌شده</small></div>' % (100.0 * local_accepted / len(local_rows), local_accepted, len(local_rows)))
    out.append('<div class="card" data-card="phases"><span>فازها</span><strong>%d</strong><small>۱۲ فاز برنامه</small></div>' % len(phases))
    out.append('<div class="card" data-card="pending"><span>در انتظار</span><strong>%d</strong><small>ردیف‌های باقی‌مانده</small></div>' % pending)
    out.append('<div class="card" data-card="blockers"><span>موانع</span><strong>%d</strong><small>موانع مستند باز</small></div>' % len(blockers))
    out.append('</div>')
    out.append('<section data-section="versions"><h2>نسخه‌ها (تفکیک‌شده)</h2><div class="version-grid">')
    out.append('<div class="version" data-version="local"><b>نسخه محلی</b><code>%s</code><small>%s — شاخه: main</small></div>' % (esc(local_sha), esc(local_state)))
    out.append('<div class="version" data-version="github"><b>نسخه GitHub</b><code>%s</code><small>%s</small></div>' % (esc(github_sha), esc(github_state)))
    out.append('<div class="version" data-version="vps" data-version-status="unknown"><b>نسخه VPS</b><code>Unknown</code><small>نامشخص — بدون استقرار واقعی؛ مقدار ساختگی ثبت نمی‌شود</small></div>')
    out.append('</div></section>')
    if current:
        out.append('<section data-section="current" data-current-task="%s"><h2>وظیفه جاری</h2><div class="current"><b>%s</b> — %s<br><small>نقش: %s — وضعیت: %s</small></div></section>' % (
            esc(current.get("id", "")),
            esc(current.get("id", "")),
            esc(current.get("task", "")),
            esc(current.get("role", "")),
            esc(STATUS_FA.get(current.get("status"), current.get("status", ""))),
        ))
    else:
        out.append('<section data-section="current" data-current-task="none"><h2>وظیفه جاری</h2><div class="notice">همه ردیف‌ها پذیرفته شده‌اند.</div></section>')
    gate = data.get("development_gate") or {}
    if gate:
        gate_status = STATUS_FA.get(gate.get("status"), gate.get("status", ""))
        approval = STATUS_FA.get(gate.get("owner_approval"), gate.get("owner_approval", ""))
        review = STATUS_FA.get(gate.get("independent_review"), gate.get("independent_review", ""))
        out.append('<section data-section="development-gate" data-gate-id="%s" data-gate-status="%s" data-owner-approval="%s" data-independent-review="%s">' % (
            esc(gate.get("id", "")),
            esc(gate.get("status", "")),
            esc(gate.get("owner_approval", "")),
            esc(gate.get("independent_review", "")),
        ))
        out.append('<h2>دروازه آمادگی توسعه محلی P0</h2>')
        out.append('<div class="notice"><b>%s — %s</b><br><small>وضعیت دروازه: %s — تأیید مالک: %s — بازبینی مستقل: %s</small></div>' % (
            esc(gate.get("id", "")),
            esc(gate.get("title", "")),
            esc(gate_status),
            esc(approval),
            esc(review),
        ))
        out.append('<p><b>دامنه:</b> %s</p>' % esc(gate.get("scope", "")))
        out.append('<p><b>معیارهای پذیرش:</b></p><ul>')
        for item in gate.get("criteria", []):
            out.append('<li>%s</li>' % esc(item))
        out.append('</ul>')
        deferred = gate.get("deferred_external_gates", [])
        if deferred:
            out.append('<p><b>گیت‌های خارجی به‌تعویق‌افتاده (بدون ادعای انجام):</b></p><ul>')
            for item in deferred:
                out.append('<li>%s</li>' % esc(item))
            out.append('</ul>')
        out.append('<p><b>اقدام بعدی:</b> %s</p>' % esc(gate.get("next_action", "")))
        if gate.get("status") == "accepted":
            out.append('<p class="notice">دروازه P0-LDG-01 پذیرفته شده است؛ P1 در دامنه توسعه محلی Docker آغاز شده و ردیف‌های P1 تا ثبت شواهد و رسید پذیرفته نمی‌شوند.</p>')
        else:
            out.append('<p class="notice">P1 تا ثبت PASS بازبینی مستقل دروازه P0-LDG-01 آغاز نمی‌شود.</p>')
        out.append('</section>')
    out.append('<section data-section="blockers" data-blocker-count="%d"><h2>موانع</h2>' % len(blockers))
    if blockers:
        out.append('<div class="notice"><ul>')
        for gap_id, label in blockers:
            out.append('<li><b>%s</b> — %s</li>' % (esc(gap_id), esc(label)))
        out.append('</ul></div>')
    else:
        out.append('<div class="notice">موانع مستندشده‌ای در منبع موانع یافت نشد؛ ردیف‌های blocked در plan-status: %s</div>' % esc(data.get("blocked", 0)))
    out.append('</section>')
    out.append('<section><h2>چک‌لیست ۱۲ فاز و ۱۱۸ وظیفه</h2>')
    for phase in phases:
        rows = phase["rows"]
        phase_accepted = sum(1 for row in rows if row["status"] == "accepted")
        out.append('<section class="phase" data-phase="%s">' % esc(phase["id"]))
        out.append('<h3>%s — %s <small>(%d/%d پذیرفته)</small></h3>' % (
            esc(phase["id"]),
            esc(phase.get("title", "")),
            phase_accepted,
            len(rows),
        ))
        out.append('<table><thead><tr><th>✓</th><th>شناسه</th><th>وظیفه</th><th>نقش</th><th>وضعیت</th></tr></thead><tbody>')
        for row in rows:
            status = row.get("status", "pending")
            checked = " checked" if status == "accepted" else ""
            out.append('<tr data-row="%s" class="%s"><td><input type="checkbox" disabled%s></td><td class="id">%s</td><td>%s</td><td>%s</td><td class="status">%s</td></tr>' % (
                esc(row.get("id", "")),
                esc(status),
                checked,
                esc(row.get("id", "")),
                esc(row.get("task", "")),
                esc(row.get("role", "")),
                esc(STATUS_FA.get(status, status)),
            ))
        out.append('</tbody></table></section>')
    out.append('</section>')
    out.append('<p class="meta">این فایل مشتق‌شده و محلی است؛ منبع وضعیت فقط <code>plan-status.json</code> است و فایل وضعیت موازی ایجاد نمی‌شود. خروجی پیش‌فرض در <code>.zeenet/local/dashboard/</code> و خارج از Git است.</p>')
    out.append('</main></body></html>')
    return "\n".join(out) + "\n", {
        "percent": percent,
        "phases": len(phases),
        "tasks": total,
        "accepted": accepted,
        "pending": pending,
        "current": current.get("id") if current else None,
        "blockers": len(blockers),
        "local": local_sha,
        "github": github_sha,
        "github_source": github_state,
        "vps": "unknown",
    }


def generate_dashboard(repo, plan_path, gaps_path, output_path, offline=False):
    data = load_plan(plan_path)
    blockers = parse_blockers(gaps_path)
    html, summary = render_dashboard(repo, data, blockers, offline=offline)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + ".tmp")
    with open(temp, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(html)
    os.replace(temp, output)
    summary["output"] = str(output)
    return summary


def print_dashboard_summary(summary):
    print(
        "dashboard=generated path=%s phases=%d tasks=%d accepted=%d pending=%d progress=%.2f%% current=%s blockers=%d local=%s github=%s vps=%s"
        % (
            summary["output"],
            summary["phases"],
            summary["tasks"],
            summary["accepted"],
            summary["pending"],
            summary["percent"],
            summary["current"] or "none",
            summary["blockers"],
            summary["local"],
            summary["github"],
            summary["vps"],
        )
    )


def cmd_dashboard(args):
    if args.interval <= 0:
        raise OpsError(EXIT_ERROR, "dashboard watch interval must be positive")
    repo = repo_root(args.repo)
    plan = Path(args.plan) if args.plan else repo / "docs/07-plan/plan-status.json"
    gaps = Path(args.gaps) if args.gaps else repo / "docs/00-governance/gaps-and-missing-items.md"
    output = Path(args.output) if args.output else repo / DASHBOARD_DIR / "index.html"
    summary = generate_dashboard(repo, plan, gaps, output, offline=args.offline)
    print_dashboard_summary(summary)
    if not args.watch:
        return EXIT_OK
    try:
        last_stat = (plan.stat().st_mtime_ns, plan.stat().st_size)
    except OSError:
        raise OpsError(EXIT_ERROR, "plan-status file is not readable")
    started = time.monotonic()
    print("dashboard=watching path=%s interval=%ss" % (output, args.interval))
    while True:
        if args.max_seconds is not None and (time.monotonic() - started) >= args.max_seconds:
            return EXIT_OK
        time.sleep(args.interval)
        try:
            current_stat = (plan.stat().st_mtime_ns, plan.stat().st_size)
        except OSError:
            continue
        if current_stat != last_stat:
            last_stat = current_stat
            summary = generate_dashboard(repo, plan, gaps, output, offline=args.offline)
            print_dashboard_summary(summary)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="zn_ops.py",
        description="ZeeNet V5 local watcher, safety scan, and A4 progress dashboard (P0-08/P0-09/P0-10 independent subset).",
    )
    parser.add_argument("--repo", default=".", help="Git repository path (default: current repository)")
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="Scan candidate files for secrets and sensitive data")
    scan.add_argument("--all", action="store_true", help="Scan all tracked files plus current worktree changes")
    scan.add_argument("--staged", action="store_true", help="Scan only staged files")
    scan.set_defaults(func=cmd_scan)

    watch = sub.add_parser("watch", help="Watch, validate, test, scan, commit, and push valid changes")
    watch.add_argument("--once", action="store_true", help="Run one publication gate now instead of watching")
    watch.add_argument("--remote", default="origin", help="Git remote name (default: origin)")
    watch.add_argument("--branch", default="main", help="Protected publication branch (default: main)")
    watch.add_argument("--debounce", type=float, default=15.0, help="Seconds of quiet before publication (default: 15)")
    watch.add_argument("--interval", type=float, default=0.5, help="Polling interval in seconds (default: 0.5)")
    watch.add_argument("--push-mode", choices=("direct", "none"), default="direct", help="Fast-forward push or commit locally only")
    watch.add_argument("--test-command", help="Trusted additional command after mandatory affected tests (local use)")
    watch.set_defaults(func=cmd_watch)

    dashboard = sub.add_parser("dashboard", help="Generate the Persian A4 dashboard from plan-status.json")
    dashboard.add_argument("--plan", help="Path to plan-status.json")
    dashboard.add_argument("--gaps", help="Path to the canonical blocker register")
    dashboard.add_argument("--output", help="Output HTML path (default: .zeenet/local/dashboard/index.html)")
    dashboard.add_argument("--offline", action="store_true", help="Do not query the remote; use local origin/main ref")
    dashboard.add_argument("--watch", action="store_true", help="Regenerate whenever plan-status.json changes")
    dashboard.add_argument("--interval", type=float, default=1.0, help="Dashboard watch polling interval (default: 1.0)")
    dashboard.add_argument("--max-seconds", type=float, default=None, help="Stop dashboard watch after this many seconds")
    dashboard.set_defaults(func=cmd_dashboard)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except OpsError as exc:
        print("ERROR[%d]: %s" % (exc.code, exc.message), file=sys.stderr)
        return exc.code
    except KeyboardInterrupt:
        return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
