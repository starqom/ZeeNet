"""Offline P2 contract tests. Requires Python jsonschema with format support."""
import argparse
import json
from datetime import datetime
from pathlib import Path
from copy import deepcopy

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def check_engine():
    schema = read("docs/04-sms-engine/result-v1.schema.json")
    Draft202012Validator.check_schema(schema)
    checker = FormatChecker()

    @checker.checks("date-time", raises=ValueError)
    def valid_time(value):
        return isinstance(value, str) and datetime.fromisoformat(value.replace("Z", "+00:00")).tzinfo is not None

    validator = Draft202012Validator(schema, format_checker=checker)
    fixture = read("tests/Fixtures/result-v1.json")
    validator.validate(fixture)
    for path, bad in [
        ("schema_version", 2), ("type", "sms.result.v2"), ("tenant_id", fixture["id"]),
        ("account_id", "invalid"), ("created_at", "2026-02-31T00:00:00Z"),
        ("created_at", "2026-12-20T13:30:00+03:30"), ("payload.fence", 0),
        ("payload.fence", 1.5), ("payload.outcome", "RETRY"), ("payload.private", "extra"),
    ]:
        candidate = deepcopy(fixture)
        parent, _, key = path.rpartition(".")
        (candidate[parent] if parent else candidate)[key] = bad
        if validator.is_valid(candidate):
            raise ValueError(f"invalid {path} accepted")
    for parent in ("", "payload"):
        for key in (fixture[parent] if parent else fixture):
            candidate = deepcopy(fixture)
            del (candidate[parent] if parent else candidate)[key]
            if validator.is_valid(candidate):
                raise ValueError(f"missing {key} accepted")
    print("PASS sms.result.v1 fixture, negative and missing field checks")


def check_api(meta, routes):
    api = read("docs/02-architecture/openapi.json")
    if routes:
        actual = {('/' + row['uri'], method.lower()) for row in read(routes)
                  for method in row['method'].split('|') if method != 'HEAD'}
        documented = {(path, method) for path, methods in api['paths'].items() for method in methods}
        if actual != documented:
            raise ValueError(f"Laravel/OpenAPI mismatch {actual ^ documented}")
        print(f"PASS {len(actual)} Laravel operations match OpenAPI")
    if meta:
        Draft202012Validator(read(meta)).validate(api)
        print("PASS OpenAPI 3.1 structure")
    for schema in api["components"]["schemas"].values():
        Draft202012Validator.check_schema(schema)

    def walk(node):
        if isinstance(node, dict):
            if "$ref" in node:
                ref = node["$ref"]
                if not ref.startswith("#/"):
                    raise ValueError("external reference")
                target = api
                for key in ref[2:].split("/"):
                    target = target[key]
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(api)
    print("PASS component schemas and local references")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--oas-schema", type=Path)
    parser.add_argument("--routes", type=Path)
    args = parser.parse_args()
    check_engine()
    check_api(args.oas_schema, args.routes)
