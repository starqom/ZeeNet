"""In-memory checks for UI review guards. No project receipts or images written."""
import hashlib
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import zn_template as template


class ReviewChecks(unittest.TestCase):
    def setUp(self):
        self.current = {
            "commit": "fixture",
            "web_digest": "example",
            "delta": {"added": ["new"], "deleted": ["old"], "modified": ["edit"]},
        }
        self.files = {"src/" + key + ".tsx" for key in template.COMPONENTS}
        self.fields = {
            **self.current,
            "changes": {name: "fixture" for name in ("new", "old", "edit")},
            "components": {key: {"file": "src/" + key + ".tsx", "used_by": "main.tsx",
                                 "reason": "fixture"} for key in template.COMPONENTS},
            "screenshots": {key: hashlib.sha256(key.encode()).hexdigest() for key in template.SHOTS},
            "evidence": "docs/fixture.md",
            "qa": "PENDING",
            "police": "PENDING",
        }

    def check_fields(self, local=False):
        template.validate_review(Path("."), self.fields, self.current, self.files, local)

    def test_outdated_source(self):
        for field in ("web_digest", "delta", "commit"):
            with patch.dict(self.fields, {field: None}), self.assertRaisesRegex(template.InspectError, field):
                self.check_fields()

    def test_screenshots(self):
        with patch.object(template, "screenshot", return_value=("hash", b"duplicate")):
            with self.assertRaisesRegex(template.InspectError, "duplicate"):
                template.captures(Path("."))
        with patch.object(template, "captures", return_value={}):
            with self.assertRaisesRegex(template.InspectError, "mismatch"):
                self.check_fields(local=True)

    def test_change_reason_required(self):
        self.fields["changes"]["old"] = " "
        with self.assertRaisesRegex(template.InspectError, "reasons"):
            self.check_fields()

    @patch.object(template, "regular")
    def test_pending_reviews_and_stale_report(self, get_file):
        get_file.return_value.samefile.return_value = False
        get_file.return_value.read_text.return_value = "outdated"
        with self.assertRaisesRegex(template.InspectError, "digest"):
            self.check_fields()
        get_file.return_value.read_text.return_value = self.current["web_digest"]
        with self.assertRaisesRegex(template.InspectError, "qa review pending"):
            self.check_fields()
        with patch.dict(self.fields, qa="PASS"):
            with self.assertRaisesRegex(template.InspectError, "police review pending"):
                self.check_fields()
            with patch.dict(self.fields, police="PASS"):
                self.check_fields()
        self.fields["components"]["ui"]["file"] = "src/table.tsx"
        with self.assertRaisesRegex(template.InspectError, "distinct"):
            self.check_fields()

    def test_reject_escape(self):
        for path in ("../private", "/tmp/file", "file:stream", "docs/../oops", "C:\\file"):
            with self.assertRaises(template.InspectError):
                template.regular(Path("."), path)

    def test_corrupt_png(self):
        file = Mock()
        file.stat.return_value.st_size = 8
        file.read_bytes.return_value = b"\x89PNG\r\n\x1a\n"
        with patch.object(template, "regular", return_value=file):
            with self.assertRaisesRegex(template.InspectError, "invalid PNG"):
                template.screenshot(Path("."), "original-desktop.png")


if __name__ == "__main__":
    unittest.main()
