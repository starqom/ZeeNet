#!/usr/bin/env python3
"""Read-only GitHub server-side access-control probe for ZeeNet V5 P0-05.

Calls `gh api` GET endpoints only. It does not change repository visibility,
branches, protection, rulesets, collaborators, invitations, Actions, or secrets,
and it never prints emails, tokens, or raw API error bodies. The output is a
public-safe snapshot of the current remote state plus relevant capability flags;
it is not a substitute for a real second-member viewer/unauthorized-push test.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def gh_get(endpoint: str, allow_missing: bool = False):
    """Return (data, state) where state is 'ok' or 'missing'/'unavailable'."""
    env = dict(os.environ)
    env["GH_PROMPT_DISABLED"] = "1"
    env.setdefault("NO_COLOR", "1")
    proc = subprocess.run(
        [
            "gh",
            "api",
            "--method",
            "GET",
            "-H",
            "Accept: application/vnd.github+json",
            "-H",
            "X-GitHub-Api-Version: 2022-11-28",
            endpoint,
        ],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=30,
        check=False,
    )
    if proc.returncode == 0:
        try:
            return json.loads(proc.stdout.decode("utf-8")), "ok"
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RuntimeError("GitHub API returned unreadable JSON for %s" % endpoint) from exc
    if allow_missing and proc.returncode != 0:
        combined = (proc.stdout + proc.stderr).decode("utf-8", "replace").lower()
        if "http 404" in combined or "http 409" in combined:
            return None, "missing"
        if "http 403" in combined:
            return None, "unavailable"
    raise RuntimeError("GitHub API GET failed for %s (exit %s)" % (endpoint, proc.returncode))


def list_count(endpoint: str) -> int:
    data, _ = gh_get(endpoint)
    if isinstance(data, list):
        return len(data)
    if isinstance(data, dict) and isinstance(data.get("total_count"), int):
        return data["total_count"]
    raise RuntimeError("unexpected list payload for %s" % endpoint)


def summarize_protection(data):
    if data is None:
        return {
            "present": None,
            "detail": "unavailable_with_current_token",
        }
    if not isinstance(data, dict):
        raise RuntimeError("unexpected branch protection payload shape")
    pr = data.get("required_pull_request_reviews") or {}
    sc = data.get("required_status_checks") or {}
    return {
        "present": True,
        "enforce_admins": bool((data.get("enforce_admins") or {}).get("enabled")),
        "required_reviews": bool(pr),
        "dismiss_stale_reviews": bool(pr.get("dismiss_stale_reviews")),
        "require_code_owner_reviews": bool(pr.get("require_code_owner_reviews")),
        "required_approving_review_count": pr.get("required_approving_review_count"),
        "required_status_checks": bool(sc),
        "strict_status_checks": bool(sc.get("strict")),
        "allow_force_pushes": bool((data.get("allow_force_pushes") or {}).get("enabled")),
        "allow_deletions": bool((data.get("allow_deletions") or {}).get("enabled")),
        "required_linear_history": bool((data.get("required_linear_history") or {}).get("enabled")),
        "required_signatures": bool((data.get("required_signatures") or {}).get("enabled")),
        "lock_branch": bool((data.get("lock_branch") or {}).get("enabled")),
        "push_restrictions": bool((data.get("restrictions") or {}).get("users") or (data.get("restrictions") or {}).get("teams") or (data.get("restrictions") or {}).get("apps")),
    }


def collect(repo: str) -> dict:
    repo_info, _ = gh_get("repos/%s" % repo)
    if not isinstance(repo_info, dict):
        raise RuntimeError("unexpected repository payload shape")
    default_branch = repo_info.get("default_branch") or "main"

    protection_raw, protection_state = gh_get(
        "repos/%s/branches/%s/protection" % (repo, default_branch), allow_missing=True
    )
    if protection_state == "missing":
        protection = {"present": False, "detail": "unprotected"}
    elif protection_state == "unavailable":
        protection = {"present": None, "detail": "unavailable_with_current_token"}
    else:
        protection = summarize_protection(protection_raw)
    rules_raw, _ = gh_get("repos/%s/rules/branches/%s" % (repo, default_branch))
    if not isinstance(rules_raw, list):
        raise RuntimeError("unexpected branch rules payload shape")
    for rule in rules_raw:
        if not isinstance(rule, dict):
            raise RuntimeError("unexpected branch rule entry shape")
    rulesets_raw, _ = gh_get("repos/%s/rulesets" % repo)
    if not isinstance(rulesets_raw, list):
        raise RuntimeError("unexpected rulesets payload shape")
    for item in rulesets_raw:
        if not isinstance(item, dict):
            raise RuntimeError("unexpected ruleset entry shape")

    collaborators_raw, _ = gh_get("repos/%s/collaborators?per_page=100" % repo)
    if not isinstance(collaborators_raw, list):
        raise RuntimeError("unexpected collaborators payload shape")
    collaborators = []
    for entry in collaborators_raw:
        if not isinstance(entry, dict):
            raise RuntimeError("unexpected collaborator entry shape")
        permissions = entry.get("permissions") or {}
        if not isinstance(permissions, dict):
            raise RuntimeError("unexpected collaborator permissions shape")
        collaborators.append(
            {
                "login": str(entry.get("login", "")),
                "role_name": str(entry.get("role_name", "")),
                "admin": bool(permissions.get("admin")),
                "push": bool(permissions.get("push")),
            }
        )
    collaborators.sort(key=lambda item: item["login"])

    actions_permissions, _ = gh_get("repos/%s/actions/permissions" % repo)
    if not isinstance(actions_permissions, dict):
        raise RuntimeError("unexpected Actions permissions payload shape")
    workflow_permissions, _ = gh_get("repos/%s/actions/permissions/workflow" % repo)
    if not isinstance(workflow_permissions, dict):
        raise RuntimeError("unexpected workflow permissions payload shape")
    user_raw, _ = gh_get("user")
    if not isinstance(user_raw, dict):
        raise RuntimeError("unexpected viewer payload shape")
    orgs_raw, _ = gh_get("user/orgs")
    if not isinstance(orgs_raw, list):
        raise RuntimeError("unexpected organizations payload shape")

    security = repo_info.get("security_and_analysis") or {}
    if not isinstance(security, dict):
        raise RuntimeError("unexpected security payload shape")
    viewer_permissions = repo_info.get("permissions") or {}
    if not isinstance(viewer_permissions, dict):
        raise RuntimeError("unexpected viewer permissions payload shape")

    return {
        "probe": "github_read_only",
        "observed_at": utc_now(),
        "repo": repo_info.get("full_name") or repo,
        "visibility": repo_info.get("visibility"),
        "private": bool(repo_info.get("private")),
        "default_branch": default_branch,
        "archived": bool(repo_info.get("archived")),
        "disabled": bool(repo_info.get("disabled")),
        "viewer_login": user_raw.get("login"),
        "viewer_admin": bool(viewer_permissions.get("admin")),
        "viewer_2fa_observed": (
            "unknown"
            if user_raw.get("two_factor_authentication") is None
            else ("yes" if user_raw.get("two_factor_authentication") is True else "no")
        ),
        "user_orgs": len(orgs_raw),
        "collaborators": collaborators,
        "collaborator_count": len(collaborators),
        "invitations": list_count("repos/%s/invitations" % repo),
        "deploy_keys": list_count("repos/%s/keys" % repo),
        "webhooks": list_count("repos/%s/hooks" % repo),
        "environments": list_count("repos/%s/environments" % repo),
        "actions_secrets": list_count("repos/%s/actions/secrets" % repo),
        "actions_variables": list_count("repos/%s/actions/variables" % repo),
        "actions_enabled": bool(actions_permissions.get("enabled")),
        "actions_allowed": actions_permissions.get("allowed_actions"),
        "actions_default_token": workflow_permissions.get("default_workflow_permissions"),
        "actions_can_approve_pr": bool(workflow_permissions.get("can_approve_pull_request_reviews")),
        "actions_sha_pinning_required": bool(actions_permissions.get("sha_pinning_required")),
        "allow_auto_merge": bool(repo_info.get("allow_auto_merge")),
        "allow_update_branch": bool(repo_info.get("allow_update_branch")),
        "delete_branch_on_merge": bool(repo_info.get("delete_branch_on_merge")),
        "allow_merge_commit": bool(repo_info.get("allow_merge_commit")),
        "allow_rebase_merge": bool(repo_info.get("allow_rebase_merge")),
        "allow_squash_merge": bool(repo_info.get("allow_squash_merge")),
        "has_issues": bool(repo_info.get("has_issues")),
        "has_projects": bool(repo_info.get("has_projects")),
        "has_wiki": bool(repo_info.get("has_wiki")),
        "has_discussions": bool(repo_info.get("has_discussions")),
        "secret_scanning": (security.get("secret_scanning") or {}).get("status"),
        "push_protection": (security.get("secret_scanning_push_protection") or {}).get("status"),
        "dependabot_security_updates": (security.get("dependabot_security_updates") or {}).get("status"),
        "branch_rules": [str(rule.get("type", "")) for rule in rules_raw],
        "ruleset_count": len(rulesets_raw),
        "rulesets": [
            {"name": item.get("name"), "target": item.get("target"), "enforcement": item.get("enforcement")}
            for item in rulesets_raw
        ],
        "main_protection": protection,
        "remote_mutations": "none",
        "scope_note": "current server state snapshot only; not a second-member viewer or unauthorized-push rejection test",
    }


def yes_no(value: bool) -> str:
    return "yes" if value else "no"


def print_text(data: dict) -> None:
    prot = data["main_protection"]
    prot_value = "unknown" if prot.get("present") is None else yes_no(bool(prot.get("present")))
    collab = ",".join("%s:%s" % (c["login"], c.get("role_name") or "unknown") for c in data["collaborators"]) or "none"
    print("probe=github_read_only")
    print("observed_at=%s" % data["observed_at"])
    print("repo=%s" % data["repo"])
    print("visibility=%s private=%s default_branch=%s archived=%s disabled=%s" % (
        data["visibility"], yes_no(data["private"]), data["default_branch"], yes_no(data["archived"]), yes_no(data["disabled"])
    ))
    print("viewer_login=%s viewer_admin=%s viewer_2fa_observed=%s user_orgs=%s" % (
        data["viewer_login"], yes_no(data["viewer_admin"]), data["viewer_2fa_observed"], data["user_orgs"]
    ))
    print("collaborators=%s detail=%s" % (data["collaborator_count"], collab))
    print("invitations=%s deploy_keys=%s webhooks=%s environments=%s actions_secrets=%s actions_variables=%s" % (
        data["invitations"], data["deploy_keys"], data["webhooks"], data["environments"], data["actions_secrets"], data["actions_variables"]
    ))
    print("actions_enabled=%s actions_allowed=%s actions_default_token=%s actions_can_approve_pr=%s sha_pinning_required=%s" % (
        yes_no(data["actions_enabled"]), data["actions_allowed"], data["actions_default_token"], yes_no(data["actions_can_approve_pr"]), yes_no(data["actions_sha_pinning_required"])
    ))
    print("secret_scanning=%s push_protection=%s dependabot_security_updates=%s" % (
        data["secret_scanning"], data["push_protection"], data["dependabot_security_updates"]
    ))
    print("main_protected=%s protection_detail=%s" % (prot_value, prot.get("detail", "present")))
    print("branch_rules=%s types=%s rulesets=%s" % (
        len(data["branch_rules"]), ",".join(data["branch_rules"]) or "none", data["ruleset_count"]
    ))
    methods = [name for name, key in (("merge", "allow_merge_commit"), ("rebase", "allow_rebase_merge"), ("squash", "allow_squash_merge")) if data[key]]
    print("merge_methods=%s auto_merge=%s delete_branch_on_merge=%s update_branch=%s" % (
        ",".join(methods) or "none", yes_no(data["allow_auto_merge"]), yes_no(data["delete_branch_on_merge"]), yes_no(data["allow_update_branch"])
    ))
    print("issues=%s projects=%s wiki=%s discussions=%s" % (
        yes_no(data["has_issues"]), yes_no(data["has_projects"]), yes_no(data["has_wiki"]), yes_no(data["has_discussions"])
    ))
    print("remote_mutations=%s" % data["remote_mutations"])
    print("scope_note=%s" % data["scope_note"])


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Read-only GitHub access-control probe for P0-05")
    parser.add_argument("--repo", default="starqom/ZeeNet", help="GitHub repository in owner/name form")
    parser.add_argument("--json", action="store_true", help="Print JSON instead of key=value lines")
    args = parser.parse_args(argv)
    if not REPO_RE.fullmatch(args.repo) or args.repo.count("/") != 1:
        print("ERROR[2]: --repo must be owner/name", file=sys.stderr)
        return 2
    try:
        data = collect(args.repo)
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        print("ERROR[2]: %s" % exc, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(data, ensure_ascii=True, sort_keys=True, indent=2))
    else:
        print_text(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
