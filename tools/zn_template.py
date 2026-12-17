"""Offline import and review of the pinned ZeeNet UI. No clone, checkout, npm or deployment."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PIN = "0217f8cb73af66f3cbf4141d5e0d00e1c5c30434"
SOURCE = "satnaing/shadcn-admin"
BASE = ".zeenet/template/base.json"
REVIEW = ".zeenet/template/review.json"
GROUPS = ("layout", "header", "sidebar", "dashboard", "table", "theme", "ui")
VIEWS = ("original", "rtl", "result")
SKIP = {"node_modules", "dist", "coverage", ".vite", ".turbo", ".cache", "playwright-report", "test-results"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(p):
    require(p.is_file() and not p.is_symlink(), "Missing or linked: " + p.name)
    return json.loads(p.read_text(encoding="utf-8-sig"))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def oid(kind, data):
    return hashlib.sha1(kind.encode() + b" " + str(len(data)).encode() + b"\0" + data).hexdigest()


def parts(name):
    fields = name.split("/")
    require(all(x not in ("", ".", "..") and x.lower() != ".git" and x == x.rstrip(" .")
                and not re.search(r'[\\:*?"<>|\x00-\x1f]', x) for x in fields),
            "Unsafe source path")
    return fields


def tree_id(files):
    tree = {}
    seen = set()
    for name, (mode, key) in files.items():
        fields = parts(name)
        require(name.casefold() not in seen and mode in ("100644", "100755")
                and re.fullmatch("[0-9a-f]{40}", key), "Unsupported or duplicate file: " + name)
        seen.add(name.casefold())
        parent = tree
        for field in fields[:-1]:
            parent = parent.setdefault(field, {})
        require(fields[-1] not in parent, "File/directory collision")
        parent[fields[-1]] = (mode, key)

    def visit(entries):
        rows = []
        for name, obj in entries.items():
            raw = name.encode("utf-8")
            is_dir = isinstance(obj, dict)
            mode, key = ("40000", visit(obj)) if is_dir else obj
            rows.append((raw + (b"/" if is_dir else b""), mode.encode() + b" " + raw +
                         b"\0" + bytes.fromhex(key)))
        return oid("tree", b"".join(row for _, row in sorted(rows)))
    return visit(tree)


def proof(manifest):
    commit = base64.b64decode(manifest["commit_object"], validate=True)
    require(manifest["repo"] == SOURCE and manifest["commit"] == PIN and oid("commit", commit) == PIN,
            "Reference commit does not match the pinned commit")
    files = manifest["files"]
    require(commit.splitlines()[0] == b"tree " + tree_id(files).encode(), "Source tree proof mismatch")
    for name in ("package.json", "pnpm-lock.yaml", "components.json"):
        require(name in files, "Missing source file " + name)
    require(any(PurePosixPath(n).name.lower().startswith("license") for n in files), "Missing license")
    return files


def origin(repo, target=None):
    repo = Path(repo).resolve(strict=True)
    require(repo.is_dir(), "Provide a local Git directory")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="file",
               GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1")
    cmd = ["git", "--no-replace-objects", "-C", str(repo)]

    def git(*args):
        return subprocess.run(cmd + list(args), env=env, capture_output=True,
                              check=True, timeout=90).stdout

    commit = git("cat-file", "commit", PIN)
    require(oid("commit", commit) == PIN, "Wrong commit bytes")
    files = {}
    for entry in git("ls-tree", "-r", "-z", PIN).split(b"\0"):
        if not entry:
            continue
        head, name = entry.split(b"\t", 1)
        mode, kind, key = head.decode().split()
        require(kind == "blob", "Nested repository is not supported")
        files[name.decode("utf-8")] = [mode, key]
    meta = {"repo": SOURCE, "commit": PIN, "commit_object": base64.b64encode(commit).decode(),
            "files": files}
    proof(meta)
    # Stream objects from the pinned tree, never the user's working directory.
    with subprocess.Popen(cmd + ["cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, env=env) as proc:
        try:
            for name, (mode, key) in files.items():
                proc.stdin.write(key.encode() + b"\n")
                proc.stdin.flush()
                h = proc.stdout.readline().split()
                require(len(h) == 3 and h[:2] == [key.encode(), b"blob"], "Git object unavailable")
                body = proc.stdout.read(int(h[2]))
                require(proc.stdout.read(1) == b"\n" and oid("blob", body) == key, "Blob mismatch: " + name)
                if target is not None:
                    dest = target / name
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with dest.open("xb") as f:
                        f.write(body)
                    if mode == "100755":
                        dest.chmod(0o755)
            proc.stdin.close()
            require(proc.wait(timeout=20) == 0, "Git object read failed")
        finally:
            if proc.poll() is None:
                proc.kill()
    return meta


def phase(root):
    return {i["id"]: i["status"] for i in read(root / ".zeenet/state/phases.json")["phases"]}


def graph_ready(root):
    if __package__:from .graph_check import require_ready
    else:from graph_check import require_ready
    require_ready(root)


def seed(root, repo):
    states = phase(root)
    require(states.get("P0") == "done" and states.get("P1") == "active",
            "Complete P0 and activate P1 before importing the product")
    graph_ready(root)
    web, base = root / "web", root / BASE
    require(not os.path.lexists(web) and not os.path.lexists(base),
            "web/ or base.json already exists. Never overwrite. Review existing work.")
    base.parent.mkdir(parents=True, exist_ok=True)
    require(base.parent.resolve() == base.parent, "Linked destination")
    with tempfile.TemporaryDirectory(dir=root, prefix=".zn-import-") as tmp:
        stage = Path(tmp) / "web"
        manifest = origin(repo, stage)
        require(not os.path.lexists(web), "web/ appeared during import")
        with base.open("x", encoding="utf-8") as file:
            json.dump(manifest, file, sort_keys=True, indent=1)
        try:
            stage.rename(web)
        except Exception:
            base.unlink()
            raise
    return manifest


def scan(root):
    files = proof(read(root / BASE))
    web = root / "web"
    require(web.is_dir() and not web.is_symlink(), "Missing web/ or linked root")
    current = {}
    for parent, folders, names in os.walk(web):
        path = Path(parent)
        folders[:] = [f for f in folders if f not in SKIP]
        for folder in folders:
            require(folder != ".git" and not (path / folder).is_symlink(), "Nested Git or linked directory")
        for name in sorted(names):
            p = path / name
            key = p.relative_to(web).as_posix()
            require(p.is_file() and not p.is_symlink() and name != ".git", "Invalid file: " + key)
            if name.startswith(".env") and name != ".env.example" and key not in files:
                continue
            if (name.endswith((".tsbuildinfo", ".log")) or name == ".DS_Store") and key not in files:
                continue
            current[key] = oid("blob", p.read_bytes())
    original = {k: row[1] for k, row in files.items()}
    delta = {"added": sorted(current.keys() - original.keys()),
             "removed": sorted(original.keys() - current.keys()),
             "changed": sorted(n for n in original.keys() & current.keys() if original[n] != current[n])}
    fingerprint = sha(json.dumps(current, sort_keys=True, separators=(",", ":")).encode())
    return original, current, delta, fingerprint


def versions(web):
    pkg = read(web / "package.json")
    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    lock = (web / "pnpm-lock.yaml").read_text(encoding="utf-8")
    for n in ["react", "vite", "@tanstack/react-router", "@tanstack/react-table", "typescript", "tailwindcss"]:
        require(n in deps, "Required dependency missing: " + n)
    for name, ver in (("vite", "7.1.11"), ("vite", "7.3.7"), ("axios", "1.12.2")):
        banned = re.search(r"(?<![\w/.-])" + name + "@" + re.escape(ver) + r"(?![.\d])", lock)
        require(not banned and str(deps.get(name, "")).lstrip("~^=") != ver, "Blocked " + name + "@" + ver)



def screenshots(root):
    here = root / ".zeenet/local/ui"
    result = {}
    for view in VIEWS:
        result[view] = {}
        for device in ("desktop", "mobile"):
            file = here / (view + "-" + device + ".png")
            require(file.is_file() and file.resolve() == file, "Missing local capture: " + file.name)
            data = file.read_bytes()
            require(data.startswith(b"\x89PNG\r\n\x1a\n") and data[12:16] == b"IHDR"
                    and data[-8:-4] == b"IEND", "Invalid PNG container: " + file.name)
            expected = (1440, 900) if device == "desktop" else (390, 844)
            size = tuple(int.from_bytes(data[n:n+4], "big") for n in (16,20))
            require(size == expected, "Use viewport at 1x for " + file.name + ": " + str(expected))
            result[view][device] = sha(data)
    require(len({h for row in result.values() for h in row.values()}) == 6, "Duplicate screenshots")
    return result


def draft(root):
    _, _, delta, digest = scan(root)
    return {"commit": PIN, "web_digest": digest, "delta": delta,
            "changes": {f: "" for f in sum(delta.values(), [])},
            "components": {g: {"path": "", "used_by": "", "reason": ""} for g in GROUPS},
            "qa": "PENDING", "police": "PENDING", "screenshots": screenshots(root),
            "evidence": ".zeenet/reports/UI-" + digest[:12] + ".md"}


def verify(root, local=False):
    old, cur, delta, digest = scan(root)
    require((root / "web/src").is_dir(), "No source")
    versions(root / "web")
    for name, key in old.items():
        if PurePosixPath(name).name.lower().startswith("license"):
            require(cur.get(name) == key, "Original license missing or changed")
    for name in ("components.json", "index.html", "package.json", "pnpm-lock.yaml"):
        require(name in cur and name in old, "Original path missing: " + name)
    review = read(root / REVIEW)
    require(review["commit"] == PIN and review["web_digest"] == digest, "Missing or stale UI review")
    for grp in GROUPS:
        ref = review["components"][grp]
        ref_path = ref["path"]
        require(ref_path.startswith("src/") and ref_path in old and ref_path in cur,
                "Not an upstream component: " + grp)
        require(ref["used_by"] in cur and ref["used_by"] != ref_path and ref["reason"].strip(),
                "Component usage missing: " + grp)
    require(len({review["components"][g]["path"] for g in GROUPS}) == len(GROUPS), "Repeat component paths")
    require(review["delta"] == delta, "Recompute the complete diff")
    require(set(review["changes"]) == set(sum(delta.values(), [])), "Missing file-level explanation")
    require(all(isinstance(x, str) and x.strip() for x in review["changes"].values()), "Empty explanation")
    require(review["qa"] == "PASS" and review["police"] == "PASS", "Independent reviews incomplete")
    evidence = review["evidence"]
    require(evidence.startswith(".zeenet/reports/") and evidence.endswith(".md"), "Use a project UI report")
    parts(evidence)
    report = root / evidence
    require(report.is_file() and report.resolve() == report and digest in report.read_text(encoding="utf-8"),
            "Missing report for this fingerprint")
    hashes = []
    for view in VIEWS:
        for device in ("desktop", "mobile"):
            sig = review["screenshots"][view][device]
            require(re.fullmatch(r"[a-f0-9]{64}", sig) and len(set(sig)) > 1, "Invalid screenshot digest")
            hashes.append(sig)
    require(len(set(hashes)) == 6, "Six distinct captured views expected")
    if local:
        require(screenshots(root) == review["screenshots"], "Local screenshots differ from review")
    return digest


def guard(root, required=False, local=False):
    """The WSGI-only P0 stub is intentionally outside the product UI."""
    state = phase(root)
    pending = (state.get("P1") == "pending")
    has_ui = os.path.lexists(root / "web") or os.path.lexists(root / BASE)
    require(not (pending and (has_ui or required)), "Product UI blocked until P1")
    if required or has_ui or state.get("P1") in ("active", "done"):
        require(state.get("P0") == "done", "Inconsistent phase state")
        return verify(root, local=local)
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["inspect", "seed", "diff", "draft", "verify"])
    parser.add_argument("--repo")
    parser.add_argument("--local", action="store_true", help="compare review against six local screenshots")
    args = parser.parse_args()
    if args.action in ("inspect", "seed"):
        require(args.repo, "Provide --repo and a trusted local Git repository containing " + PIN)
        data = origin(args.repo) if args.action == "inspect" else seed(ROOT, args.repo)
        print("Verified", SOURCE, PIN, len(data["files"]), "files")
        if args.action == "seed":
            print("Imported without installation. Patch blocked dependencies before installing.")
    elif args.action == "draft":
        target = ROOT / ".zeenet/template/review.draft.json"
        data = draft(ROOT)
        with target.open("x", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
        print("Created", target.name, "without approval")
    elif args.action == "diff":
        old, cur, delta, digest = scan(ROOT)
        print(json.dumps({"commit": PIN, "web_digest": digest, "delta": delta}, indent=2, ensure_ascii=False))
    else:
        print("Source proof + review record OK:", verify(ROOT, local=args.local))
        print("Check live DOM, imports and screenshot evidence separately.")


ERRORS = (ValueError, KeyError, TypeError, OSError, AttributeError, IndexError, subprocess.SubprocessError)
if __name__ == "__main__":
    try:
        main()
    except ERRORS as error:
        print("BLOCK:", error, file=sys.stderr)
        sys.exit(2)
