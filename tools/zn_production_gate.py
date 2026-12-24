#!/usr/bin/env python3
"""Read the reviewed production readiness policy; fail closed on invalid input."""
import argparse
import json
from pathlib import Path


def ready(policy):
    if (not isinstance(policy, dict)
            or set(policy) != {"schema", "enabled"}
            or policy["schema"] != "zeenet-production-readiness-v1"
            or type(policy["enabled"]) is not bool):
        raise ValueError("invalid production readiness policy")
    return policy["enabled"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policy", type=Path)
    args = parser.parse_args()
    try:
        enabled = ready(json.loads(args.policy.read_text(encoding="utf-8")))
    except (ValueError, OSError):
        parser.exit(1, "production readiness policy invalid or unavailable\n")
    print("enabled=" + ("true" if enabled else "false"))


if __name__ == "__main__":
    main()
