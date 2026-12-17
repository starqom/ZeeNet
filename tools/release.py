"""Approved test workstation only. Origin, stage approvals and lease belong to the caller."""
import ftplib
import io
import os
from pathlib import Path
import re
import secrets
import ssl
import subprocess
import time

if __package__:
    from .host import protocol as wire
else:
    from host import protocol as wire


def _check(root, revision):
    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=root,
                                       stderr=subprocess.DEVNULL, timeout=30).decode().strip()
    wire.version(revision)
    wire.require(Path(git("rev-parse", "--show-toplevel")).resolve() == root)
    wire.require(git("symbolic-ref", "--short", "HEAD") == "main")
    wire.require(git("rev-parse", "HEAD") == revision)
    wire.require(not git("status", "--porcelain", "--untracked-files=all"))
    wire.require(not git("ls-tree", "--name-only", revision, "web", "backend"))
    wire.require(not any(os.path.lexists(root / name) for name in ("web", "backend")))
    phases = root / ".zeenet/state/phases.json"
    if phases.exists():
        rows = wire.decode(wire.read(phases, 1048576))["phases"]
        wire.require([p["id"] for p in rows if p["status"] == "active"] == ["P0"])


def _path(root, revision):
    folder = root / "release"
    wire.require(folder.resolve() == folder)
    return folder / ("zeenet-" + wire.version(revision) + ".tar")


def build(root: Path, revision: str) -> Path:
    try:
        root = root.resolve()
        _check(root, revision)
        package = _path(root, revision)
        package.parent.mkdir(mode=0o700, exist_ok=True)
        data = wire.archive(revision)
        if package.exists():
            wire.require(wire.read(package) == data)
        else:
            wire.write(package, data)
        _check(root, revision)
        return package
    except Exception:
        raise ValueError("P0 build blocked. Check clean main, revision, phase and release path.") from None


class ProfileError(ValueError):
    """Only field names from our fixed schema and static messages are safe to display."""


_REQUIRED = ("ZN_TARGET", "ZN_FTP_TLS", "ZN_FTP_DIR", "ZN_FTP_HOST", "ZN_FTP_PORT",
             "ZN_FTP_USER", "ZN_FTP_PASS", "ZN_HEALTH_URL")
_DEFAULTS = {"ZN_GATE": "on", "ZN_DEPLOY_ALL": "0", "ZN_DEPLOY_TIMEOUT": "180"}


def _config(root):
    """Validate without connecting, expanding variables or interpreting Windows escapes."""
    try:
        lines = wire.read(root / ".env", private=True).decode("utf-8-sig").split("\n")
    except (OSError, ValueError):
        raise ProfileError("Check local .env file, UTF-8 encoding and private permissions.") from None
    config = {}
    for number, line in enumerate(lines, 1):
        if not line.lstrip().startswith("ZN_"):
            continue
        key, sep, raw = line.partition("=")
        key = key.strip()
        label = key if key in _REQUIRED or key in _DEFAULTS else f".env line {number}"
        if not sep or not re.fullmatch("ZN_[A-Z0-9_]+", key) or key in config:
            raise ProfileError(f"Malformed or duplicate setting at {label}.")
        value = raw.strip()
        if value.startswith(("'", '"')):
            end = value.find(value[0], 1)
            if end < 1 or (value[end+1:] and not re.fullmatch(r"\s+#.*", value[end+1:])):
                raise ProfileError(f"Invalid quoting for {label}.")
            value = value[1:end]
        else:
            value = re.split(r"\s+#", raw, maxsplit=1)[0].strip()
        if not value.isprintable() or os.environ.get(key, value) != value:
            raise ProfileError(f"Invalid text or environment conflict for {label}.")
        config[key] = value
    for key in _REQUIRED:
        if not config.get(key, "").strip():
            raise ProfileError(f"Missing or blank setting {key}.")
    for key, default in _DEFAULTS.items():
        config.setdefault(key, default)
        if os.environ.get(key, config[key]) != config[key]:
            raise ProfileError(f"Environment conflict for {key}.")
    for key, expected in (("ZN_TARGET", "test"), ("ZN_FTP_TLS", "1"), ("ZN_FTP_DIR", "/"),
                          ("ZN_GATE", "on"), ("ZN_DEPLOY_ALL", "0")):
        if config[key] != expected:
            raise ProfileError(f"Required test setting {key} must be {expected}.")
    for key, check in (("ZN_FTP_HOST", wire.hostname), ("ZN_HEALTH_URL", wire.endpoint)):
        try:
            check(config[key])
        except ValueError:
            raise ProfileError(f"Invalid or placeholder address for {key}.") from None
    for key, low, high in (("ZN_FTP_PORT", 1, 65535), ("ZN_DEPLOY_TIMEOUT", 10, 600)):
        if not re.fullmatch("[0-9]{1,5}", config[key]) or not low <= int(config[key]) <= high:
            raise ProfileError(f"{key} must be an integer between {low} and {high}.")
    return config


def _connect(cfg):
    ftp = ftplib.FTP_TLS(context=ssl.create_default_context(), timeout=12)
    try:
        ftp.connect(cfg["ZN_FTP_HOST"], int(cfg["ZN_FTP_PORT"]))
        ftp.login(cfg["ZN_FTP_USER"], cfg["ZN_FTP_PASS"], secure=True)
        ftp.prot_p()
        ftp.cwd("/")
        wire.require(ftp.pwd() == "/")
        return ftp
    except Exception:
        ftp.close()
        raise


def _put(ftp, name, data, request):
    temp = request + ".part"
    ftp.storbinary("STOR " + temp, io.BytesIO(data))
    ftp.rename(temp, name)


def _status(ftp, name="STATUS.json"):
    raw = bytearray()

    def append(block):
        wire.require(len(block)+len(raw) <= 8192)
        raw.extend(block)

    try:
        ftp.retrbinary("RETR " + name, append, blocksize=8192)
    except ftplib.error_perm as exc:
        if str(exc).startswith("550"):
            return {}
        raise
    wire.require(name == "STATUS.json")
    return wire.decode(raw)


def deploy(root: Path, revision: str, package: Path) -> str:
    """Upload reproducible P0 bytes only. No raw network/profile output escapes this function."""
    stage = "preflight"
    try:
        root = root.resolve()
        _check(root, revision)
        package = Path(package).absolute()
        wire.require(package == _path(root, revision))
        data = wire.read(package)
        wire.require(data == wire.archive(revision))
        cfg = _config(root)
        ver, request = wire.version(revision), secrets.token_hex(16)
        pending = wire.encode(dict(revision=revision, request=request, sha256=wire.sha(data)))
        deadline = time.monotonic() + int(cfg.get("ZN_DEPLOY_TIMEOUT", 180))
        stage = "FTPS"
        with _connect(cfg) as ftp:
            _status(ftp, "PENDING.json")  # missing file (550) is normal on a fresh inbox
            wire.require(_status(ftp).get("state") != "running")
            _put(ftp, package.name, data, request)
            _check(root, revision)
            _put(ftp, "PENDING.json", pending, request)
        stage = "status"
        while time.monotonic() < deadline:
            time.sleep(3)
            try:
                with _connect(cfg) as ftp:
                    status = _status(ftp)
            except (TimeoutError, ftplib.error_temp):
                continue
            if status.get("request") != request:
                continue
            wire.require(status.get("version") == ver)
            if status.get("state") == "running":
                continue
            wire.require(status["state"] == "ok")
            stage = "external health"
            if wire.healthy(cfg["ZN_HEALTH_URL"], ver, check_page=True):
                wire.require(time.monotonic() <= deadline)
                return ver
    except ProfileError:
        raise
    except Exception:
        raise ValueError(f"P0 deployment unconfirmed at {stage}. Inspect private status.") from None
    raise ValueError("P0 deployment unconfirmed. Verify Cron and STATUS before retrying.")
