import io
import json
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import zn_ci_lease
import zn_context
import zn_health_probe
import zn_lease
import zn_phase_b
import zn_quality


class TddGateTests(unittest.TestCase):
    def test_docs_only_allowed(self):
        zn_quality.test_pairing(["docs/readme.md"])

    def test_backend_requires_test(self):
        with self.assertRaises(ValueError):
            zn_quality.test_pairing(["app/Service.php"])
        zn_quality.test_pairing(["app/Service.php", "tests/Feature/ServiceTest.php"])
        with self.assertRaises(ValueError):
            zn_quality.test_pairing(["app/Service.php", "tests/Feature/ServiceTest.php"], ["app/Service.php"])

    def test_frontend_and_tooling_require_tests(self):
        for path in ("web/src/component.tsx", "tools/zn_health_probe.py"):
            with self.assertRaises(ValueError):
                zn_quality.test_pairing([path])
        zn_quality.test_pairing(["web/src/component.tsx", "tools/p2_components.mjs"])
        zn_quality.test_pairing(["tools/zn_health_probe.py", "tools/tests/test_engineering.py"])

    def test_shell_check_path_is_posix_for_bash(self):
        from pathlib import PureWindowsPath
        self.assertEqual(
            zn_quality.shell_check_path(PureWindowsPath(r"E:\repo\infra\install-php.sh")),
            "E:/repo/infra/install-php.sh",
        )


class LeaseGateTests(unittest.TestCase):
    def setUp(self):
        self.now = time.time()
        self.base = "a" * 40
        self.lease = zn_lease.new_lease("starqom", "dev-12345678-1234-1234-1234-123456789abc", self.base, 60, self.now, None)

    def test_valid(self):
        zn_ci_lease.verify(self.lease, "starqom", self.base, self.base, self.now)

    def test_reject_other_owner_expiry_stale(self):
        for author, base, current, now in (("other", self.base, self.base, self.now),
            ("starqom", self.base, self.base, self.now + 61),
            ("starqom", self.base, "b" * 40, self.now)):
            with self.assertRaises(ValueError):
                zn_ci_lease.verify(self.lease, author, base, current, now)


class ProbeTests(unittest.TestCase):
    def test_origin_requires_https_except_loopback(self):
        self.assertEqual(zn_health_probe.target("http://127.0.0.1:18080/"), "http://127.0.0.1:18080")
        for value in ("http://example.invalid", "https://example.invalid/?q=x", "https://user@example.invalid", "https://example.invalid/path"):
            with self.assertRaises(ValueError):
                zn_health_probe.target(value)

    @patch("zn_health_probe.read_json")
    def test_revision_and_latency(self, read):
        replies = [({"status":"ok"}, 2), ({"status":"ready","postgres":True,"redis":True}, 3), ({"api":"v1","revision":"abcdef0"}, 1)]
        read.side_effect = replies
        self.assertEqual(zn_health_probe.probe("https://example.invalid", "abcdef0", budget_ms=10)["status"], "PASS")
        read.side_effect = replies
        with self.assertRaises(ValueError):
            zn_health_probe.probe("https://example.invalid", "abcdef1")
        read.side_effect = replies
        with self.assertRaises(ValueError):
            zn_health_probe.probe("https://example.invalid", budget_ms=1)


class ProtectionTests(unittest.TestCase):
    def test_requires_independent_same_head_review_and_actions(self):
        sha = "a" * 40
        base = "b" * 40
        pr = {"state":"open","draft":False,"base":{"ref":"main","sha":base},"head":{"sha":sha},"user":{"login":"starqom"}}
        reviews = [{"state":"APPROVED","commit_id":sha,"user":{"login":"reader"}}]
        checks = [{"name":n,"head_sha":sha,"status":"completed","conclusion":"success","app":{"slug":"github-actions"}} for n in zn_phase_b.CHECKS]
        zn_phase_b.verify_pilot(pr,reviews,checks,base,{"reader"})
        with self.assertRaises(ValueError):
            zn_phase_b.verify_pilot(pr,[],checks,base,{"reader"})
        with self.assertRaises(ValueError):
            zn_phase_b.verify_pilot(pr,reviews,checks[:-1],base,{"reader"})
        with self.assertRaises(ValueError):
            zn_phase_b.verify_pilot(pr,reviews,checks,base,set())
        with self.assertRaises(ValueError):
            zn_phase_b.verify_pilot(pr,reviews+[dict(reviews[0],state="DISMISSED",id=2)],checks,base,{"reader"})
        with self.assertRaises(ValueError):
            zn_phase_b.verify_pilot(pr,reviews,checks+[dict(checks[0],conclusion="failure",id=2)],base,{"reader"})
        with self.assertRaises(ValueError):
            zn_phase_b.verify_pilot(pr,reviews,checks+[dict(checks[0],status="queued",conclusion=None,id=3,started_at=None)],base,{"reader"})
        merged = dict(pr, merge_commit_sha="c" * 40)
        with self.assertRaises(ValueError):
            zn_phase_b.verify_pilot(merged,reviews,checks+[dict(checks[0],head_sha="c" * 40,conclusion="failure",id=4)],base,{"reader"})


class ContextTests(unittest.TestCase):
    def test_consolidated_context_has_existing_unique_paths_and_hints(self):
        for role in zn_context.ROLES:
            result = zn_context.context("governance", role)
            self.assertEqual(len(result["read_on_demand"]), len(set(result["read_on_demand"])))
            self.assertTrue(set(result["section_hints"]).issubset(result["read_on_demand"]))
        result = zn_context.context("governance", "qa")
        self.assertIn("Consolidated Security and Access Requirements", result["section_hints"]["docs/01-requirements/business-requirements.md"])

    def test_six_roles(self):
        self.assertEqual(len(zn_context.ROLES), 6)


if __name__ == "__main__":
    unittest.main()


class ProductionReadinessTests(unittest.TestCase):
    def test_exact_boolean_and_schema_required(self):
        import zn_production_gate as gate
        self.assertFalse(gate.ready({'schema': 'zeenet-production-readiness-v1', 'enabled': False}))
        self.assertTrue(gate.ready({'schema': 'zeenet-production-readiness-v1', 'enabled': True}))
        for value in (None, {}, {'schema': 'wrong', 'enabled': True}, {'schema': 'zeenet-production-readiness-v1', 'enabled': 'true'}, {'schema': 'zeenet-production-readiness-v1', 'enabled': 1}, {'schema': 'zeenet-production-readiness-v1', 'enabled': True, 'extra': True}):
            with self.assertRaises(ValueError):
                gate.ready(value)

    def test_checked_in_policy_is_valid(self):
        import zn_production_gate as gate
        root = Path(__file__).resolve().parents[2]
        policy = json.loads((root / 'release/production-readiness.json').read_text(encoding='utf-8'))
        self.assertIsInstance(gate.ready(policy), bool)
