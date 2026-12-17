"""P0 only. A worker binds to its release at startup so health confirms Passenger reloaded."""
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
import protocol as wire


def active():
    try:
        link = BASE / "current"
        folder = link.resolve(strict=True)
        wire.require(link.is_symlink() and folder.parent == BASE / "releases")
        return wire.validate(folder)
    except Exception:
        return None


VERSION = active()


def application(environ, start_response):
    path = environ.get("PATH_INFO", "")
    mime = "application/json"
    status, body = "503 Service Unavailable", wire.encode({"ok": False})
    if VERSION and active() == VERSION:
        if path == "/api/health/":
            status, body = "200 OK", wire.encode({"ok": True, "version": VERSION})
        elif path == "/":
            status, body, mime = "200 OK", wire.page(VERSION), "text/html"
        else:
            status = "404 Not Found"
    start_response(status, [("Content-Type", mime+"; charset=utf-8"), ("Content-Length", str(len(body))),
                            ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff")])
    return [body]
