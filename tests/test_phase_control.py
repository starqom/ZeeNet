"""Network-free, disposable phase fixtures. No project receipts are created."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools import phase_control as control, zn_checklist as ck
from tools.host.protocol import version


class PhaseControl(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        template = ck.read(ck.BASE)
        settings = ck.data(ck.PHASES)
        settings.pop("awaiting_start", None)
        for i, row in enumerate(settings["phases"]):
            row.update(status="pending" if i else "active", done=None)
            row.pop("evidence", None)
            row.pop("evidence_sha256", None)
        for context in (patch.object(ck, "ROOT", root),
                        patch.dict(os.environ, GIT_ALLOW_PROTOCOL="file", GIT_CONFIG_GLOBAL=os.devnull,
                                   GIT_CONFIG_NOSYSTEM="1")):
            context.start()
            self.addCleanup(context.stop)
        ck.write(ck.BASE, template)
        ck.write(ck.VIEW, template)
        ck.write(ck.PHASES, ck.asjson(settings))
        ck.write(ck.STATE, ck.asjson({"format": 1, "rows": {}}))

        def git(*args):
            return subprocess.check_output(["git", *args], cwd=root, text=True, timeout=15).strip()

        git("init", "-q", "-b", "main")
        git("add", "--", ck.BASE)
        git("-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
            "commit", "-qm", "Synthetic evidence")
        self.rev = git("rev-parse", "HEAD")
        self.v = version(self.rev)
        self.final = ck.SIDES + "Final-P0.md"
        self.dashboard = ck.SIDES + "Final-P1.md"
        ck.write(self.final, "PASS P0\nVERSION " + self.v + "\n")
        ck.write(self.dashboard, "PASS P1\nVERSION dashboard-01\n")

    def reject(self, *args):
        before = ck.rel(ck.PHASES).read_bytes()
        with self.assertRaises(ValueError):
            control.change(*args)
        self.assertEqual(ck.rel(ck.PHASES).read_bytes(), before)

    def complete(self, phase):
        records = {}
        facts = {
            "P0-05": dict(repo="starqom/ZeeNet", repo_id=1499613882, visibility="public",
                          push=True, same_target=True, remote_sha=self.rev, branch="main"),
            "P0-06": dict(two_devices=True, same_revision=True),
            "P0-12": dict(ftps=True, cron=True, passenger=True, postgres=True),
            "P0-13": dict(version=self.v),
            "P0-14": dict(version=self.v, backup_verified=True),
            "P0-15": dict(version=self.v, observed=self.v, healthy=True, seconds=180),
            "P0-16": dict(version=self.v, restored=self.v, failed_version="failed-02", healthy=True),
            "P0-18": dict(two_devices=True, same_revision=True),
            "P1-14": dict(real=True, version="dashboard-01", observed="dashboard-01"),
        }
        if phase == "P1":
            ck.write(control.graph_check.REPORT, '{"synthetic":true}\n')
            for key in control.graph_check.ROWS:
                facts[key] = dict(graph_sha256=ck.digest(control.graph_check.REPORT))
        roles = {
            "zn-conductor": "P0-01 P0-05 P0-18 P1-14",
            "zn-analyst": "P0-02 P1-02 P1-03 P1-04",
            "zn-api-qa": "P0-08",
            "zn-governance": "P0-09 P1-07 P1-13",
            "zn-frontend": "P0-10 P0-17 P1-06 P1-08 P1-09",
            "zn-frontend-qa": "P0-15 P1-10 P1-11 P1-12",
        }
        for tid in ck.catalog():
            if not tid.startswith(phase + "-"):
                continue
            actor = next((role for role, ids in roles.items() if tid in ids.split()), "zn-backend")
            reviewer = "zn-api-qa" if actor == "zn-governance" else "zn-governance"
            work, review = [ck.SIDES + prefix + tid + ".md" for prefix in ("W-", "R-")]
            fact = facts.get(tid, {})
            if tid in ck.LIVE:
                fact["real"] = True
            ck.write(work, f"Fixture {actor} {tid} {fact.get('version', '')}\n")
            ck.write(review, f"Fixture {reviewer}\nPASS {tid}\n")
            records[tid] = dict(actor=actor, reviewer=reviewer, trace="work-" + tid,
                                review_trace="review-" + tid, work=work, review=review,
                                revision=self.rev, scope=ck.LIVE.get(tid, "project"), facts=fact)
        batch = ck.SIDES + phase + "-Fixture.json"
        ck.write(batch, ck.asjson({"items": records}))
        state = ck.load()
        for tid in records:
            state["rows"][tid] = dict(s="ok", at="fixture", receipt=batch, hashes=ck.proof(tid, batch))
        ck.write(ck.STATE, ck.asjson(state))
        ck.write(ck.VIEW, ck.markdown(state["rows"]))
        return batch

    def test_incomplete_jump_and_lock(self):
        self.reject("done", "P0")
        self.reject("done", "P0", self.final)
        self.reject("done", "P1", self.dashboard)
        self.reject("start", "P1")
        self.reject("start", "P11")
        self.reject("done", "P11", self.final)
        self.reject("force", "P0", self.final)
        with ck.lock():
            with self.assertRaisesRegex(ValueError, "busy"):
                control.change("done", "P0", self.final)

    def test_mock_host_and_invalid_review_not_accepted(self):
        batch = self.complete("P0")
        for tid, field, value in (("P0-12", "real", False), ("P0-15", "seconds", 181),
                                  ("P0-05", "push", False), ("P0-06", "two_devices", False),
                                  ("P0-16", "healthy", False)):
            original = ck.read(batch)
            obj = ck.data(batch)
            obj["items"][tid]["facts"][field] = value
            ck.write(batch, ck.asjson(obj))
            with self.assertRaises(ValueError):
                ck.proof(tid, batch)
            self.reject("done", "P0", self.final)
            ck.write(batch, original)
        ck.write(ck.data(batch)["items"]["P0-15"]["review"], "Unreviewed")
        self.reject("done", "P0", self.final)

    def test_final_version_and_automatic_activation(self):
        self.complete("P0")
        original = ck.read(self.final)
        for text in ("PASS P0", "PASS P0\nVERSION wrong", original + "PASS P0\n",
                     original + "  VERSION wrong\n", original.replace("PASS P0", "PASS P1")):
            ck.write(self.final, text)
            self.reject("done", "P0", self.final)
        ck.write(self.final, original)
        (ck.ROOT / "web").mkdir()
        self.reject("done", "P0", self.final)
        (ck.ROOT / "web").rmdir()
        self.assertEqual(control.change("done", "P0", self.final), "P1")
        self.assertEqual(ck.phase(), "P1")
        ck.check(ck.load())
        self.reject("done", "P0", self.final)
        self.reject("start", "P1")
        ck.write(self.final, "tampered")
        with self.assertRaises(ValueError):
            ck.check(ck.load())

    def test_receipt_must_bind_deployed_revision(self):
        batch = self.complete("P0")
        obj = ck.data(batch)
        r = obj["items"]["P0-15"]
        wrong = "p0-" + "0" * 40
        r["facts"].update(version=wrong, observed=wrong)
        ck.write(r["work"], ck.read(r["work"]).replace(self.v, wrong))
        ck.write(self.final, "PASS P0\nVERSION " + wrong + "\n")
        ck.write(batch, ck.asjson(obj))
        state = ck.load()
        for tid, row in state["rows"].items():
            row["hashes"] = ck.proof(tid, batch)
        ck.write(ck.STATE, ck.asjson(state))
        self.reject("done", "P0", self.final)

    def test_changed_acceptance_during_verification(self):
        self.complete("P0")
        with patch.object(control.zn_template, "guard", side_effect=lambda root: ck.write(
                self.final, "Approval withdrawn\n")):
            self.reject("done", "P0", self.final)

    def test_graph_ui_dashboard_and_stop_before_p2(self):
        self.complete("P0")
        control.change("done", "P0", self.final)
        self.complete("P1")
        self.reject("done", "P1", self.dashboard)  # Real graph verifier rejects fixture.
        with patch.object(control.graph_check, "require_ready") as graph:
            self.reject("done", "P1", self.dashboard)  # Real template verifier rejects missing UI.
            graph.assert_called_once_with(ck.ROOT)
            with patch.object(control.zn_template, "guard") as ui:
                ck.write(self.dashboard, "PASS P1\nVERSION wrong\n")
                self.reject("done", "P1", self.dashboard)
                ck.write(self.dashboard, "PASS P1\nVERSION dashboard-01\n")
                self.assertEqual(control.change("done", "P1", self.dashboard), "WAITING")
                ui.assert_called_once_with(ck.ROOT, required=True, local=True)
        self.assertEqual(ck.phase(), "WAITING")
        self.assertEqual(ck.data(ck.PHASES)["awaiting_start"], "P2")
        ck.check(ck.load())
        self.reject("start", "P2")
        self.reject("done", "P2", self.dashboard)
