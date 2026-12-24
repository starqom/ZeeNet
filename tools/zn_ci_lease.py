#!/usr/bin/env python3
"""Trusted PR lease guard; base code only, metadata check write only."""
import base64
import json
import os
import re
import sys
import time
from urllib.request import Request, build_opener, HTTPRedirectHandler
from zn_lease import validate_lease, lease_expired, parse_json_strict

SHA = re.compile(r"[a-f0-9]{40}")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def verify(lease, author, base, current_main, now):
    validate_lease(lease)
    if lease["state"] != "active" or lease_expired(lease, now):
        raise ValueError("lease is not active")
    if lease["owner"].casefold() != author.casefold():
        raise ValueError("PR author does not own lease")
    if not SHA.fullmatch(base) or base != current_main or base != lease["base_sha"]:
        raise ValueError("stale main or lease base")


def api(repo, path, auth, method="GET", body=None):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise ValueError("invalid repository")
    request = Request("https://api.github.com/repos/" + repo + "/" + path,
                      method=method, data=json.dumps(body).encode() if body is not None else None,
                      headers={"Authorization": "Bearer " + auth, "Accept": "application/vnd.github+json",
                               "Content-Type": "application/json"})
    with build_opener(NoRedirect()).open(request, timeout=15) as result:
        if result.status not in (200, 201):
            raise ValueError("GitHub API failed")
        return json.load(result)


def main():
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as file:
        pr = json.load(file)["pull_request"]
    repo = os.environ["GITHUB_REPOSITORY"]
    auth = os.environ["GH_TOKEN"]
    if pr["base"]["ref"] != "main" or pr["head"]["repo"]["full_name"] != repo:
        raise ValueError("only same-repository lease-holder PRs are eligible")
    head = pr["head"]["sha"]
    number = pr["number"]
    run_id = os.environ["GITHUB_RUN_ID"]
    if not SHA.fullmatch(head) or not isinstance(number, int) or number < 1 or not run_id.isdigit():
        raise ValueError("invalid PR metadata")
    # Explicit head check, not the pull_request_target job's base-commit check.
    check = api(repo, "check-runs", auth, "POST", {
        "name":"lease-guard", "head_sha":head, "status":"in_progress",
        "details_url":"https://github.com/" + repo + "/actions/runs/" + run_id,
    })
    check_id = check["id"]
    result = "failure"
    summary = "Lease validation did not pass"
    try:
        live = api(repo, "pulls/" + str(number), auth)
        if live["head"]["sha"] != head or live["state"] != "open" or live["base"]["ref"] != "main":
            raise ValueError("PR changed")
        obj = api(repo, "contents/lease.json?ref=zeenet%2Flease", auth)
        lease = parse_json_strict(base64.b64decode("".join(obj["content"].split()), validate=True).decode())
        main_sha = api(repo, "branches/main", auth)["commit"]["sha"]
        verify(lease, live["user"]["login"], live["base"]["sha"], main_sha, time.time())
        if api(repo, "pulls/" + str(number), auth)["head"]["sha"] != head:
            raise ValueError("PR head moved during check")
        result = "success"
        summary = "Active holder and current base at check time; recheck before merge"
    finally:
        api(repo, "check-runs/" + str(check_id), auth, "PATCH", {
            "status":"completed", "conclusion":result,
            "output":{"title":"ZeeNet lease guard", "summary":summary},
        })
    print("PASS active lease, author and current base at check time")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("FAIL lease guard: " + type(exc).__name__, file=sys.stderr)
        sys.exit(1)
