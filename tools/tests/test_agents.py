import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import zn_agents as agents
import zn_context


class AgentRegistryTests(unittest.TestCase):
    def test_exact_roles_and_retirement_mapping(self):
        self.assertEqual(set(agents.ROLES), set(zn_context.ROLES))
        self.assertEqual(len(agents.ROLES), 6)
        self.assertEqual(len(agents.RETIRED), 10)
        self.assertTrue(set(agents.RETIRED.values()).issubset({f"zn-{r}" for r in agents.ROLES}))
        self.assertTrue(set(agents.RETIRED).isdisjoint({f"zn-{r}" for r in agents.ROLES}))

    def test_tracked_registry_rejects_drift(self):
        root = Path(__file__).resolve().parents[2]
        paths = {f".github/agents/zn-{r}.agent.md" for r in agents.ROLES} | {f".opencode/agents/zn-{r}.md" for r in agents.ROLES}
        agents.check_tracked(root, paths)
        with self.assertRaises(ValueError):
            agents.check_tracked(root, paths | {".opencode/agent/zn-analyst.md"})
        with self.assertRaises(ValueError):
            agents.check_tracked(root, paths - {".opencode/agents/zn-qa.md"})

    def test_versioned_profiles_and_permissions(self):
        root = Path(__file__).resolve().parents[2]
        agents.verify_profiles(root)
        for role in agents.ROLES:
            body = agents.render_opencode(root, role)
            self.assertIn("mode: subagent", body)
            self.assertIn("  task: deny", body)
            self.assertIn("  external_directory: deny", body)
            effect = "ask" if role in agents.WRITERS else "deny"
            self.assertIn(f"  edit: {effect}", body)
            self.assertIn(f"  bash: {effect}", body)


class LocalAgentMigrationTests(unittest.TestCase):
    def create(self, root, rel, contents="profile"):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(contents, encoding="utf-8")
        return p

    def create_canonical(self, root, role):
        profile = self.create(
            root,
            f".github/agents/zn-{role}.agent.md",
            f"---\nname: zn-{role}\ndescription: Test {role}.\ntools: [read, search]\n---\nRole key: {role}.\n",
        )
        return self.create(root, f".opencode/agents/zn-{role}.md", agents.render_opencode(root, role))

    def test_stale_active_profile_in_canonical_directory_is_migrated(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.create_canonical(root, "qa")
            stale = root / ".opencode/agents/zn-qa.md"
            stale.write_text("old local active-name profile", encoding="utf-8")
            info = agents.audit_local(root)
            self.assertEqual([c["path"] for c in info["candidates"]], [".opencode/agents/zn-qa.md"])
            backup = agents.quarantine(root, info["candidates"], set())
            self.assertFalse(stale.exists())
            self.assertEqual(
                (backup / ".opencode/agents/zn-qa.md").read_text(encoding="utf-8"),
                "old local active-name profile",
            )

    def test_dry_run_and_reversible_migration(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            old = self.create(root, ".opencode/agent/zn-analyst.md", "old analyst")
            duplicate = self.create(root, ".zeenet/local/opencode/agents/zn-qa.md", "local QA")
            canonical = self.create_canonical(root, "qa")
            custom = self.create(root, ".opencode/agents/other-team.md", "custom")
            info = agents.audit_local(root)
            self.assertEqual(len(info["candidates"]), 2)
            self.assertTrue(old.exists())
            self.assertTrue(duplicate.exists())
            backup = agents.quarantine(root, info["candidates"], set())
            self.assertFalse(old.exists())
            self.assertFalse(duplicate.exists())
            self.assertEqual(canonical.read_text(encoding="utf-8"), agents.render_opencode(root, "qa"))
            self.assertEqual(custom.read_text(encoding="utf-8"), "custom")
            self.assertEqual((backup / ".opencode/agent/zn-analyst.md").read_text(), "old analyst")
            self.assertEqual((backup / ".zeenet/local/opencode/agents/zn-qa.md").read_text(), "local QA")
            self.assertEqual(len(json.loads((backup / "manifest.json").read_text())["moved"]), 2)
            self.assertEqual(agents.audit_local(root)["candidates"], [])

    def test_tracked_and_unknown_never_moved(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            old = self.create(root, ".opencode/agent/zn-devops.md")
            unknown = self.create(root, ".opencode/agents/zn-other.md")
            info = agents.audit_local(root)
            self.assertEqual(info["unknown"], [".opencode/agents/zn-other.md"])
            with self.assertRaises(ValueError):
                agents.quarantine(root, info["candidates"], {".opencode/agent/zn-devops.md"})
            self.assertTrue(old.exists())
            self.assertTrue(unknown.exists())

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as e:
            root = Path(d)
            outside = Path(e) / "zn-analyst.md"
            outside.write_text("outside", encoding="utf-8")
            p = root / ".opencode/agent/zn-analyst.md"
            p.parent.mkdir(parents=True)
            try:
                p.symlink_to(outside)
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation unavailable")
            with self.assertRaises(ValueError):
                agents.audit_local(root)
            self.assertEqual(outside.read_text(), "outside")

    def test_partial_failure_restores_originals(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            first = self.create(root, ".opencode/agent/zn-analyst.md", "first")
            second = self.create(root, ".opencode/agent/zn-database.md", "second")
            original = Path.rename
            def fail_second(path, target):
                if path == second:
                    raise OSError("synthetic migration failure")
                return original(path, target)
            with patch.object(Path, "rename", fail_second):
                with self.assertRaises(OSError):
                    agents.quarantine(root, agents.audit_local(root)["candidates"], set())
            self.assertEqual(first.read_text(), "first")
            self.assertEqual(second.read_text(), "second")

    def test_replaced_same_path_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            path = self.create(root, ".opencode/agent/zn-analyst.md", "old")
            plan = agents.audit_local(root)["candidates"]
            path.write_text("new version with changed size", encoding="utf-8")
            with self.assertRaises(ValueError):
                agents.quarantine(root, plan, set())
            self.assertEqual(path.read_text(), "new version with changed size")

    def test_tracked_ancestor_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            path = self.create(root, ".opencode/agent/zn-analyst.md")
            with self.assertRaises(ValueError):
                agents.quarantine(root, agents.audit_local(root)["candidates"], {".opencode/agent"})
            self.assertTrue(path.exists())

    def test_stale_plan_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.create(root, ".opencode/agent/zn-analyst.md")
            info = agents.audit_local(root)
            self.create(root, ".opencode/agent/zn-database.md")
            with self.assertRaises(ValueError):
                agents.quarantine(root, info["candidates"], set())


if __name__ == "__main__":
    unittest.main()
