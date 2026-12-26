#!/usr/bin/env python3
"""Read only the requested ledger row and return canonical context paths."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROLES = {
    "product": ["docs/01-requirements/business-requirements.md", "docs/00-governance/gaps-and-missing-items.md"],
    "architect": ["docs/02-architecture/v5-architecture.md", "docs/02-architecture/module-boundaries.md", "docs/02-architecture/data-and-integration.md", "docs/02-architecture/openapi.json"],
    "backend": ["docs/02-architecture/module-boundaries.md", "docs/02-architecture/openapi.json", "docs/04-sms-engine/sms-engine-contract.md"],
    "frontend": ["docs/05-ui/ui-and-ux-standards.md", "docs/05-ui/page-map.md", "docs/02-architecture/openapi.json"],
    "qa": ["docs/06-operations/delivery-gates-and-evidence.md", "docs/01-requirements/business-requirements.md"],
    "platform": ["docs/06-operations/writer-lease-workflow.md", "docs/06-operations/engineering-workflow.md"],
}
SECTION_HINTS = {
    "product": {"docs/01-requirements/business-requirements.md": ["Business Requirements", "Consolidated Non-Functional Requirements"]},
    "qa": {"docs/01-requirements/business-requirements.md": ["Consolidated Security and Access Requirements"], "docs/06-operations/delivery-gates-and-evidence.md": ["Applicable gate and evidence only"]},
    "architect": {"docs/02-architecture/data-and-integration.md": ["Data and Integration", "Consolidated Security and Privacy Architecture"]},
    "backend": {"docs/04-sms-engine/sms-engine-contract.md": ["SMS Engine Contract and applicable campaign/inbox section only"]},
    "platform": {"docs/06-operations/engineering-workflow.md": ["Native CI and rollout", "Protected deploy integration", "Bootstrap production interlock"]},
}
CORE = ["AGENTS.md", "docs/00-governance/authority-and-change-control.md", "docs/PHASE_HANDOFF.md"]


def context(task, role, root=ROOT):
    data = json.loads((root / "docs/07-plan/plan-status.json").read_text(encoding="utf-8"))
    phase = None
    row = None
    if task != "governance":
        rows = [(p["id"], r) for p in data["phases"] for r in p["rows"] if r["id"] == task]
        if len(rows) != 1:
            raise ValueError("unrecognized task")
        phase, source = rows[0]
        row = {k: source.get(k) for k in ("id", "status", "task", "evidence_required", "compliance_note")}
    paths = list(dict.fromkeys(CORE + ROLES[role]))
    if any(not (root / p).is_file() for p in paths):
        raise ValueError("canonical context path missing")
    return {"role": role, "task": task, "ledger": "docs/07-plan/plan-status.json",
            "phase": phase, "row": row, "read_on_demand": paths, "section_hints": SECTION_HINTS.get(role, {}),
            "instruction": "Read only relevant sections; full receipt stays in ledger. Do not infer authority from this output."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", required=True)
    parser.add_argument("--role", choices=sorted(ROLES), required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(context(args.task, args.role), ensure_ascii=False, indent=2))
    except (ValueError, KeyError, OSError):
        parser.exit(2, "Context unavailable; verify row, role and canonical paths.\n")


if __name__ == "__main__":
    main()
