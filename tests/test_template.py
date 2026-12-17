"""Offline regression fixtures. No product files, remote fetches, builds or uploads."""
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zlib

from tools import zn_template as ui


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def fake_png(width, height, color):
    # Plain test fixtures in the temporary directory only, never acceptance assets.
    def chunk(name, body):
        return struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name + body))
    pixels = (b"\x00" + bytes([color]) * width) * height
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b""))


class TemplateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name).resolve()
        src = cls.src = cls.folder / "source repo"
        (src / "src").mkdir(parents=True)
        for group in ui.GROUPS:
            (src / "src" / (group + ".tsx")).write_text("export default " + repr(group))
        (src / "src.ts").write_text("fixture")
        (src / "index.html").write_text("<html></html>")
        (src / "src/main.tsx").write_text("test")
        (src / "LICENSE").write_text("fixture license")
        (src / "pnpm-lock.yaml").write_text("packages: {}")
        dump(src / "components.json", {})
        dump(src / "package.json", {"dependencies": {n: "0.0.0" for n in
             ("react", "vite", "@tanstack/react-router", "@tanstack/react-table", "typescript", "tailwindcss")}})
        def git(*args):
            env = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
            env.update(GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM="1",GIT_ALLOW_PROTOCOL="file")
            return subprocess.check_output(["git", "-c", "user.name=Offline Test", "-c",
                "user.email=fixture@example.invalid", *args], env=env, cwd=src).decode().strip()
        git("init", "--quiet", "-b", "main")
        git("add", ".")
        git("commit", "-qm", "test fixture")
        cls.sha = git("rev-parse", "HEAD")
        (src / "src/header.tsx").write_text("uncommitted source change")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=self.folder)
        self.addCleanup(tmp.cleanup)
        self.r = Path(tmp.name)
        self.states("done", "active")
        self.pin = patch.object(ui, "PIN", self.sha)
        validation = patch.object(ui, 'graph_ready')
        validation.start()
        self.addCleanup(validation.stop)
        self.pin.start()
        self.addCleanup(self.pin.stop)

    def states(self, a, b):
        dump(self.r / ".zeenet/state/phases.json", {"phases":[{"id":"P0","status":a},{"id":"P1","status":b}]})

    def test_incorrect_pin(self):
        with patch.object(ui, "PIN", "1"*40), self.assertRaises(ui.ERRORS):
            ui.origin(self.src)

    def test_no_web_in_p0(self):
        self.states("active","pending")
        self.assertIsNone(ui.guard(self.r))
        with self.assertRaises(ValueError):
            ui.seed(self.r,self.src)
        (self.r / "web").mkdir()
        with self.assertRaises(ValueError):
            ui.guard(self.r)

    def test_no_fabricated_web(self):
        dump(self.r / "web/package.json", {"name":"lookalike"})
        with self.assertRaises(ValueError):
            ui.verify(self.r)

    def test_snapshot_and_no_overwrite(self):
        ui.seed(self.r,self.src)
        self.assertEqual((self.r / "web/src/header.tsx").read_text(), "export default 'header'")
        self.assertFalse(any(ui.scan(self.r)[2].values()))
        with self.assertRaises(ValueError):
            ui.seed(self.r,self.src)

    def test_tree_tamper(self):
        base = ui.seed(self.r,self.src)
        base["files"].pop("src/header.tsx")
        dump(self.r / ui.BASE, base)
        with self.assertRaises(ValueError):
            ui.scan(self.r)

    def test_lock_block(self):
        ui.seed(self.r,self.src)
        for spec in ("vite@7.1.11","vite@7.3.7","axios@1.12.2"):
            (self.r / "web/pnpm-lock.yaml").write_text("packages:\n  '"+spec+"': {}")
            with self.assertRaises(ValueError):
                ui.versions(self.r/"web")

    def test_pending_or_no_captures(self):
        ui.seed(self.r,self.src)
        with self.assertRaises(ValueError):
            ui.draft(self.r)
        with self.assertRaises(ValueError):
            ui.verify(self.r)

    def approved_fixture(self):
        ui.seed(self.r,self.src)
        folder = self.r / ".zeenet/local/ui"
        folder.mkdir(parents=True)
        for idx, view in enumerate(ui.VIEWS):
            for device,w,h in [("desktop",1440,900),("mobile",390,844)]:
                (folder / f"{view}-{device}.png").write_bytes(fake_png(w,h,idx+1))
        rev = ui.draft(self.r)
        for g in ui.GROUPS:
            rev["components"][g] = dict(path=f"src/{g}.tsx",used_by="src/main.tsx",reason="test only")
        dump(self.r/rev["evidence"], rev["web_digest"])
        rev.update(qa="PASS",police="PASS")
        dump(self.r/ui.REVIEW, rev)
        return rev

    def test_changed_ui_requires_new_review(self):
        rev=self.approved_fixture()
        self.assertEqual(ui.guard(self.r,local=True),rev["web_digest"])
        (self.r/"web/src/theme.tsx").write_text("edited")
        with self.assertRaises(ValueError):
            ui.guard(self.r)

    def test_distinct_components(self):
        rev=self.approved_fixture()
        rev["components"]["layout"]["path"]="src/sidebar.tsx"
        dump(self.r/ui.REVIEW,rev)
        with self.assertRaises(ValueError):
            ui.verify(self.r)

    def test_changed_png(self):
        self.approved_fixture()
        (self.r/".zeenet/local/ui/rtl-mobile.png").write_bytes(fake_png(390,844,45))
        with self.assertRaises(ValueError):
            ui.verify(self.r,local=True)

    def test_graph_required_before_write(self):
        with patch.object(ui, "graph_ready", side_effect=ValueError("pending")):
            with self.assertRaises(ValueError):
                ui.seed(self.r,self.src)
        self.assertFalse((self.r/"web").exists())
