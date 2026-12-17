"""Offline-only P0 packaging and transfer checks."""
import ftplib
import os
from pathlib import Path
import ssl
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from tools import release
from tools.host import protocol as wire


class Sender(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                         GIT_ALLOW_PROTOCOL="file")
        env.start()
        self.addCleanup(env.stop)
        for k in list(os.environ):
            if k.startswith("ZN_"):
                del os.environ[k]
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name).resolve()
        wire.write(self.root/".gitignore", b".env\nrelease/\n")
        self.git("init", "-qb", "main")
        self.git("add", ".gitignore")
        self.git("commit", "-qm", "test")
        self.rev = self.git("rev-parse", "HEAD")
        self.package = release.build(self.root, self.rev)
        self.cfg = self.root/".env"
        wire.write(self.cfg, b"ZN_TARGET=test\nZN_FTP_TLS=1\nZN_FTP_DIR=/\n"
                   b"ZN_FTP_HOST=ftps.zeenet.local\nZN_FTP_PORT=21\nZN_FTP_USER=test\n"
                   b'ZN_FTP_PASS=' b'"fake#value" # comment\nZN_HEALTH_URL=https://test.zeenet.local/api/health/\n')
        for obj, attr in ((ftplib, "FTP_TLS"), (wire, "healthy"), (release.time, "sleep")):
            p = patch.object(obj, attr)
            setattr(self, attr, p.start())
            self.addCleanup(p.stop)
        self.ftp = self.FTP_TLS.return_value
        self.ftp.pwd.return_value = "/"
        self.ftp.__enter__.return_value = self.ftp
        self.pending = {}
        self.status = {"state": "ok", "version": wire.version(self.rev)}

        def put(cmd, file):
            payload = file.read()
            if payload.startswith(b"{"):
                self.pending = wire.decode(payload)
            else:
                self.assertEqual(payload, wire.archive(self.rev))

        def get(cmd, append, **kwargs):
            if not self.pending:
                raise ftplib.error_perm("550 No such file")
            append(wire.encode(dict(request=self.pending["request"], **self.status)))

        self.ftp.storbinary.side_effect = put
        self.ftp.retrbinary.side_effect = get

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=Test", "-c",
                                        "user.email=test@example.invalid", *args],
                                       cwd=self.root, text=True, stderr=subprocess.PIPE).strip()

    def deploy(self):
        return release.deploy(self.root, self.rev, self.package)

    def test_exact_package(self):
        with tarfile.open(self.package) as tar:
            self.assertEqual(tar.getnames(), ["VERSION", "manifest.json"])
            obj = wire.decode(tar.extractfile("manifest.json").read())
            self.assertEqual(obj["git"], self.rev)
            self.assertEqual(obj["files"]["VERSION"], wire.sha(tar.extractfile("VERSION").read()))

    def test_reject_dirty_or_stale(self):
        with self.assertRaises(ValueError):
            release.build(self.root, "a"*40)
        wire.write(self.root / "untracked", b"fixture")
        with self.assertRaises(ValueError):
            self.deploy()
        self.FTP_TLS.assert_not_called()

    def test_reject_product(self):
        (self.root/"web").mkdir()
        with self.assertRaises(ValueError):
            release.build(self.root, self.rev)

    def test_reject_archive_tamper(self):
        data = self.package.read_bytes()
        wire.write(self.package, data+b"XXX")
        with self.assertRaises(ValueError):
            self.deploy()
        self.FTP_TLS.assert_not_called()

    def test_invalid_ftps_settings(self):
        data = self.cfg.read_bytes()
        for bad in (data.replace(b"TLS=1", b"TLS=0"), data.replace(b"=test\n", b"=production\n"),
                    data.replace(b"=21", b"=abc"), data.replace(b"https:", b"http:"),
                    data.replace(b"ftps.zeenet.local", b"ftp.example.com"),
                    data+b"ZN_FTP_PASS=x\n"):
            wire.write(self.cfg, bad)
            with self.assertRaises(ValueError) as err:
                self.deploy()
            self.assertNotIn("fake", str(err.exception))
        self.FTP_TLS.assert_not_called()

    def test_upload_and_verify(self):
        self.assertEqual(self.deploy(), wire.version(self.rev))
        self.ftp.prot_p.assert_called()
        context = self.FTP_TLS.call_args.kwargs["context"]
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertEqual(self.ftp.rename.call_args.args[1], "PENDING.json")
        self.assertEqual(self.pending["sha256"], wire.sha(self.package.read_bytes()))
        self.healthy.assert_called_once_with("https://test.zeenet.local/api/health/",
                                             wire.version(self.rev), check_page=True)

    def test_server_rolled_back(self):
        self.status["state"] = "rolled_back"
        with self.assertRaises(ValueError):
            self.deploy()
        self.healthy.assert_not_called()

    def test_busy_or_failed_login(self):
        self.ftp.retrbinary.side_effect = lambda cmd,append,**kwargs: append(b"{}")
        with self.assertRaises(ValueError):
            self.deploy()
        self.ftp.login.side_effect = ftplib.error_perm("fixture only")
        with self.assertRaises(ValueError) as err:
            self.deploy()
        self.assertNotIn("fixture", str(err.exception))
        self.ftp.storbinary.assert_not_called()

    def test_status_not_enough(self):
        self.healthy.return_value = False
        with patch.object(release.time, "monotonic", side_effect=[0, 3, 181]):
            with self.assertRaises(ValueError):
                self.deploy()


class Health(unittest.TestCase):
    def test_strict_health(self):
        ver = wire.version("a"*40)
        url = "https://test.zeenet.local/api/health/"
        with patch.object(wire.http.client, "HTTPSConnection") as conn:
            response = conn.return_value.getresponse.return_value
            response.getheader.return_value = "application/json"
            for status, ok, version, expected in ((200, True, ver, True), (200, 1, ver, False),
                    (200, False, ver, False), (200, True, "other", False), (301, True, ver, False)):
                response.status = status
                response.read.return_value = wire.encode(dict(ok=ok, version=version))
                self.assertEqual(wire.healthy(url, ver), expected)
            response.status = 200
            response.read.return_value = b"not-json"
            self.assertFalse(wire.healthy(url, ver))
