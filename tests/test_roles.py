"""Static OpenCode V2 contract checks. They do not prove a live model was invoked."""
from fnmatch import fnmatchcase
import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
AGENTS = ROOT / ".opencode/agents"
COMMANDS = ROOT / ".opencode/commands"
NAMES = {"zn-" + name for name in (
    "conductor token-optimizer pre-reporter checklist research prompt-engineer analyst "
    "product-manager backend frontend frontend-qa monitor police memory handoff phase-reporter"
).split()}
ENFORCER = "zn-shadcn-admin-enforcer"
CONFIG = json.loads((ROOT / "opencode.json").read_text(encoding="utf-8"))


def header(path):
    text = path.read_text(encoding="utf-8")
    initial, fields, body = text.split("---\n", 2)
    if initial or not body.strip():
        raise ValueError(path.name)
    return fields, body


def rules(name):
    fields, _ = header(AGENTS / (name + ".md"))
    matches = re.findall(r"^  - action: (\w+)\n    resource: (.+)\n    effect: (allow|deny|ask)$", fields, re.M)
    if not matches or len(matches) != fields.count("  - action: "):
        raise ValueError("Check the agent frontmatter")
    return [dict(action=a, resource=r.strip('"'), effect=e) for a, r, e in matches]


def effect(name, action, resource):
    result = "ask"
    for r in CONFIG["permissions"] + rules(name):
        if fnmatchcase(action, r["action"]) and fnmatchcase(resource, r["resource"]):
            result = r["effect"]
    return result


class TeamRoles(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(NAMES, {p.stem for p in AGENTS.glob("*.md")})
        self.assertEqual(CONFIG["default_agent"], "zn-conductor")
        prompt = header(AGENTS / "zn-conductor.md")[1]
        for name in NAMES:
            fields, body = header(AGENTS / (name + ".md"))
            mode = "primary" if name == "zn-conductor" else "subagent"
            self.assertIn("mode: " + mode + "\n", fields)
            self.assertIn("UI-BASE-01", body)
            if mode == "subagent":
                self.assertIn(name, prompt)
                self.assertEqual(effect("zn-conductor", "subagent", name), "allow")
            self.assertEqual(effect(name, "subagent", "general"), "deny")
        order = ["zn-token-optimizer", "zn-pre-reporter", "zn-checklist", "zn-research", "zn-prompt-engineer"]
        indices = [prompt.index(n) for n in order]
        self.assertEqual(indices, sorted(indices))

    def test_commands_no_shell_expansion(self):
        for command in "first resume start handoff check connect template checklist".split():
            fields, body = header(COMMANDS / f"zn-{command}.md")
            self.assertIn("agent: zn-conductor", fields)
            self.assertIn("subagent: false", fields)
            self.assertNotIn("!`", body)

    def test_host_scope(self):
        for role in NAMES:
            for cmd,decision in [('host-check','allow'),('host-release','ask')]:
                expected=decision if role=='zn-conductor' else 'deny'
                self.assertEqual(effect(role,'shell','python -B tools/zn.py '+cmd),expected)

    def test_denials(self):
        for name in NAMES:
            for path in (".env", ".zeenet/local/writer.key", ".git/config", "web/src/.env.local",
                         "backend/data.dump", "tools/key.pem", "tools/host/.env"):
                for action in ("read", "edit"):
                    self.assertEqual(effect(name, action, path), "deny", (name, action, path))
            for command in ("git push origin main", "python -B tools/zn.py deploy", "ssh host", "env"):
                self.assertEqual(effect(name, "shell", command), "deny")
            self.assertEqual(effect(name, "edit", ".zeenet/state/phases.json"), "deny")
            if name != "zn-conductor":
                self.assertEqual(effect(name, "subagent", "zn-backend"), "deny")
                self.assertEqual(effect(name, "shell", "python -B tools/zn.py checklist work P0-02"), "deny")

    def test_writers_and_reviewers(self):
        self.assertEqual(effect("zn-backend", "edit", "tools/zn.py"), "ask")
        self.assertEqual(effect("zn-conductor", "shell", "python -B tools/zn.py whoami"), "allow")
        self.assertEqual(effect("zn-conductor", "shell", "python -B tools/zn.py checklist work P0-02"), "ask")
        for role, path in (("zn-frontend", "web/src/main.tsx"), ("zn-backend", "backend/manage.py"),
                           ("zn-conductor", ".zeenet/reports/WORK-P0-01-R01.md")):
            self.assertEqual([n for n in NAMES if effect(n, "edit", path) == "allow"], [role])

    def test_skill_scope(self):
        for skill in ("unslop", ENFORCER):
            path = ROOT / ".agents/skills" / skill / "SKILL.md"
            self.assertIn("name: " + skill, header(path)[0])
            self.assertEqual(effect("zn-frontend-qa", "skill", skill), "allow")
            self.assertEqual(effect("zn-backend", "skill", skill), "deny")
        self.assertEqual(effect("zn-frontend", "skill", "unslop"), "deny")
        self.assertEqual(effect("zn-frontend", "skill", ENFORCER), "allow")
        self.assertIn("0217f8cb73af66f3cbf4141d5e0d00e1c5c30434",
                      header(ROOT / ".agents/skills" / ENFORCER / "SKILL.md")[1])
