#!/usr/bin/env bash
# Deterministic local P0-06/P0-07 shift tooling verification wrapper.
# Requires Git, Python 3.8+, and Docker/Compose config validation; uses only a temporary local bare remote.
set -euo pipefail

TOOLS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

PYTHON_CMD=()
find_python() {
    local candidate
    if [[ -n "${PYTHON_BIN:-}" ]]; then
        if "$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
            PYTHON_CMD=("$PYTHON_BIN")
            return 0
        fi
        return 1
    fi
    for candidate in python3 python; do
        if command -v "$candidate" >/dev/null 2>&1 && \
            "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
            PYTHON_CMD=("$candidate")
            return 0
        fi
    done
    if command -v py >/dev/null 2>&1 && \
        py -3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
        PYTHON_CMD=(py -3)
        return 0
    fi
    return 1
}

if ! find_python; then
    echo "FAIL: Python 3.8+ is required (set PYTHON_BIN if needed)" >&2
    exit 1
fi

exec "${PYTHON_CMD[@]}" -X utf8 -B "$TOOLS_DIR/verify_p0_06_07.py" "$@"
