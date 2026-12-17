"""Portable team dashboard tests. Only synthetic state in a temporary directory."""
import base64
import hashlib
import json
from pathlib import Path
import re
import tempfile
import unittest

from tools import progress


class ProgressTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.state = self.root / '.zeenet/state'
        self.state.mkdir(parents=True)
        self.phases = [{'id': f'P{i}', 'status': 'pending' if i else 'active'} for i in range(12)]
        self.md = self.root / 'ZeeNet_Phase_Checklist_FA.md'
        lines = []
        for i, size in enumerate(progress.SIZES):
            lines.extend([f'## P{i} — عنوان', '**شرط شروع** — پیش‌نیاز', '**خروجی** — نتیجه'])
            for j in range(1, size + 1):
                lines.extend([f'- [ ] `P{i}-{j:02}` **عضو** — <script>test()</script>  ',
                              '  *شاهد پذیرش* — آزمون'])
            lines.append(f'> **شرط پایان P{i}** — تأیید')
        self.md.write_text('\n'.join(lines), encoding='utf-8')
        self.rows = {}
        self.write('handoff', dict(at='2026-12-17T01:00:00+03:30', summary='<img src=x>', next='مثال'))

    def write(self, name, data):
        (self.state / (name + '.json')).write_text(json.dumps(data), encoding='utf-8')

    def page(self):
        self.write('phases', dict(phases=self.phases))
        self.write('checklist', dict(format=1, rows=self.rows))
        return progress.render(self.root)

    def test_exact_inventory_and_safe_output(self):
        html = self.page()
        self.assertEqual(html.count('<li id='), 118)
        self.assertEqual(html.count('<section class="phase '), 12)
        self.assertIn('۰ از ۱۱۸ مورد', html)
        self.assertIn('Asia/Tehran', html)
        self.assertEqual(html.count('<script>'), 1)
        self.assertNotIn('<img src=x>', html)
        self.assertIn('&lt;img src=x&gt;', html)
        content = re.search('<script>(.*?)</script>', html, re.S)[1]
        sig = base64.b64encode(hashlib.sha256(content.encode()).digest()).decode()
        self.assertIn("'sha256-" + sig + "'", html)
        self.assertIn('@page{size:A4', html)

    def test_deterministic_line_endings(self):
        before = self.page()
        self.md.write_bytes(self.md.read_text(encoding='utf-8').replace('\n', '\r\n').encode())
        self.assertEqual(before, self.page())

    def test_disagree_or_no_receipt(self):
        self.rows['P0-01'] = dict(s='ok')
        with self.assertRaises(ValueError):
            self.page()
        self.md.write_text(self.md.read_text(encoding='utf-8').replace('[ ]', '[x]', 1), encoding='utf-8')
        with self.assertRaises(ValueError):
            self.page()
        self.rows['P0-01']['receipt'] = '.zeenet/reports/CK-P0-01-R01.json'
        self.rows['P0-02'] = dict(s='work')
        self.rows['P0-03'] = dict(s='block', reason='host')
        html = self.page()
        self.assertIn('۱ از ۱۱۸ مورد', html)
        self.assertIn('۰٫۸٪', html)
        self.assertIn('۱ از ۱۸ · ۵٫۶٪', html)
        self.assertIn('مانع · هاست آزمایشی', html)

    def test_malformed_markdown(self):
        self.md.write_text(self.md.read_text(encoding='utf-8').replace('P1-01', 'P1-02'), encoding='utf-8')
        with self.assertRaises(ValueError):
            self.page()

    def test_reject_inconsistent_phases_and_extra_tasks(self):
        self.phases[1]['status'] = 'active'
        with self.assertRaises(ValueError):
            self.page()
        self.phases[1]['status'] = 'pending'
        self.rows['P0-99'] = dict(s='work')
        with self.assertRaises(ValueError):
            self.page()
