"""Private temporary test profiles only. No account or network is required."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import release
from tools.host import protocol as wire


class Profile(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.fields = {
            "ZN_TARGET": "test", "ZN_FTP_TLS": "1", "ZN_FTP_DIR": "/",
            "ZN_FTP_HOST": "ftps.zeenet.local", "ZN_FTP_PORT": "21",
            "ZN_FTP_USER": "fixture", "ZN_FTP_PASS": "x#2",
            "ZN_HEALTH_URL": "https://test.zeenet.local/api/health/",
        }
        env = patch.dict(os.environ, clear=True)
        env.start()
        self.addCleanup(env.stop)
        for obj, attr in ((release.ftplib, "FTP_TLS"), (wire.http.client, "HTTPSConnection")):
            blocker = patch.object(obj, attr, side_effect=AssertionError("network forbidden"))
            self.addCleanup(blocker.stop)
            self.addCleanup(blocker.start().assert_not_called)

    def parse(self, extra="", **changes):
        rows = [f"{k}={v}" for k, v in {**self.fields, **changes}.items() if v is not None]
        wire.write(self.root / ".env", "\r\n".join(rows + [extra]).encode("utf-8-sig"))
        return release._config(self.root)

    def test_windows_and_comments(self):
        path = r"E:\project files\new\test #1\ZeeNet"
        data = self.parse(ZN_PATH=f'"{path}" # ignored', ZN_USER=r'E:\new\test',
                          ZN_FTP_USER="'user #1' # ignored", ZN_FTP_PASS="x#2 # c")
        self.assertEqual(data["ZN_PATH"], path)
        self.assertEqual(data["ZN_USER"], r"E:\new\test")
        self.assertEqual(data["ZN_FTP_USER"], "user #1")
        self.assertEqual(data["ZN_FTP_PASS"], "x#2")
        self.assertEqual(self.parse(ZN_FTP_PASS='" #x=2 " # ignored')["ZN_FTP_PASS"], " #x=2 ")
        self.assertEqual(data["ZN_DEPLOY_TIMEOUT"], "180")

    def test_all_required(self):
        for key in self.fields:
            for raw in (None, "", "   # comment", "''", '"   "'):
                with self.subTest(field=key, raw=raw), self.assertRaisesRegex(ValueError, key):
                    self.parse(**{key: raw})

    def test_numeric(self):
        for key, low, high in (("ZN_FTP_PORT", 1, 65535), ("ZN_DEPLOY_TIMEOUT", 10, 600)):
            for edge in (str(low), str(high)):
                self.assertEqual(self.parse(**{key: edge})[key], edge)
            for raw in ("", "1_8_0", "+21", "۲۱", "21.0", "masked", str(low-1), str(high+1)):
                with self.subTest(field=key, raw=raw), self.assertRaisesRegex(ValueError, key) as err:
                    self.parse(**{key: raw})
                self.assertNotIn("masked", str(err.exception))

    def test_addresses_and_policy(self):
        for key, bad in {
            "ZN_FTP_HOST": ("ftp.example.com", "host.invalid", "127.0.0.1", "ftp://server.local"),
            "ZN_HEALTH_URL": ("https://app.example.org/api/health/", "https://host.test/api/health/",
                              "http://host.local/api/health/", "https://host.local/api/health/?x=1"),
            "ZN_FTP_TLS": ("0", "off"), "ZN_TARGET": ("production",),
            "ZN_FTP_DIR": ("../",), "ZN_GATE": ("off",), "ZN_DEPLOY_ALL": ("1",)
        }.items():
            for value in bad:
                with self.subTest(field=key, value=value), self.assertRaisesRegex(ValueError, key):
                    self.parse(**{key: value})

    def test_bad_quoting_duplicate_and_conflict(self):
        for raw in ("'masked", '"masked" trailing', 'masked\tx'):
            with self.assertRaisesRegex(ValueError, "ZN_FTP_PASS") as err:
                self.parse(ZN_FTP_PASS=raw)
            self.assertNotIn("masked", str(err.exception))
        with self.assertRaisesRegex(ValueError, "ZN_FTP_USER"):
            self.parse("ZN_FTP_USER=another")
        os.environ["ZN_FTP_PASS"] = "masked"
        with self.assertRaisesRegex(ValueError, "ZN_FTP_PASS") as err:
            self.parse()
        self.assertNotIn("masked", str(err.exception))
        self.assertNotIn("x#2", str(err.exception))

    def test_unavailable_or_malformed_file(self):
        with self.assertRaisesRegex(ValueError, r"\.env"):
            release._config(self.root)
        wire.write(self.root / ".env", b"\xff")
        with self.assertRaisesRegex(ValueError, r"\.env"):
            release._config(self.root)

    @unittest.skipUnless(os.name == "posix", "POSIX mode check")
    def test_public_file(self):
        self.parse()
        (self.root / ".env").chmod(0o644)
        with self.assertRaisesRegex(ValueError, "private"):
            release._config(self.root)
