#!/usr/bin/env python3
"""Read-only, bounded health/readiness/version check with public-safe output."""
import argparse
import json
import re
import sys
import time
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

MAX_BODY = 8192
REVISION = re.compile(r"[a-f0-9]{7,64}")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def target(value):
    parsed = urlsplit(value)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ("", "/"):
        raise ValueError("use an origin URL without credentials, path, query or fragment")
    if parsed.scheme != "https" and parsed.hostname not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("HTTPS required outside loopback")
    # Validate malformed ports before use.
    _ = parsed.port
    return value.rstrip("/")


def read_json(origin, path, timeout, opener):
    start = time.monotonic()
    with opener.open(Request(origin + path, headers={"Accept": "application/json", "Cache-Control": "no-cache"}), timeout=timeout) as response:
        if response.status != 200 or response.headers.get_content_type() != "application/json":
            raise ValueError("unexpected health response")
        raw = response.read(MAX_BODY + 1)
        if len(raw) > MAX_BODY:
            raise ValueError("health response too large")
        body = json.loads(raw)
    if not isinstance(body, dict):
        raise ValueError("expected JSON object")
    return body, round((time.monotonic() - start) * 1000, 2)


def probe(origin, revision=None, timeout=5, budget_ms=None, opener=None):
    origin = target(origin)
    if revision is not None and not REVISION.fullmatch(revision):
        raise ValueError("invalid expected revision")
    if not 0 < timeout <= 30 or (budget_ms is not None and budget_ms <= 0):
        raise ValueError("invalid probe bounds")
    opener = opener or build_opener(NoRedirect())
    health, h = read_json(origin, "/api/v1/health", timeout, opener)
    ready, r = read_json(origin, "/api/v1/ready", timeout, opener)
    version, v = read_json(origin, "/api/v1/version", timeout, opener)
    actual = version.get("revision")
    if health != {"status": "ok"} or ready != {"status": "ready", "postgres": True, "redis": True} or version.get("api") != "v1" or not isinstance(actual, str) or not REVISION.fullmatch(actual):
        raise ValueError("unhealthy or invalid response")
    if revision is not None and actual != revision:
        raise ValueError("revision mismatch")
    if budget_ms is not None and max(h, r, v) > budget_ms:
        raise ValueError("latency budget exceeded")
    return {"status": "PASS", "revision": actual, "latency_ms": {"health": h, "ready": r, "version": v}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--revision")
    parser.add_argument("--timeout", type=float, default=5)
    parser.add_argument("--budget-ms", type=float)
    args = parser.parse_args()
    try:
        print(json.dumps(probe(args.url, args.revision, args.timeout, args.budget_ms)))
    except Exception as exc:
        # Never echo URLs, HTTP response bodies or headers.
        print(json.dumps({"status": "FAIL", "reason": type(exc).__name__}))
        sys.exit(1)


if __name__ == "__main__":
    main()
