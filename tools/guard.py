"""Public Git boundary. Inspect immutable blobs independently of ignore rules."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import unicodedata


MAX_FILE, MAX_TREE = 4_000_000, 96 * 1024 * 1024
ROOT_FILES = set("""
.gitignore .gitattributes .env.example opencode.json review_check.py Start-ZeeNet.cmd
Open-ZeeNet-Checklist.cmd README.md README_FA.md AGENTS.md CLAUDE.md DECISIONS.md
CHANGELOG.md HANDOFF.md NEXT_TASK.md BLOCKERS.md PROJECT_STATE.json PROGRESS.html
ZeeNet_Phase_Checklist_FA.md ZeeNet_P0_P1_FA.md ZeeNet_Start_FA.md
""".split())
VENDOR = ".agents/skills/unslop/"
# Exact files from the Unslop installation, including the five reference images.
PINS = {
    "LICENSE": "da6ab6cc8f333d7e89a99812866df8f24374d47c",
    "SKILL.md": "aa7d9af98332b4fc088a63d074d50b5a90e815af",
    "agents/openai.yaml": "cfecf69e9d784ae3b2edee8efc4a20eb4eb89370",
    "references/cjk.md": "98602df16c5ad1c3c0035d6a5c81e3258c59a0ed",
    "references/effects.md": "d40f9e23d37ec28a53fc2987768156967ccbaa21",
    "references/refs.md": "e6c23aa433b9ef191a75f16a65ce1b4b1a2a8505",
    "references/refs/beacon-engraving.webp": "cf8af41fa080808a3f715e8f3d7d58ea789abd1e",
    "references/refs/meadow-3d.webp": "d8284c8d16fb3fd5f4436adbb04e8119819e36f1",
    "references/refs/story-dashboard-frames.webp": "b9a08721f366269b234727d4f6eddc403a85fc21",
    "references/refs/unslop-dashboard-after.webp": "9836639938830aac335963b8d1536178bc107fce",
    "references/refs/unslop-hero-after.webp": "ad9059318bd3ca85b008a622090f495ad42cf12e",
    "references/rtl.md": "4e635e70aaa5b862b92c121124316e75ee71a7af",
    "references/signs.md": "7b6ab40d8684a63c2156ed6910abcc960cf29c42",
    "references/tokens.md": "3d0459a464e6cde9fcf66e27e2c16f41b771b244",
    "references/visuals.md": "d7e89c14ddc675def22a46435ef1f2053d8d9362",
    "scripts/snapshot.mjs": "e30badcde225bdfc017bc7c342f8fd04fdf88131",
    "scripts/story-path.mjs": "3d25b67709ce958e7d85345d3d34b9dc40229dc8",
    "scripts/story.mjs": "ce0f3d3b6cef9dfaf6a0cd66e7d3814d4dc46507",
}
ASSETS = {".png", ".jpg", ".jpeg", ".ico", ".webp", ".avif", ".woff", ".woff2", ".ttf"}
WEB = ASSETS | {".ts", ".tsx", ".js", ".jsx", ".cjs", ".mjs", ".css", ".svg", ".yaml",
                ".yml", ".json", ".html", ".md", ".txt", ".mts", ".webmanifest"}
DENIED = set("""
.git .ssh .npmrc .netrc .pypirc .git-credentials .venv venv node_modules .cache private
secrets backups release media exports logs __pycache__ .zeenet-local .envrc dist .local
coverage test-results playwright-report id_rsa id_ed25519 review.draft.json
""".split())
PRIVATE_EXT = re.compile(
    r"(?:^|\.)(?:key|pem|crt|kdbx|pfx|p12|jks|keystore|log|jsonl|zip|tar|gz|tgz|rar|bak|tmp|"
    r"csv|tsv|db|bundle|sql|dump|sqlite\d*|xlsx?|local|secret|credentials?)(?:\.|$)")
WINDOWS = re.compile(r"(?:con|prn|aux|nul|com[0-9]|lpt[0-9])(?:\.|$)", re.I)
SECRETS = [re.compile(s, re.I) for s in (
    r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----",
    r"\b(?:gh[pousr]_[a-z0-9]{24,}|github_pat_[a-z0-9_]{32,}|sk-[a-z0-9_-]{20,}|AKIA[A-Z0-9]{16})",
    r"\bbearer[ \t]+[a-z0-9._~+/-]{12,}",
    r"""\b(?:postgres(?:ql)?|https?|ftps?|mysql)://[^\s/@:'"]+:[^\s/@'"]+@""",
    r"(?<![\w])(?:\+98|0098|0)9\d{9}(?![\w])",
    r"""(?<![\w])(?:[a-z0-9]+_)*(?:api[_-]?key|secret(?:_key)?|password|pgpassword|token|ftp_pass|access_key|database_url)["']?[ \t]*[:=][ \t]*(["'])(?![ \t]+\+)[^"'\r\n{}$]{8,}\1""",
    r"""(?m)^[ \t]*(?:export[ \t]+)?(?:[a-z0-9]+_)*(?:api[_-]?key|secret(?:_key)?|password|pgpassword|token|ftp_pass|access_key|database_url)[ \t]*[:=][ \t]*[a-z0-9_+/=-]{10,}[ \t]*(?:#.*)?$""",
)]
EMPTY_KEYS = {"ZN_FTP_PASS", "ZN_FTP_USER", "ZN_FTP_HOST", "ZN_HEALTH_URL", "ZN_USER",
              "DATABASE_URL", "ZN_PG_DUMP_URL", "DJANGO_SECRET_KEY"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def git(root, *args, data=b""):
    try:
        proc = subprocess.run(
            ["git", "--no-replace-objects", "-c", "core.fsmonitor=false", *args],
            cwd=root, input=data, capture_output=True, timeout=90,
            env={**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1"})
    except (OSError, subprocess.SubprocessError):
        raise ValueError("Cannot read Git snapshot") from None
    require(proc.returncode == 0, "Git snapshot failed")
    return proc.stdout


def changes(root: Path) -> list[str]:
    """Renames appear as both old and new names, including non-ASCII paths."""
    raw = git(root, "status", "--porcelain=v1", "--no-renames", "-z",
              "--untracked-files=all", "--ignore-submodules=none")
    try:
        return sorted({line[3:].decode() for line in raw.split(b"\0") if line})
    except UnicodeError:
        raise ValueError("Invalid UTF-8 path") from None


def allowed(name):
    parts = name.split("/")
    if (re.search(r'[<>:"|?*\\]', name) or not name.replace("\u200c", "").isprintable()
            or any(not p or p.strip() != p or p.endswith(".") or WINDOWS.match(p)
                   or p.casefold() in DENIED for p in parts)):
        return False
    if name in ROOT_FILES:
        return True
    if len(parts) < 2 or any(PRIVATE_EXT.search(p.casefold()) or
                             p.casefold().startswith((".env", "credentials", "service-account",
                                                       ".zn-", "id_rsa.", "id_ed25519.")) for p in parts):
        return False
    ext = Path(name).suffix.casefold()
    if name.startswith(VENDOR):
        return name[len(VENDOR):] in PINS
    if parts[0] == ".agents":
        return name == ".agents/skills/zn-shadcn-admin-enforcer/SKILL.md"
    if parts[0] == ".opencode":
        return len(parts) == 3 and parts[1] in {"agents", "commands"} and ext == ".md"
    if parts[0] == ".zeenet":
        if len(parts) == 2:
            return ext == ".md"
        return len(parts) == 3 and ext in {
            "state": {".json"}, "template": {".json"}, "prompts": {".md"},
            "reports": {".json", ".md", ".txt"}, "checklist": {".md", ".in"}
        }.get(parts[1], set())
    if parts[0] == "web":
        return ext in WEB or parts[-1] in {"LICENSE", ".gitignore", ".prettierignore",
                                           ".editorconfig", ".prettierrc"}
    return ext in {
        "tools": {".py", ".md", ".sh", ".cmd", ".txt"},
        "tests": {".py", ".md", ".js", ".mjs"},
        "docs_addendum": {".md"},
        "backend": {".py", ".txt", ".toml", ".md", ".html"},
    }.get(parts[0], set())


def no_secrets(text):
    text=text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩","01234567890123456789"))
    phone=r"(?<![\w])(?:\+98|0098|0)[ \t\u00a0\u200c-]*9(?:[ \t\u00a0\u200c-]*\d){9}(?![\w])"
    require(not re.search(phone,text),"P01 possible private value")
    require(not any(rx.search(text) for rx in SECRETS), "P01 possible private value")


def strict_json(text):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "Duplicate JSON key")
        return obj

    def reject(_):
        raise ValueError("Invalid JSON number")

    try:
        obj = json.loads(text, object_pairs_hook=unique, parse_constant=reject)
        no_secrets(json.dumps(obj, ensure_ascii=False))
        return obj
    except (ValueError, RecursionError):
        raise ValueError("Invalid or sensitive JSON") from None


def check_text(name, data):
    try:
        text = data.decode("utf-8-sig")
    except UnicodeError:
        raise ValueError("Invalid UTF-8") from None
    require(not re.search(r"[\x00-\x08\x0b\x0e-\x1f\x7f]", text), "Unexpected binary content")
    no_secrets(text)
    if name == ".env.example":
        for line in text.splitlines():
            if line.strip() and not line.lstrip().startswith("#"):
                k, sep, v = line.partition("=")
                require(sep and re.fullmatch(r"[A-Z0-9_]+", k.strip()), "Invalid sample setting")
                require(not v.strip() or k.strip() not in EMPTY_KEYS, "Nonempty local placeholder")
    if name.endswith(".py"):
        try:
            compile(data, name, "exec", dont_inherit=True)
        except (SyntaxError, ValueError, RecursionError, UnicodeError):
            raise ValueError("Python syntax error") from None
    if name.endswith(".json"):
        strict_json(text)
    warnings = []
    if name.startswith("backend/"):
        require("FloatField" not in text, "P03 use integer rial")
        require(not re.search(r"""ALLOWED_HOSTS\s*=\s*\[\s*["']\*""", text), "P13 wildcard host")
        if name.endswith((".txt", ".toml")):
            require(not re.search(r"""(?im)^\s*["']?(?:celery|redis|kafka)\b""", text),
                    "P09 unapproved dependency")
    if name.endswith(("/package.json", "/pnpm-lock.yaml")):
        blocked = r"""(?i)\b(?:vite['"@:/^~\s]+(?:7\.1\.11|7\.3\.7)|axios['"@:/^~\s]+1\.12\.2)(?![.\d])"""
        require(not re.search(blocked, text), "P08 blocked dependency version")
    if name.startswith("web/src/") and name.endswith((".ts", ".tsx", ".js", ".jsx")):
        require(not re.search(r"تومان|\btoman\b", text, re.I), "P04 use rial")
        if re.search(r"(?i)amount|rial|price|balance|مبلغ", text):
            warnings.append(re.search(r"(?:parseFloat|Number)\(", text))
        if "/jalali" not in name:
            warnings.append(re.search(r"react-day-picker|ui/calendar", text))
        if re.search(r"features/(customer|portal)/", name):
            require(not re.search(r"(?i)provider", text), "P07 review customer data exposure")
        if "table" in Path(name).name.lower():
            warnings.append(re.search(r"whitespace-normal|break-words|flex-wrap", text))
        warnings.append("console.log(" in text and ".test." not in name)
        warnings.append(len(re.findall(r":\s*any\b", text)) > 3)
    score = 100 - 10 * sum(bool(x) for x in warnings)
    score -= 10 if text.count("\n") >= 600 else 0
    score -= min(15, 5 * len(re.findall(r"\b(?:TO[D]O|FIX[M]E)\b", text)))
    require(score >= 70, "Below project minimum")
    return score


def score(name, data, assets):
    require(allowed(name), "P02 path outside publication policy")
    no_secrets(name)
    require(len(data) <= MAX_FILE, "Oversize blob")
    if name.startswith(VENDOR) or Path(name).suffix.lower() in ASSETS:
        digest = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        if name.startswith(VENDOR):
            require(PINS[name[len(VENDOR):]] == digest, "Unslop source mismatch")
        else:
            require(assets.get(name) == digest, "Unapproved web asset")
        if Path(name).suffix.lower() in ASSETS:
            return 100
    return check_text(name, data)


def approved_assets(raw):
    try:
        if __package__:
            from . import zn_template
        else:
            import zn_template
        files = zn_template.proof(strict_json(raw.decode()))
        return {"web/" + path: key for path, (_, key) in files.items()}
    except (ValueError, ImportError, KeyError, TypeError, IndexError, AttributeError):
        raise ValueError("Invalid or absent template origin") from None


def audit(root: Path, tree: str) -> dict[str, int]:
    """Check all objects of exactly one revision, never the corresponding live files."""
    require(tree == "HEAD" or re.fullmatch("[a-f0-9]{40}(?:[a-f0-9]{24})?", tree), "Expected Git OID")
    entries, seen, size = [], set(), 0
    for entry in git(root, "ls-tree", "--full-tree", "-rlz", tree).split(b"\0"):
        if not entry:
            continue
        meta, raw = entry.split(b"\t", 1)
        mode, kind, oid, length = meta.split()
        require(mode in (b"100644", b"100755") and kind == b"blob", "Link or submodule denied")
        try:
            name = raw.decode()
        except UnicodeError:
            raise ValueError("Invalid path encoding") from None
        key = unicodedata.normalize("NFC", name.casefold())
        require(key not in seen and allowed(name), "Duplicate or denied path")
        seen.add(key)
        size += int(length)
        require(int(length) <= MAX_FILE and size <= MAX_TREE, "Tree exceeds review budget")
        entries.append((name, oid, int(length)))
    require(entries, "Empty Git tree")
    request = b"".join(oid + b"\n" for _, oid, _ in entries)
    batch = git(root, "cat-file", "--batch", data=request)
    offset, contents = 0, {}
    for name, oid, length in entries:
        header = oid + b" blob " + str(length).encode() + b"\n"
        require(batch.startswith(header, offset), "Git batch mismatch")
        offset += len(header)
        contents[name] = batch[offset:offset+length]
        offset += length
        require(batch[offset:offset+1] == b"\n", "Truncated Git blob")
        offset += 1
    require(offset == len(batch), "Unexpected trailing bytes")
    if any(n.startswith(("web/", "backend/", ".zeenet/template/")) for n in contents):
        try:
            phases = strict_json(contents[".zeenet/state/phases.json"].decode())["phases"]
            require(phases[0]["id"] == "P0" and phases[0]["status"] == "done"
                    and phases[1]["id"] == "P1" and phases[1]["status"] in ("active", "done"),
                    "P0 must pass before product work")
        except (KeyError, IndexError, TypeError, UnicodeError):
            raise ValueError("Product phase evidence missing") from None
    base = contents.get(".zeenet/template/base.json")
    assets = approved_assets(base) if base is not None else {}
    return {name: score(name, data, assets) for name, data in contents.items()}


def read_file(root, name):
    path = root / name
    require(path.resolve() == path, "Linked path")
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    require(stat.S_ISREG(info.st_mode) and info.st_size <= MAX_FILE, "File type or size denied")
    with path.open("rb") as stream:
        return stream.read(MAX_FILE + 1)


def score_changes(root: Path, names: list[str]) -> dict[str, int]:
    """Local content-free monitor. One record per observed file, including rejects."""
    root = root.resolve()
    rows, scores, assets = [], {}, None
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    for name in names:
        row = dict(ts=now, path_hash=hashlib.sha256(name.encode()).hexdigest(),
                   status="blocked", score=0, sha256=None,
                   test="path-and-type",reason="unsupported path, size or file type")
        try:
            require(allowed(name), "Path denied")
            data = read_file(root, name)
            if data is None:
                row.update(status="deleted", score=100,reason="allowed deletion")
            else:
                row.update(test="content-policy",reason="invalid or sensitive content, pinned asset mismatch or score below 70")
                row["sha256"] = hashlib.sha256(data).hexdigest()
                if name.startswith("web/") and Path(name).suffix.lower() in ASSETS and assets is None:
                    assets = approved_assets(read_file(root, ".zeenet/template/base.json"))
                if name.endswith(".py"):row.update(test="content-policy+python-compile")
                if name.endswith(".json"):row.update(test="content-policy+strict-json")
                points=score(name, data, assets or {})
                row.update(status="checked", score=points, reason="policy passed" if points==100 else "accepted with code warnings")
            scores[name] = row["score"]
        except (OSError, RuntimeError, ValueError):
            pass
        rows.append(row)
    if rows:
        path = root / ".zeenet/scores/monitor.jsonl"
        try:
            require(path.resolve() == path and not path.is_symlink(), "Unsafe monitor path")
            path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            if path.exists():
                info = path.lstat()
                require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "Unsafe monitor file")
            fd = os.open(path, os.O_APPEND | os.O_CREAT | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as log:
                for row in rows:
                    log.write(json.dumps(row) + "\n")
        except (OSError, RuntimeError):
            raise ValueError("Cannot record monitor evidence") from None
    require(not any(r["status"] == "blocked" for r in rows), "Blocked changes. Review monitor hashes.")
    return scores
