"""Synthetic *isolated* receipts. No product phase, installation or shell tool is run."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from tools import graph_check as gf, zn_checklist as ck


class GraphChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.private = self.root / gf.LOCAL
        self.private.mkdir(parents=True)
        self.path = self.root / gf.REPORT
        self.path.parent.mkdir(parents=True)
        self.source = self.root / "tools/example.py"
        self.source.parent.mkdir()
        self.source.write_bytes(b"n = 2\n")
        wheel = self.private / "graphifyy.whl"
        with zipfile.ZipFile(wheel, "w") as archive:
            archive.writestr("graphifyy-0.0.1.dist-info/METADATA", "Name: graphifyy\nVersion: 0.0.1\n")
        cli = self.private / ("venv/Scripts/graphify.exe" if os.name == "nt" else "venv/bin/graphify")
        cli.parent.mkdir(parents=True)
        cli.write_bytes(b"non executable sample data")
        cli.chmod(0o700)
        graph = self.private / "graph.json"
        graph.write_bytes(b'{"nodes":[{"id":1},{"id":2}],"links":[{"source":1,"target":2}]}')
        self.rows = {k: {"s": "ok", "receipt": ".zeenet/reports/" + k + ".json"} for k in gf.ROWS}
        for mock in (patch.object(ck, "ROOT", self.root),
                     patch.object(ck, "check"), patch.object(ck, "load", return_value={"rows": self.rows}),
                     patch.object(gf, "git", return_value=b"tools/example.py\0")):
            mock.start()
            self.addCleanup(mock.stop)
        run = dict(correct=True, input=1, output=2, cached=0)
        self.doc = dict(
            real=True, revision="ab"*20, package="graphifyy", version="0.0.1",
            upstream_commit="cd"*20, license="test", backend="local", at="2000-01-01T00:00:00Z",
            wheel_sha256=gf.sha(wheel.read_bytes()), scope_sha256=gf.fingerprint(self.root),
            checks={k: dict(passed=True, evidence_sha256=gf.sha(k.encode())) for k in gf.GATES},
            benchmark=dict(cold_handoff=True, model="fixture", tokenizer="fixture", index_tokens=1,
                           tasks={t: dict(on=run.copy(), off=run.copy()) for t in gf.DRILLS}))
        self.path.write_text(json.dumps(self.doc))
        digest = ck.digest(gf.REPORT)
        for k, item in self.rows.items():
            (self.root / item["receipt"]).write_text(json.dumps({"items": {k: {"facts": {"graph_sha256": digest}}}}))
        self.run_doc = dict(real=True, report_sha256=digest, version="0.0.1", cli_sha256=gf.sha(cli.read_bytes()),
                            smoke=True, query=True, privacy=True, revision="ab"*20,
                            scope_sha256=gf.fingerprint(self.root), graph_sha256=gf.sha(graph.read_bytes()))
        (self.private / "run.json").write_text(json.dumps(self.run_doc))

    def test_controlled_fixture_and_checklist_change(self):
        gf.require_ready(self.root)
        self.rows["P1-03"]["s"] = "work"
        with self.assertRaisesRegex(ValueError, "P1-03"):
            gf.require_ready(self.root)

    def test_source_change_only(self):
        (self.root / "PROJECT_STATE.json").write_text("handoff")
        self.source.write_bytes(b"n = 2\r\n")
        gf.require_ready(self.root)
        self.source.write_bytes(b"n = 3\n")
        with self.assertRaisesRegex(ValueError, "stale graph"):
            gf.require_ready(self.root)

    def test_local_artifact_tampering(self):
        for name in ("graph.json", "graphifyy.whl", "run.json"):
            with self.subTest(name=name):
                f = self.private / name
                raw = f.read_bytes()
                f.write_bytes(b"{}")
                with self.assertRaises(ValueError):
                    gf.require_ready(self.root)
                f.write_bytes(raw)

    def test_missing_gate(self):
        self.doc["checks"].pop("GF-04")
        with self.assertRaises(ValueError):
            gf.valid_report(self.root, self.doc)

    def test_approval_substitution(self):
        self.doc["at"] = "2001-02-03T00:00:00Z"
        self.path.write_text(json.dumps(self.doc))
        with self.assertRaisesRegex(ValueError, "not reviewed"):
            gf.require_ready(self.root)

    def test_incomplete_or_failed_benchmark(self):
        tasks = self.doc["benchmark"]["tasks"]
        tasks["H02"]["off"]["correct"] = False
        with self.assertRaises(ValueError):
            gf.valid_report(self.root, self.doc)
        del tasks["H02"]
        with self.assertRaises(ValueError):
            gf.valid_report(self.root, self.doc)

    def test_invalid_cli_rejected(self):
        self.run_doc["smoke"] = False
        (self.private / "run.json").write_text(json.dumps(self.run_doc))
        with self.assertRaisesRegex(ValueError, "smoke/query"):
            gf.require_ready(self.root)
