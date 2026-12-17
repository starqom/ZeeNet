import json
from pathlib import Path
import tempfile
import unittest

from tools.cockpit import render_local
from tools.host import protocol


class CockpitTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.output = self.root / '.zeenet/local/cockpit.html'

    def store(self, path, data):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(data), encoding='utf-8')

    def test_only_local_file(self):
        self.assertEqual(render_local(self.root, 'opencode', 'start'), self.output)
        self.assertEqual([p for p in self.root.rglob('*') if p.is_file()], [self.output])
        html = self.output.read_text(encoding='utf-8')
        self.assertEqual(html.count('نامشخص'), 5)
        self.assertIn('OpenCode', html)
        self.assertIn('content="5"', html)
        self.assertNotIn('<script', html)

    def test_reject_arbitrary_fields(self):
        for client, event in [('unexpected', 'note'), ('claude', '<script>')]:
            with self.assertRaises(ValueError):
                render_local(self.root, client, event)
        self.assertFalse(self.output.exists())

    def test_mask_and_validate(self):
        self.store('.zeenet/scores/monitor.jsonl', dict(status='checked', score=90, reason='SENSITIVE'))
        self.store('.zeenet/state/phases.json', dict(phases=[
            dict(id=f'P{i}', status='pending' if i else 'active', title='SENSITIVE') for i in range(12)]))
        version = 'p0-' + 'b'*40
        self.store('.zeenet/local/live.json', dict(verified=False, version=version))
        (self.root/'release').mkdir()
        package = self.root / 'release' / ('zeenet-p0-' + 'a'*40 + '.tar')
        package.write_bytes(protocol.archive('a'*40))
        html = render_local(self.root, 'terminal', 'change').read_text(encoding='utf-8')
        self.assertIn('P0', html)
        self.assertIn('90 / 100', html)
        self.assertNotIn('SENSITIVE', html)
        self.assertIn('p0-aaaaaaaaaaaa', html)
        self.assertNotIn('p0-bbbbbbbbbbbb', html)
        self.store('.zeenet/local/live.json', dict(verified=True, version=version))
        package.write_bytes(b'bad')
        html = render_local(self.root, 'codex', 'finish').read_text(encoding='utf-8')
        self.assertIn('p0-bbbbbbbbbbbb', html)
        self.assertNotIn('p0-aaaaaaaaaaaa', html)

    def test_linked_path_rejected(self):
        (self.root/'.zeenet').mkdir()
        try:
            self.output.parent.symlink_to(self.root, target_is_directory=True)
        except OSError:
            self.skipTest('No symlink support')
        with self.assertRaises(ValueError):
            render_local(self.root, 'claude', 'blocked')
        self.assertFalse((self.root/'cockpit.html').exists())
