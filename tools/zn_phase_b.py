#!/usr/bin/env python3
"""Owner-only Phase B protection plan; apply only after real pilot evidence.

Uses existing gh_request. Does not change visibility, invite people, create
credentials, or apply protection unless an independent reviewer is available.
"""
import argparse
import json
import re
import sys
from main_protection import gh_request, ToolError, enabled

REPO = "starqom/ZeeNet"
CHECKS = ("static-gate", "backend-gate", "frontend-gate", "lease-guard")
MAIN_POLICY = {
    "required_status_checks": {"strict": True, "contexts": list(CHECKS)},
    "enforce_admins": True,
    "required_pull_request_reviews": {"dismiss_stale_reviews": True, "required_approving_review_count": 1, "require_last_push_approval": True},
    "restrictions": None,
    "required_linear_history": True,
    "required_conversation_resolution": True,
    "allow_force_pushes": False,
    "allow_deletions": False,
}
LEASE_POLICY = {
    "required_status_checks": None, "enforce_admins": True,
    "required_pull_request_reviews": None, "restrictions": None,
    "required_linear_history": True, "allow_force_pushes": False, "allow_deletions": False,
}


def latest_by(items, key, order):
    latest = {}
    for item in items:
        name = key(item)
        if name not in latest or order(item) > order(latest[name]):
            latest[name] = item
    return latest.values()


def verify_pilot(pr, reviews, checks, current_base, eligible_reviewers):
    if pr.get("state") != "open" or pr.get("draft") or pr["base"]["ref"] != "main" or pr["base"]["sha"] != current_base:
        raise ValueError("pilot PR must be open, ready and up to date")
    sha = pr["head"]["sha"]
    decisive = [r for r in reviews if r.get("state") in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED")]
    latest_reviews = latest_by(decisive, lambda r: r["user"]["login"], lambda r: (r.get("submitted_at") or "", r.get("id", 0)))
    approved = {r["user"]["login"] for r in latest_reviews if r.get("state") == "APPROVED" and r.get("commit_id") == sha}
    approved.discard(pr["user"]["login"])
    if not approved.intersection(eligible_reviewers):
        raise ValueError("eligible independent same-head approval required")
    merge_sha = pr.get("merge_commit_sha")
    current_checks = [c for c in checks if c.get("app", {}).get("slug") == "github-actions" and (c.get("head_sha") == sha or (c.get("name") != "lease-guard" and merge_sha and c.get("head_sha") == merge_sha))]
    latest_checks = latest_by(current_checks, lambda c: c["name"], lambda c: (c.get("started_at") or "", c.get("id", 0)))
    good = {c["name"] for c in latest_checks if c.get("status") == "completed" and c.get("conclusion") == "success"}
    if not set(CHECKS).issubset(good):
        raise ValueError("all required GitHub Actions checks must succeed on pilot head")


def readback(main, lease, app_id):
    checks = main.get("required_status_checks") or {}
    reviews = main.get("required_pull_request_reviews") or {}
    source = {(c.get("context"), c.get("app_id")) for c in checks.get("checks", [])}
    if not {(name, app_id) for name in CHECKS}.issubset(source):
        raise ValueError("required checks source readback mismatch")
    for item in (main, lease):
        if not enabled(item, "enforce_admins") or not enabled(item, "required_linear_history") or enabled(item, "allow_force_pushes") or enabled(item, "allow_deletions"):
            raise ValueError("branch protection readback mismatch")
    if not checks.get("strict") or not set(CHECKS).issubset(checks.get("contexts", [])) or reviews.get("required_approving_review_count", 0) < 1 or not reviews.get("dismiss_stale_reviews") or not reviews.get("require_last_push_approval") or not enabled(main, "required_conversation_resolution"):
        raise ValueError("main checks/reviews readback mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm-owner")
    parser.add_argument("--pilot-pr", type=int)
    args = parser.parse_args()
    if not args.apply:
        print(json.dumps({"main": MAIN_POLICY, "zeenet/lease": LEASE_POLICY, "mode": "plan-only"}, indent=2))
        return
    if args.confirm_owner != "starqom" or not args.pilot_pr or args.pilot_pr < 1:
        parser.error("--apply requires --confirm-owner starqom and --pilot-pr N")
    prefix = "repos/" + REPO
    try:
        identity = gh_request("GET", "user")
        repo = gh_request("GET", prefix)
        if identity.get("login") != "starqom" or not repo.get("permissions", {}).get("admin") or repo.get("visibility") != "public":
            raise ValueError("owner/admin session and public repository required")
        main_sha = gh_request("GET", prefix + "/branches/main")["commit"]["sha"]
        pr = gh_request("GET", prefix + "/pulls/" + str(args.pilot_pr))
        sha = pr["head"]["sha"]
        if not re.fullmatch(r"[a-f0-9]{40}", sha):
            raise ValueError("invalid pilot commit")
        reviews = gh_request("GET", prefix + "/pulls/" + str(args.pilot_pr) + "/reviews?per_page=100")
        check_runs = gh_request("GET", prefix + "/commits/" + sha + "/check-runs?per_page=100").get("check_runs", [])
        merge_sha = pr.get("merge_commit_sha")
        if merge_sha and merge_sha != sha and re.fullmatch(r"[a-f0-9]{40}",merge_sha):
            check_runs += gh_request("GET", prefix + "/commits/" + merge_sha + "/check-runs?per_page=100").get("check_runs", [])
        eligible = set()
        for name in {r["user"]["login"] for r in reviews if r.get("user")}:
            if name == pr["user"]["login"] or not re.fullmatch(r"[A-Za-z0-9-]+",name):
                continue
            permission = gh_request("GET", prefix + "/collaborators/" + name + "/permission").get("permission")
            if permission in ("admin", "maintain", "write"):
                eligible.add(name)
        verify_pilot(pr, reviews, check_runs, main_sha, eligible)
        # Bind required checks to the GitHub Actions app; do not allow arbitrary status producers.
        apps = {c["app"]["id"] for c in check_runs if c.get("name") in CHECKS and c.get("conclusion") == "success" and c.get("app", {}).get("slug") == "github-actions"}
        if len(apps) != 1:
            raise ValueError("ambiguous required-check source")
        app_id = apps.pop()
        policy = dict(MAIN_POLICY, required_status_checks={"strict": True, "checks": [{"context": n, "app_id": app_id} for n in CHECKS]})
        main_url = prefix + "/branches/main/protection"
        lease_url = prefix + "/branches/zeenet%2Flease/protection"
        # Do not silently downgrade existing unrelated protection or risk lockout.
        before_main = gh_request("GET", main_url, allow_404=True)
        before_lease = gh_request("GET", lease_url, allow_404=True)
        if not before_main or before_main.get("restrictions") or before_main.get("required_pull_request_reviews") or before_main.get("required_status_checks") or before_lease or any(enabled(before_main,k) for k in ("lock_branch","required_signatures","required_conversation_resolution","allow_fork_syncing","block_creations")):
            raise ValueError("unexpected existing protections; independently reconcile before apply")
        if gh_request("GET", prefix + "/branches/main")["commit"]["sha"] != main_sha:
            raise ValueError("main advanced; revalidate pilot")
        gh_request("PUT", lease_url, LEASE_POLICY)
        gh_request("PUT", main_url, policy)
        readback(gh_request("GET", main_url), gh_request("GET", lease_url), app_id)
        print("PASS protection readback; real second-member negative tests remain required")
    except (ToolError, ValueError, KeyError) as exc:
        print("BLOCKED: " + type(exc).__name__ + "; re-read both protections before any retry", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
