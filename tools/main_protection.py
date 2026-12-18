#!/usr/bin/env python3
"""Plan (default, read-only) or apply (owner-confirmed) GitHub protection for main.

The prepared Phase A change protects the default branch `main` against force
pushes and deletion, enforces those rules for administrators where GitHub
supports it, and requires linear history. It intentionally does not require
pull-request reviews/status checks or restrict pushers: this personal public
repository has no second member, CI workflow, organization, or eligible
server-side lease gate yet.

`--apply` requires `--confirm-owner <repository-owner-login>` and an
authenticated owner/admin `gh` session. This script changes only classic
branch protection for the named branch; it never changes visibility,
collaborators, rulesets, Actions, secrets, or repository content, and never
prints tokens, emails, or raw API error bodies.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
BRANCH_RE = re.compile(r"^[A-Za-z0-9._/-]+$")
HTTP_RE = re.compile(r"http (\d{3})")

DESIRED = {
    "required_status_checks": None,
    "enforce_admins": True,
    "required_pull_request_reviews": None,
    "restrictions": None,
    "required_linear_history": True,
    "allow_force_pushes": False,
    "allow_deletions": False,
}


class ToolError(Exception):
    pass


def gh_request(method: str, endpoint: str, payload=None, allow_404: bool = False):
    env = dict(os.environ)
    env["GH_PROMPT_DISABLED"] = "1"
    env.setdefault("NO_COLOR", "1")
    cmd = [
        "gh",
        "api",
        "--method",
        method,
        "-H",
        "Accept: application/vnd.github+json",
        "-H",
        "X-GitHub-Api-Version: 2022-11-28",
    ]
    input_bytes = None
    if payload is not None:
        cmd += ["--input", "-"]
        input_bytes = json.dumps(payload, ensure_ascii=True, sort_keys=True).encode("utf-8")
    cmd.append(endpoint)
    try:
        proc = subprocess.run(
            cmd,
            env=env,
            input=input_bytes,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ToolError("GitHub CLI request could not be completed") from exc
    if proc.returncode != 0:
        combined = (proc.stdout + b"\n" + proc.stderr).decode("utf-8", "replace").lower()
        match = HTTP_RE.search(combined)
        status = match.group(1) if match else "unknown"
        if allow_404 and status == "404":
            return None
        raise ToolError("GitHub API %s failed for %s (HTTP %s)" % (method, endpoint, status))
    try:
        return json.loads(proc.stdout.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ToolError("GitHub API returned unreadable JSON for %s" % endpoint) from exc


def enabled(data, key) -> bool:
    value = data.get(key) if isinstance(data, dict) else None
    if isinstance(value, dict):
        return bool(value.get("enabled"))
    return bool(value)


def summarize_protection(data) -> str:
    if data is None:
        return "unprotected"
    if not isinstance(data, dict):
        raise ToolError("unexpected branch protection payload")
    return (
        "protected:force_pushes=%s,deletions=%s,enforce_admins=%s,linear_history=%s,"
        "pr_reviews=%s,status_checks=%s,push_restrictions=%s"
        % (
            "allowed" if enabled(data, "allow_force_pushes") else "blocked",
            "allowed" if enabled(data, "allow_deletions") else "blocked",
            "yes" if enabled(data, "enforce_admins") else "no",
            "yes" if enabled(data, "required_linear_history") else "no",
            "yes" if data.get("required_pull_request_reviews") else "no",
            "yes" if data.get("required_status_checks") else "no",
            "yes" if data.get("restrictions") else "no",
        )
    )


def verify_applied(data) -> None:
    if not isinstance(data, dict):
        raise ToolError("branch protection verification returned an unexpected payload")
    if not enabled(data, "enforce_admins"):
        raise ToolError("branch protection verification failed: enforce_admins is not enabled")
    if not enabled(data, "required_linear_history"):
        raise ToolError("branch protection verification failed: linear history is not required")
    if enabled(data, "allow_force_pushes"):
        raise ToolError("branch protection verification failed: force pushes are still allowed")
    if enabled(data, "allow_deletions"):
        raise ToolError("branch protection verification failed: deletions are still allowed")
    if data.get("required_pull_request_reviews") or data.get("required_status_checks") or data.get("restrictions"):
        raise ToolError("branch protection verification failed: unexpected Phase B restrictions are active")


def require_repo_context(repo: str, branch: str):
    info = gh_request("GET", "repos/%s" % repo)
    if not isinstance(info, dict):
        raise ToolError("unexpected repository payload")
    owner = info.get("owner") or {}
    owner_login = owner.get("login") if isinstance(owner, dict) else None
    default_branch = info.get("default_branch")
    permissions = info.get("permissions") or {}
    viewer = gh_request("GET", "user")
    viewer_login = viewer.get("login") if isinstance(viewer, dict) else None
    if not isinstance(owner_login, str) or not owner_login:
        raise ToolError("repository owner login is unavailable")
    if not isinstance(viewer_login, str) or not viewer_login:
        raise ToolError("authenticated viewer login is unavailable")
    if default_branch != branch:
        raise ToolError("requested branch is not the repository default branch")
    admin = bool(permissions.get("admin")) if isinstance(permissions, dict) else False
    protection = gh_request(
        "GET",
        "repos/%s/branches/%s/protection" % (repo, branch),
        allow_404=True,
    )
    return {
        "owner_login": owner_login,
        "viewer_login": viewer_login,
        "viewer_admin": admin,
        "default_branch": default_branch,
        "protection": protection,
    }


def print_plan(repo: str, branch: str, context: dict) -> None:
    print("mode=plan")
    print("repo=%s" % repo)
    print("branch=%s" % branch)
    print("repo_owner=%s" % context["owner_login"])
    print("viewer_login=%s" % context["viewer_login"])
    print("viewer_admin=%s" % ("yes" if context["viewer_admin"] else "no"))
    print("current=%s" % summarize_protection(context["protection"]))
    print("desired_force_pushes=blocked")
    print("desired_deletions=blocked")
    print("desired_enforce_admins=yes")
    print("desired_linear_history=required")
    print("desired_required_pr_reviews=not_enabled")
    print("desired_required_status_checks=not_enabled")
    print("desired_push_restrictions=not_enabled")
    print("apply_requires=--apply --confirm-owner %s" % context["owner_login"])
    print("owner_confirmation_required=yes")
    print("remote_mutations=none")
    print("phase_b_pending=second_member_review_and_lease_check_or_org_plan")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Plan or apply Phase A classic branch protection for the ZeeNet V5 main branch."
    )
    parser.add_argument("--repo", default="starqom/ZeeNet", help="GitHub repository in owner/name form")
    parser.add_argument("--branch", default="main", help="Default branch to protect (default: main)")
    parser.add_argument("--apply", action="store_true", help="Mutate remote branch protection (requires owner confirmation)")
    parser.add_argument(
        "--confirm-owner",
        help="Repository owner login confirming the exact Phase A change; required with --apply",
    )
    args = parser.parse_args(argv)
    if not REPO_RE.fullmatch(args.repo) or args.repo.count("/") != 1:
        print("ERROR[2]: --repo must be owner/name", file=sys.stderr)
        return 2
    if not BRANCH_RE.fullmatch(args.branch) or args.branch.startswith("-"):
        print("ERROR[2]: invalid branch name", file=sys.stderr)
        return 2
    try:
        context = require_repo_context(args.repo, args.branch)
        if not args.apply:
            print_plan(args.repo, args.branch, context)
            return 0
        if not args.confirm_owner:
            raise ToolError("--apply requires --confirm-owner <repository-owner-login>")
        if args.confirm_owner.lower() != context["owner_login"].lower():
            raise ToolError("--confirm-owner does not match the repository owner")
        if context["viewer_login"].lower() != context["owner_login"].lower():
            raise ToolError("authenticated gh viewer is not the repository owner")
        if not context["viewer_admin"]:
            raise ToolError("authenticated gh viewer lacks repository admin permission")
        before = summarize_protection(context["protection"])
        endpoint = "repos/%s/branches/%s/protection" % (args.repo, args.branch)
        gh_request("PUT", endpoint, payload=DESIRED)
        verified = gh_request("GET", endpoint)
        verify_applied(verified)
        print("mode=apply")
        print("repo=%s" % args.repo)
        print("branch=%s" % args.branch)
        print("owner_confirmed=yes")
        print("current_before=%s" % before)
        print("apply=PASS")
        print("main_protected=yes")
        print("force_pushes=blocked")
        print("deletions=blocked")
        print("enforce_admins=yes")
        print("linear_history=required")
        print("required_pr_reviews=not_enabled")
        print("required_status_checks=not_enabled")
        print("push_restrictions=not_enabled")
        print("remote_mutations=branch_protection_updated")
        print("limits=cooperative_lease_not_server_enforced; second_member_viewer_not_evidenced")
        return 0
    except ToolError as exc:
        print("ERROR[2]: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
