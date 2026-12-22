"""Exercise real outages only against the isolated ZeeNet test project."""
import json
import os
import subprocess
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
HTTP = build_opener(ProxyHandler({}))


def revision():
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT):
        revision += "-modified"
    return revision


def active_image():
    try:
        state = json.loads((ROOT / ".zeenet" / "local" / "panel" / "state-test.json").read_text(encoding="utf-8"))
        image = state["active"]["image"]
        if isinstance(image, str) and image:
            return image
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return subprocess.check_output(
        ["python", "-B", str(ROOT / "tools" / "zn_panel.py"), "--repo", str(ROOT),
         "default-image", "--profile", "test"], cwd=ROOT, text=True).strip()


def compose(*args):
    env = {key: value for key, value in os.environ.items()
           if key not in ("COMPOSE_PROFILES", "ZN_ENV", "ZN_PROJECT_NAME", "ZN_HTTP_BIND",
                          "ZN_HTTP_PORT", "ZN_SECRETS_DIR", "ZN_DB_NAME", "ZN_DB_USER",
                          "ZN_APP_ENV", "ZN_PANEL_IMAGE", "ZN_SOURCE_REVISION")}
    env.update({"ZN_APP_ENV": "testing",
                "ZN_PANEL_IMAGE": active_image(),
                "ZN_SOURCE_REVISION": revision()})
    subprocess.run(["docker", "compose", "-p", "zeenet-test", "--env-file", "env/test.env",
                    "-f", "compose.yaml", "-f", "compose.panel.yaml", *args],
                   cwd=ROOT / "infra", check=True, timeout=180, env=env)


def check(name, code, expected, retry=False):
    for attempt in range(12 if retry else 1):
        try:
            try:
                response = HTTP.open("http://127.0.0.1:18080/api/v1/" + name, timeout=45)
            except HTTPError as exc:
                response = exc
            with response:
                if response.status == code and response.headers.get_content_type() == "application/json":
                    if json.load(response) == expected:
                        print(name, code, "PASS", flush=True)
                        return
        except (URLError, TimeoutError, ConnectionError):
            pass
        if retry:
            time.sleep(2)
    raise RuntimeError(f"{name} did not return expected status and sanitized payload")


def main():
    healthy = {"status": "ready", "postgres": True, "redis": True}
    revision_value = revision()
    check("version", 200, {"api": "v1", "revision": revision_value})
    check("ready", 200, healthy)
    for service in ("redis", "postgres"):
        print("Interrupting test", service, flush=True)
        try:
            compose("stop", service)
            check("ready", 503, {**healthy, service: False, "status": "unavailable"})
            check("health", 200, {"status": "ok"})
        finally:
            compose("start", service)
        check("ready", 200, healthy, retry=True)
    compose("restart", "app", "nginx")
    check("ready", 200, healthy, retry=True)
    check("version", 200, {"api": "v1", "revision": revision_value})


if __name__ == "__main__":
    main()
