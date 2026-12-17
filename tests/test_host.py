"""Offline receiver tests. No real PostgreSQL, Passenger or network connections."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.host import deploy_runner as host, protocol as wire


@unittest.skipUnless(sys.platform.startswith("linux"), "cPanel runner targets Linux")
class Host(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for d in host.DIRS:
            (self.root/d).mkdir(mode=0o700, exist_ok=True)
        self.env = self.root/"shared/.env"
        self.inbox = self.root/"inbox"
        wire.write(self.env, b"ZN_TARGET=test\nZN_HEALTH_URL=https://test.zeenet.local/api/health/\n"
                   b"PGHOST=localhost\nPGPORT=5432\nPGDATABASE=demo\nPGUSER=demo\nPGPASSWORD=fake\n")
        for obj, name in [(host, "backup"), (wire, "healthy"), (host, "poll")]:
            mock = patch.object(obj, name, return_value=True)
            setattr(self, name, mock.start())
            self.addCleanup(mock.stop)

    def send(self, letter, payload=None):
        revision = letter*40
        ver = wire.version(revision)
        payload = wire.archive(revision) if payload is None else payload
        wire.write(self.inbox / ("zeenet-"+ver+".tar"), payload)
        wire.write(self.inbox / "PENDING.json", wire.encode(dict(
            request=letter*32, revision=revision, sha256=wire.sha(payload))))
        return ver

    def process(self, state):
        self.assertEqual(host.main(self.root, []), int(state != "ok"))
        status = wire.decode(wire.read(self.inbox / "STATUS.json"))
        self.assertEqual(status["state"], state)
        return status

    def test_initial_and_idempotent(self):
        ver = self.send("a")
        self.assertEqual(self.process("ok")["version"], ver)
        self.assertEqual(host.previous(self.root), ver)
        self.assertTrue((self.root / "app_root/tmp/restart.txt").exists())
        self.send("a")
        self.process("ok")
        self.backup.assert_called_once()

    def test_overlap_locked(self):
        import fcntl
        self.send("a")
        with (self.root / ".lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertEqual(host.main(self.root, []), 2)
        self.assertTrue((self.inbox / "PENDING.json").exists())
        self.process("ok")

    def test_first_health_failure(self):
        self.send("a")
        self.poll.return_value = False
        self.process("failed")
        self.assertIsNone(host.previous(self.root))

    def test_rollback_rechecks_previous(self):
        old = self.send("a")
        self.process("ok")
        self.send("b")
        self.poll.side_effect = [False, True]
        self.process("rolled_back")
        self.assertEqual(host.previous(self.root), old)
        self.assertEqual(self.poll.call_args.args[1], old)

    def test_rollback_failure_no_false_positive(self):
        self.send("a")
        self.process("ok")
        self.send("b")
        self.poll.return_value = False
        self.process("failed")
        self.assertTrue((self.root / ".switch").exists())

    def test_recover_after_interrupted_switch(self):
        old = self.send("a")
        self.process("ok")
        self.send("b")
        self.poll.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            host.main(self.root, [])
        self.poll.side_effect = None
        self.process("rolled_back")
        self.assertEqual(host.previous(self.root), old)

    def test_host_rejects_bad_archive_even_with_matching_sha(self):
        raw = wire.archive("a"*40)
        self.send("a", raw.replace(b"VERSION", b"../oops"))
        self.process("failed")
        self.assertFalse((self.root / "oops").exists())
        self.backup.assert_not_called()

    def test_symlink_and_invalid_path(self):
        ver = self.send("a")
        path = self.inbox / f"zeenet-{ver}.tar"
        path.unlink()
        path.symlink_to(self.env)
        self.process("failed")
        wire.write(self.inbox / "PENDING.json", wire.encode(dict(
            request="a"*32, revision="../oops", sha256="a"*64)))
        self.process("failed")
        self.backup.assert_not_called()

    def test_bad_profile(self):
        self.send("a")
        self.env.chmod(0o644)
        self.process("failed")
        self.env.chmod(0o600)
        self.send("a")
        wire.write(self.env, self.env.read_bytes().replace(b"test", b"live"))
        self.process("failed")
        self.backup.assert_not_called()

    def test_backup_failure(self):
        self.send("a")
        self.backup.side_effect = ValueError()
        self.process("failed")
        self.assertIsNone(host.previous(self.root))

    def test_passenger(self):
        entry = self.root / "app_root/passenger_wsgi.py"
        entry.write_bytes((Path(__file__).resolve().parents[1]/"tools/host/passenger_wsgi.py").read_bytes())

        def load():
            with patch.dict(sys.modules, {"protocol": wire}), patch.object(sys, "path", list(sys.path)):
                return runpy.run_path(str(entry))["application"]

        def query(app):
            return json.loads(app({"PATH_INFO": "/api/health/"}, lambda *a: None)[0])

        self.assertIs(query(load())["ok"], False)
        ver = self.send("a")
        self.process("ok")
        app = load()
        self.assertEqual(query(app), {"ok": True, "version": ver})
        self.send("b")
        self.process("ok")
        self.assertIs(query(app)["ok"], False)


@unittest.skipUnless(sys.platform.startswith("linux"), "cPanel runner targets Linux")
class Backup(unittest.TestCase):
    def test_backup_verifier_and_corrupt_backup(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name).resolve()
            (root/"backups").mkdir()
            env = dict(PGUSER="test", PGHOST="localhost", PGPORT="5432", PGDATABASE="db",
                       PGPASSWORD="fixture")
            for reject in (True, False):
                def simulate(cmd, **kwargs):
                    self.assertNotIn(env["PGPASSWORD"], str(cmd)+str(kwargs["env"]))
                    if cmd[0] == "pg_dump":
                        self.assertEqual(Path(kwargs["env"]["PGPASSFILE"]).stat().st_mode & 0o777, 0o600)
                        Path(cmd[-1]).write_bytes(b"PGDMP")
                    elif reject:
                        raise subprocess.CalledProcessError(1, cmd)
                with patch.object(host.subprocess, "run", side_effect=simulate) as run:
                    if reject:
                        with self.assertRaises(subprocess.CalledProcessError):
                            host.backup(root, env, "sample")
                    else:
                        host.backup(root, env, "sample")
                    self.assertEqual(run.call_count, 2)
                self.assertEqual(len(list((root/"backups").iterdir())), int(not reject))
