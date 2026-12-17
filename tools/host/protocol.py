"""One P0 wire format. Deployment accepts exactly two reproducible files, never executable code."""
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import re
import ssl
import stat
import tarfile
import tempfile
from urllib.parse import urlsplit


def require(ok):
    if not ok:
        raise ValueError("Invalid ZeeNet P0 input.")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n").encode()


def decode(raw):
    def unique(pairs):
        obj = dict(pairs)
        require(len(pairs) == len(obj))
        return obj
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    require(type(obj) is dict)
    return obj


def read(path, limit=16384, private=False):
    require(path.resolve() == path and not path.is_symlink())
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as f:
        info = os.fstat(f.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= limit)
        if private and os.name == "posix":
            require(info.st_mode & 0o077 == 0 and info.st_uid == os.getuid())
        data = f.read(limit + 1)
        require(len(data) == info.st_size)
        return data


def write(path, data):
    require(path.resolve() == path and not path.is_symlink())
    fd, temp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def version(revision):
    require(re.fullmatch("[a-f0-9]{40}", revision) and revision != "0"*40)
    return "p0-" + revision


def members(revision):
    ver = version(revision)
    data = (ver + "\n").encode()
    return {"VERSION": data, "manifest.json": encode({
        "git": revision, "version": ver, "files": {"VERSION": sha(data)}
    })}


def archive(revision):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for name, body in members(revision).items():
            info = tarfile.TarInfo(name)
            info.size = len(body)
            info.mode = 0o600
            tar.addfile(info, io.BytesIO(body))
    return stream.getvalue()


def validate(folder):
    require(folder.resolve() == folder and folder.is_dir())
    obj = decode(read(folder / "manifest.json"))
    revision = obj["git"]
    files = members(revision)
    require(folder.name == version(revision) and {p.name for p in folder.iterdir()} == set(files))
    require(all(read(folder / name) == data for name, data in files.items()))
    return folder.name


def hostname(value):
    require(isinstance(value, str) and 4 <= len(value) <= 253)
    labels = value.split(".")
    require(len(labels) > 1 and re.fullmatch("[A-Za-z]{2,63}", labels[-1]))
    require(all(re.fullmatch("[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", s) for s in labels))
    require(not re.search(r"(^|\.)(localhost|invalid|test|example|example\.(com|org|net))$", value, re.I))
    return value


def endpoint(url):
    host = hostname(urlsplit(url).hostname)
    require(url == "https://" + host + "/api/health/")
    return host


def page(ver):
    return f'<!doctype html><meta charset="utf-8"><h1>ZeeNet pipeline OK</h1><p>{ver}</p>'.encode()


def healthy(url, ver, check_page=False):
    """No redirect, intermediary proxy, substring match, or truthy string."""
    try:
        host = endpoint(url)
        require(ver == version(ver[3:]))
        for path in (["/api/health/", "/"] if check_page else ["/api/health/"]):
            client = http.client.HTTPSConnection(host, timeout=5, context=ssl.create_default_context())
            try:
                client.request("GET", path, headers={"Cache-Control": "no-store, no-cache"})
                response = client.getresponse()
                mime = response.getheader("Content-Type", "").split(";")[0].strip().lower()
                raw = response.read(8193)
                require(response.status == 200 and len(raw) <= 8192)
                if path == "/":
                    require(mime == "text/html" and raw == page(ver))
                else:
                    obj = decode(raw)
                    require(mime == "application/json" and obj.get("ok") is True and obj.get("version") == ver)
            finally:
                client.close()
        return True
    except (ValueError, TypeError, OSError, http.client.HTTPException, RecursionError):
        return False
