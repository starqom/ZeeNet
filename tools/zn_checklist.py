#!/usr/bin/env python3
"""Shared checklist hashing helpers for ZeeNet V5 evidence receipts.

The Graphify report contract requires a stable digest for
`.zeenet/reports/Graphify.json`: SHA-256 over UTF-8 text without BOM and with
line endings normalized to LF. Computations are resolved from the project root
when called with a relative path, matching the documented command:

    python -B -c "from tools.zn_checklist import digest; print(digest('.zeenet/reports/Graphify.json'))"
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def normalize_lf(text):
    """Return text with CRLF and lone CR line endings normalized to LF."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def resolve_path(path):
    """Resolve a path relative to the project root unless already absolute."""
    target = Path(path)
    if not target.is_absolute():
        target = REPO_ROOT / target
    return target


def digest(path):
    """SHA-256 of a UTF-8 text file normalized to LF without a BOM."""
    target = resolve_path(path)
    data = target.read_bytes()
    text = data.decode("utf-8-sig")
    normalized = normalize_lf(text).encode("utf-8")
    return hashlib.sha256(normalized).hexdigest()


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) == 2 and args[0] == "digest":
        print(digest(args[1]))
        return 0
    if len(args) == 1 and not args[0].startswith("-"):
        print(digest(args[0]))
        return 0
    print("usage: python -B tools/zn_checklist.py digest <path>", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
