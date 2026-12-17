"""Install outside public_html. python -I -B deploy_runner.py init, then run each minute."""
import getpass
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import warnings

if __package__:
    from . import protocol as wire
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import protocol as wire

DIRS = ("shared", "inbox", "backups", "releases", "app_root", "app_root/tmp")
FIELDS = {"ZN_TARGET", "ZN_HEALTH_URL", "PGHOST", "PGPORT", "PGDATABASE", "PGUSER", "PGPASSWORD"}


def validate_config(env):
    wire.require(set(env) == FIELDS and env["ZN_TARGET"] == "test")
    wire.endpoint(env["ZN_HEALTH_URL"])
    wire.require(re.fullmatch(r"[a-zA-Z0-9.-]+", env["PGHOST"]))
    wire.require(env["PGPORT"].isdigit() and 0 < int(env["PGPORT"]) <= 65535)
    for k in ("PGUSER", "PGDATABASE"):
        wire.require(re.fullmatch(r"[a-zA-Z0-9_-]+", env[k]))
    wire.require(env["PGPASSWORD"] and env["PGPASSWORD"].isprintable())
    return env


def config(base):
    data = wire.read(base / "shared/.env", private=True).decode("utf-8")
    fields = [line.split("=", 1) for line in data.splitlines()]
    wire.require(len(fields) == len(FIELDS))
    return validate_config(dict(fields))


def setup(base):
    wire.require(sys.stdin.isatty() and input("Isolated TEST account only. Type TEST > ") == "TEST")
    for item in DIRS:
        path = base / item
        wire.require(path.resolve() == path)
        path.mkdir(mode=0o700, exist_ok=True)
        wire.require(path.is_dir() and path.stat().st_mode & 0o077 == 0)
    for tool in ("pg_dump", "pg_restore"):
        if not shutil.which(tool):
            raise ValueError("Missing PostgreSQL binaries")
    dest = base / "shared/.env"
    if dest.exists():
        config(base)
        print("Existing test profile validated and preserved.")
        return
    env = {"ZN_TARGET": "test"}
    for key in ("ZN_HEALTH_URL", "PGHOST", "PGPORT", "PGDATABASE", "PGUSER"):
        env[key] = input(key+" > ").strip()
    warnings.simplefilter("error", getpass.GetPassWarning)
    env["PGPASSWORD"] = getpass.getpass("Test DB password > ")
    wire.require(env["PGPASSWORD"] == getpass.getpass("Repeat > "))
    validate_config(env)
    with dest.open("x", encoding="utf-8", newline="\n") as f:
        for key, value in env.items():
            f.write(key+"="+value+"\n")
    config(base)
    print("Private test profile created. Database and deployment are not yet tested.")


def backup(base, env, ver):
    with tempfile.TemporaryDirectory(dir=base / "backups") as name:
        work = Path(name)
        secret = work / "pgpass"
        password = env["PGPASSWORD"].replace("\\", "\\\\").replace(":", "\\:")
        fields = {k: env[k] for k in ("PGHOST", "PGPORT", "PGDATABASE", "PGUSER")}
        wire.write(secret, (":".join([*fields.values(), password])+"\n").encode())
        dump = work / "saved.dump"
        proc = {"PATH": os.environ.get("PATH", os.defpath), "LANG": "C"}
        if env["PGHOST"] not in ("localhost", "127.0.0.1"):
            proc.update(PGSSLMODE="verify-full", PGSSLROOTCERT=str(base / "shared/root.crt"))
        common = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                      check=True, timeout=90, cwd=work)
        try:
            subprocess.run(["pg_dump", "--no-password", "--format=custom", "--file", str(dump)],
                           env=dict(proc, **fields, PGPASSFILE=str(secret), PGCONNECT_TIMEOUT="8"), **common)
        finally:
            secret.unlink(missing_ok=True)
        with dump.open("rb") as f:
            wire.require(f.read(5) == b"PGDMP")
        subprocess.run(["pg_restore", "--exit-on-error", "--file", os.devnull, str(dump)],
                       env=proc, **common)
        os.replace(dump, base / "backups" / f"pre-{ver}-{time.time_ns()}.dump")


def previous(base):
    link = base / "current"
    if not os.path.lexists(link):
        return None
    wire.require(link.is_symlink())
    path = link.resolve(strict=True)
    wire.require(path.parent == base / "releases")
    return wire.validate(path)


def activate(base, ver):
    dest = base / "current"
    if ver is None:
        dest.unlink(missing_ok=True)
    else:
        wire.require(wire.version(ver[3:]) == ver)
        folder = base / "releases" / ver
        wire.require(wire.validate(folder) == ver)
        with tempfile.TemporaryDirectory(dir=base) as tmp:
            fresh = Path(tmp) / "link"
            fresh.symlink_to(folder)
            os.replace(fresh, dest)
    wire.write(base / "app_root/tmp/restart.txt", b"")


def poll(url, ver):
    for i in range(6):
        if i:
            time.sleep(3)
        if wire.healthy(url, ver):
            return True
    return False


def rollback(base, url, old):
    activate(base, old)
    if old is not None:
        wire.require(poll(url, old))
        return "rolled_back"
    return "failed"


def process(base):
    inbox = base / "inbox"
    ticket, journal = base / ".ticket", base / ".switch"
    ver = request = ""
    stage = "pending"

    def record(state):
        wire.write(inbox / "STATUS.json", wire.encode(dict(
            state=state, version=ver, request=request, detail=stage, ts=int(time.time()))))

    try:
        # Keep the ticket until the outcome is recorded. Recover interrupted swaps first.
        if not ticket.exists():
            if not (inbox / "PENDING.json").exists() and not journal.exists():
                return 0
            wire.require(not journal.exists())
            os.replace(inbox / "PENDING.json", ticket)
        item = wire.decode(wire.read(ticket))
        wire.require(set(item) == {"revision", "sha256", "request"})
        revision = item["revision"]
        ver = wire.version(revision)
        wire.require(re.fullmatch("[a-f0-9]{32}", item["request"]))
        request = item["request"]
        stage = "profile"
        record("running")
        env = config(base)
        url = env["ZN_HEALTH_URL"]
        if journal.exists():
            stage = "interrupted"
            saved = wire.decode(wire.read(journal))
            wire.require(saved["request"] == request)
            result = rollback(base, url, saved["old"])
            record(result)
            journal.unlink()
            ticket.unlink()
            return 1
        stage = "package"
        # Byte-for-byte equality also rejects extra entries, symlinks, traversal and bombs.
        raw = wire.read(inbox / f"zeenet-{ver}.tar")
        wire.require(wire.sha(raw) == item["sha256"] and raw == wire.archive(revision))
        old = previous(base)
        if old is not None:
            stage = "preflight"
            wire.require(wire.healthy(url, old))
        if old != ver:
            stage = "backup"
            backup(base, env, ver)
            stage = "prepare"
            target = base / "releases" / ver
            if not target.exists():
                with tempfile.TemporaryDirectory(dir=base / "releases") as name:
                    candidate = Path(name) / ver
                    candidate.mkdir(mode=0o700)
                    for filename, body in wire.members(revision).items():
                        wire.write(candidate / filename, body)
                    wire.validate(candidate)
                    candidate.rename(target)
            wire.validate(target)
            stage = "restart"
            wire.write(journal, wire.encode({"old": old, "request": request}))
            try:
                activate(base, ver)
                stage = "health"
                wire.require(poll(url, ver))
            except Exception:
                stage = "rollback"
                state = rollback(base, url, old)
                record(state)
                journal.unlink()
                ticket.unlink()
                return 1
            journal.unlink()
        stage = "live"
        record("ok")
        ticket.unlink()
        return 0
    except Exception:
        record("failed")
        if not journal.exists():
            ticket.unlink(missing_ok=True)
        return 1


def main(base, args):
    import fcntl  # Host is Linux. Sender and offline tests also support Windows.
    wire.require(sys.version_info >= (3, 10) and base.resolve() == base)
    wire.require(base.stat().st_mode & 0o077 == 0)
    fd = os.open(base / ".lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "r+b") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 2
        if args == ["init"]:
            setup(base)
            return 0
        wire.require(not args)
        for n in DIRS:
            p = base / n
            wire.require(p.is_dir() and p.resolve() == p and p.stat().st_mode & 0o077 == 0)
        return process(base)


if __name__ == "__main__":
    os.umask(0o077)
    try:
        base = Path.home() / "zeenet"
        wire.require(Path(__file__).resolve().parent == base)
        sys.exit(main(base, sys.argv[1:]))
    except Exception:
        print("P0 host check failed. Review private paths, profile, PostgreSQL utilities and STATUS.")
        sys.exit(1)
