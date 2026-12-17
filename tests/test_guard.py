"""Public-boundary regression tests use disposable local repositories only."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools import guard


class GuardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        env = patch.dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                         GIT_ALLOW_PROTOCOL="file")
        env.start()
        self.addCleanup(env.stop)
        for key in ("GIT_INDEX_FILE", "GIT_DIR", "GIT_WORK_TREE"):
            os.environ.pop(key, None)
        self.git("init", "-q", "-b", "main")
        self.write(".gitignore", ".env\n.zeenet/scores/\n")
        self.write("tools/اول.py", "x = 1\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Test", "-c", "user.email=local@example.invalid", *args],
            cwd=self.root, stderr=subprocess.PIPE, text=True).strip()

    def write(self, name, text):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode() if isinstance(text, str) else text)

    def test_change_list_includes_both_sides_and_deletion(self):
        self.git("mv", "tools/اول.py", "tools/نام دوم.py")
        self.write("tests/new.py", "# one\n")
        self.write(".env", "private")
        names = guard.changes(self.root)
        self.assertCountEqual(names, ["tools/اول.py", "tools/نام دوم.py", "tests/new.py"])
        scores = guard.score_changes(self.root, names)
        self.assertEqual(set(scores), set(names))
        rows = [json.loads(x) for x in (self.root/".zeenet/scores/monitor.jsonl").read_text().splitlines()]
        self.assertEqual(sum(r["status"] == "deleted" for r in rows), 1)
        self.assertCountEqual(guard.changes(self.root), names)

    def test_only_exact_candidate_matters(self):
        before = self.git("rev-parse", "HEAD")
        self.write("tools/اول.py", "not valid !!!")
        self.git("add", ".")
        self.write("tools/اول.py", "x=2\n")
        self.assertEqual(guard.audit(self.root, "HEAD")["tools/اول.py"], 100)
        with self.assertRaises(ValueError):
            guard.audit(self.root, self.git("write-tree"))
        self.assertEqual(before, self.git("rev-parse", "HEAD"))

    def test_scan_entire_tree_even_if_nothing_changed(self):
        self.write(".zeenet/prompts/a.md", "prefix " + "ghp_" + ("Z" * 36))
        self.git("add", ".")
        self.git("commit", "-qm", "synthetic bad fixture")
        self.assertFalse(guard.changes(self.root))
        with self.assertRaises(ValueError):
            guard.audit(self.root, "HEAD")

    def test_blocked_names_wrong_scopes_and_types(self):
        paths = [".env", "docs/guide.md", "keys/private.pem", "tools/id_rsa", "tests/user.csv",
                 ".zeenet/events/history.md", ".zeenet/local/safe.md", "tools/.env.dev.py",
                 "tools/README.md.tmp", "private/a.py", "tools/secrets/demo.py", "tools/../README.md",
                 "tools/exe.py ", ".github/workflows/test.yml", "tools/backup.sql.md",
                 "web/public/upload.png", "tools/a\n.py", "tools/foo\\file.py"]
        self.write("web/public/upload.png", b"fixture")
        for path in paths:
            with self.subTest(path=path), self.assertRaises(ValueError):
                guard.score_changes(self.root, [path])
        self.write(".env", "")
        self.git("add", "-f", ".env")
        with self.assertRaises(ValueError):
            guard.audit(self.root, self.git("write-tree"))

    def test_content_credentials_data_and_escaped_json(self):
        sample = "secretMaterial" * 3
        for data in ["# " + "https://" + "user:" + sample + "@local.invalid",
                     "token =" + "'" + sample + "'", "ZN_FTP_PASS=" + sample, "PGPASSWORD=" + sample,
                     "-----BEGIN " + "PRIVATE KEY-----", "Bearer " + sample,
                     "hello " + ("09" + "1" * 9), "sk-" + sample, "a\0b", b"\xff"]:
            self.write("tools/safe.md", data)
            with self.assertRaises(ValueError) as err:
                guard.score_changes(self.root, ["tools/safe.md"])
            self.assertNotIn(sample, str(err.exception))
        self.write("opencode.json", '{"api_key":"' + ("\\u0078" * 36) + '"}')
        with self.assertRaises(ValueError):
            guard.score_changes(self.root, ["opencode.json"])
        log = (self.root/".zeenet/scores/monitor.jsonl").read_text()
        self.assertNotIn(sample, log)
        self.assertIn("blocked", log)

    def test_reject_unknown_binaries_and_vendor_replacement(self):
        for name in ["tools/a.txt", ".agents/skills/unslop/references/refs/meadow-3d.webp",
                     ".agents/skills/unslop/SKILL.md"]:
            self.write(name, b"tampered\0")
            self.git("add", "--", name)
            with self.assertRaises(ValueError):
                guard.audit(self.root, self.git("write-tree"))
            self.git("rm", "--cached", name)

    def test_product_rules(self):
        for name, value in [("backend/models.py", "money=FloatField()"), ("web/src/test.ts", "'تومان'"),
                            ("web/package.json", '{"dependencies":{"vite":"^7.3.7"}}'),
                            ("web/pnpm-lock.yaml", "  axios@1.12.2:\n"),
                            ("backend/requirements.txt", "redis==1"),
                            ("opencode.json", "{bad"), ("opencode.json", '{"x":1,"x":2}'),
                            ("opencode.json", '{"value":NaN}')]:
            self.write(name, value)
            with self.assertRaises(ValueError, msg=name):
                guard.score_changes(self.root, [name])

    def test_no_product_during_bootstrap(self):
        self.write(".zeenet/state/phases.json", '{"phases":[{"id":"P0","status":"active"}]}')
        self.write("backend/models.py", "x=1")
        self.git("add", ".")
        with self.assertRaises(ValueError):
            guard.audit(self.root, self.git("write-tree"))

    def test_env_example_empty_only_and_symlinks(self):
        self.write(".env.example", "ZN_FTP_PASS=\nZN_FTP_PORT=21\n")
        self.assertEqual(guard.score_changes(self.root, [".env.example"])[".env.example"], 100)
        self.write(".env.example", "ZN_FTP_PASS=x\n")
        with self.assertRaises(ValueError):
            guard.score_changes(self.root, [".env.example"])
        oid = self.git("rev-parse", "HEAD:.gitignore")
        self.git("update-index", "--add", "--cacheinfo", "120000," + oid + ",tools/link.py")
        with self.assertRaises(ValueError):
            guard.audit(self.root, self.git("write-tree"))
