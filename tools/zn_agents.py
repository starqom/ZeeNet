#!/usr/bin/env python3
"""Deterministic ZeeNet specialist profiles and reversible project-local migration."""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ROLES = ("product", "architect", "backend", "frontend", "qa", "platform")
WRITERS = {"backend", "frontend", "platform"}
RETIRED = {
    "zn-analyst": "zn-product", "zn-product-manager": "zn-product", "zn-prompt": "zn-product",
    "zn-database": "zn-architect", "zn-frontend-qa": "zn-qa", "zn-reviewer": "zn-qa",
    "zn-devops": "zn-platform", "zn-efficiency": "zn-platform", "zn-governance": "zn-platform", "zn-police": "zn-platform",
}
ACTIVE = {f"zn-{role}" for role in ROLES}
CANONICAL = ".opencode/agents"
PROJECT_ROOTS = (".opencode", ".zeenet/local/opencode", ".zeenet/local/opencode/.opencode")
LOCAL_DIRS = tuple(f"{root}/{name}" for root in PROJECT_ROOTS for name in ("agent", "agents", "mode", "modes"))
BACKUP_ROOT = ".zeenet/local/agent-quarantine"


def safe_path(root, relative):
    """Reject traversal, symlinks and Windows junctions before any local access."""
    rel = PurePosixPath(relative)
    if rel.is_absolute() or not rel.parts or ".." in rel.parts or "\\" in relative or ":" in relative:
        raise ValueError("unsafe project-relative path")
    p = root
    for part in rel.parts:
        p = p / part
        if p.is_symlink() or getattr(p, "is_junction", lambda: False)():
            raise ValueError(f"linked local path refused: {relative}")
        if p.exists() and getattr(p.lstat(), "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
            raise ValueError(f"reparse point refused: {relative}")
    try:
        p.resolve().relative_to(root.resolve())
    except ValueError:
        raise ValueError("path escapes project") from None
    return p


def regular(path):
    return stat.S_ISREG(path.lstat().st_mode)


def file_identity(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"non-regular agent path refused: {path.name}")
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def tracked_ancestor(relative, tracked_lower):
    parts = PurePosixPath(relative).parts
    return any("/".join(parts[:i]).casefold() in tracked_lower for i in range(1, len(parts) + 1))


def github_profile(root, role):
    if role not in ROLES:
        raise ValueError("unknown role")
    path = safe_path(root, f".github/agents/zn-{role}.agent.md")
    if not path.is_file() or not regular(path):
        raise ValueError(f"canonical profile missing: zn-{role}")
    text = path.read_text(encoding="utf-8")
    match = re.fullmatch(r"---\nname: (zn-[a-z]+)\ndescription: ([^\n]+)\ntools: \[([^\n]+)\]\n---\n(.+)", text, re.S)
    if not match:
        raise ValueError(f"invalid canonical profile format: zn-{role}")
    name, description, tools, body = match.groups()
    expected = ["read", "search", "edit", "execute"] if role in WRITERS else ["read", "search"]
    if name != f"zn-{role}" or [x.strip() for x in tools.split(",")] != expected or f"Role key: {role}." not in body:
        raise ValueError(f"canonical role/tool mismatch: zn-{role}")
    return description, body.rstrip() + "\n"


def render_opencode(root, role):
    """V1 permission syntax is supported by current V2 migration compatibility."""
    desc, body = github_profile(root, role)
    effect = "ask" if role in WRITERS else "deny"
    return (
        "---\n"
        f"description: {json.dumps(desc, ensure_ascii=False)}\n"
        "mode: subagent\n"
        "permission:\n"
        '  "*": ask\n'
        "  read:\n"
        '    "*": allow\n'
        '    ".env*": deny\n'
        '    "**/.env*": deny\n'
        '    "**/secrets/**": deny\n'
        '    "**/credentials/**": deny\n'
        '    ".zeenet/local/**": deny\n'
        '    "**/.zeenet/local/**": deny\n'
        '    "**/*.pem": deny\n'
        '    "**/*.key": deny\n'
        '    "**/auth.json": deny\n'
        '    "**/storage/logs/**": deny\n'
        "  glob: allow\n"
        "  grep: ask\n"
        f"  edit: {effect}\n"
        f"  bash: {effect}\n"
        "  task: deny\n"
        "  external_directory: deny\n"
        "---\n"
        "<!-- Generated from .github/agents by tools/zn_agents.py; do not edit independently. -->\n"
        + body
    )


def verify_profiles(root):
    import zn_context
    if set(ROLES) != set(zn_context.ROLES):
        raise ValueError("agent registry and context router disagree")
    for role in ROLES:
        path = safe_path(root, f"{CANONICAL}/zn-{role}.md")
        if not path.is_file() or not regular(path):
            raise ValueError(f"OpenCode profile missing: zn-{role}")
        if path.read_text(encoding="utf-8") != render_opencode(root, role):
            raise ValueError(f"OpenCode profile drift: zn-{role}")


def tracked_paths(root):
    result = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"], check=True, capture_output=True, text=True)
    if Path(result.stdout.strip()).resolve() != root.resolve():
        raise ValueError("run from the ZeeNet checkout root")
    raw = subprocess.check_output(["git", "-C", str(root), "ls-files", "-z"])
    return {path.decode("utf-8", errors="surrogateescape") for path in raw.split(b"\0") if path}


def audit_local(root):
    """Only direct known ZeeNet paths are inspected; no global or config contents."""
    candidates, unknown = [], []
    for rel_dir in LOCAL_DIRS:
        directory = safe_path(root, rel_dir)
        if not directory.exists():
            continue
        if not directory.is_dir():
            raise ValueError(f"local agent directory is not a directory: {rel_dir}")
        for p in sorted(directory.iterdir(), key=lambda x: x.name.casefold()):
            if p.suffix.lower() != ".md" or not p.stem.lower().startswith("zn-"):
                continue
            name = p.stem.casefold()
            relative = f"{rel_dir}/{p.name}"
            if rel_dir == CANONICAL and name in ACTIVE and p.name == name + ".md":
                if p.read_text(encoding="utf-8") == render_opencode(root, name.removeprefix("zn-")):
                    continue
            if name in RETIRED or name in ACTIVE:
                safe_path(root, relative)
                candidates.append({"path": relative, "replacement": RETIRED.get(name, name),
                                   "identity": file_identity(p)})
            else:
                unknown.append(relative)
    configs = []
    for base in ("", *PROJECT_ROOTS):
        for filename in ("opencode.json", "opencode.jsonc"):
            rel = f"{base}/{filename}" if base else filename
            if safe_path(root, rel).exists():
                configs.append(rel)
    return {"canonical_roles": sorted(ACTIVE), "candidates": candidates, "unknown": unknown,
            "project_config_overrides_not_read": configs, "global_and_runtime_agents": "NOT CHECKED"}


def quarantine(root, candidates, tracked):
    """Move only a fresh allowlist plan to a unique ignored backup; never overwrite."""
    if candidates != audit_local(root)["candidates"]:
        raise ValueError("local migration plan changed; audit again")
    tracked_lower = {p.casefold() for p in tracked}
    if any(tracked_ancestor(item["path"], tracked_lower) for item in candidates):
        raise ValueError("tracked legacy file refused; change it through a reviewed PR")
    if not candidates:
        return None
    if tracked_ancestor(BACKUP_ROOT, tracked_lower) or any(p.startswith(BACKUP_ROOT.casefold() + "/") for p in tracked_lower):
        raise ValueError("backup location contains tracked files")
    base = safe_path(root, BACKUP_ROOT)
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    backup = Path(tempfile.mkdtemp(prefix="migration-", dir=base))
    (backup / "plan.json").write_text(json.dumps({"planned": candidates}, indent=2) + "\n", encoding="utf-8")
    moved = []
    try:
        for item in candidates:
            src = safe_path(root, item["path"])
            if file_identity(src) != item["identity"]:
                raise ValueError("legacy path changed since audit")
            dest = backup / item["path"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists() or dest.is_symlink():
                raise ValueError("backup destination already exists")
            src.rename(dest)
            moved.append(item)
        (backup / "manifest.json").write_text(json.dumps({"moved": moved}, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError):
        for item in reversed(moved):
            src = safe_path(root, item["path"])
            if src.exists():
                raise ValueError("rollback requires manual recovery from local quarantine")
            (backup / item["path"]).rename(src)
        raise
    return backup


def check_tracked(root, tracked):
    expected = {f".github/agents/zn-{r}.agent.md" for r in ROLES} | {f"{CANONICAL}/zn-{r}.md" for r in ROLES}
    registered = {p for p in tracked if (p.startswith(".github/agents/zn-") and p.endswith(".agent.md")) or (p.startswith(CANONICAL + "/zn-") and p.endswith(".md"))}
    if expected != registered:
        raise ValueError("tracked specialist profile set is not exactly six per runtime")
    if any(p.startswith(tuple(d + "/" for d in LOCAL_DIRS if d != CANONICAL)) and Path(p).name.casefold().startswith("zn-") for p in tracked):
        raise ValueError("tracked legacy specialist definition exists")
    verify_profiles(root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    subs.add_parser("check", help="check tracked generated definitions and role registry")
    subs.add_parser("audit", help="inspect project-local migration paths without writing")
    render = subs.add_parser("render", help="print generated OpenCode profile")
    render.add_argument("role", choices=ROLES)
    migrate = subs.add_parser("migrate", help="audit by default; move known untracked files only with --apply")
    migrate.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "render":
            print(render_opencode(ROOT, args.role), end="")
            return 0
        tracked = tracked_paths(ROOT)
        check_tracked(ROOT, tracked)
        if args.command == "check":
            print("PASS six canonical GitHub and OpenCode specialist profiles; runtime NOT CHECKED")
            return 0
        result = audit_local(ROOT)
        if args.command == "migrate" and args.apply:
            if subprocess.run(["git", "-C", str(ROOT), "check-ignore", "--no-index", BACKUP_ROOT + "/probe"], capture_output=True).returncode != 0:
                raise ValueError("local quarantine is not ignored by Git")
            backup = quarantine(ROOT, result["candidates"], tracked_paths(ROOT))
            result["quarantine"] = backup.relative_to(ROOT).as_posix() if backup else None
            result["remaining"] = audit_local(ROOT)["candidates"]
        print(json.dumps(result, indent=2))
        return 0
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print(f"FAIL agent registry/migration: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
