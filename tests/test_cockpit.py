import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import zn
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


class LauncherEvents(unittest.TestCase):
    REV = 'a' * 40

    def run_handle(self, result=0, changes=((), ()), fail_flush=False,
                   iterations=0, flush_file=False, digest=('same',), poll_change=False):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.events = events = []
        if flush_file:
            (root/'.zeenet/local').mkdir(parents=True)
            (root/'.zeenet/local/flush').write_text('1')

        class Child:
            def __init__(self):
                self.left = iterations

            def poll(self):
                if self.left:
                    self.left -= 1
                    return None
                return 0

            def wait(self, timeout=None):
                return result

            def terminate(self):
                pass

        class Watch:
            def __init__(self, root):
                self.last = 'old' if poll_change else None
                self.error = None

            def poll(self):
                if poll_change:
                    self.last = 'new'

            def flush(self):
                if fail_flush:
                    raise ValueError('offline')
                return LauncherEvents.REV

        with patch.object(zn.cockpit, 'render_local',
                          side_effect=lambda root, tool, kind: events.append(kind)), \
                patch.object(zn.publish, 'Watch', Watch), \
                patch.object(zn.team, 'renew'), \
                patch.object(zn.team, 'tip', return_value=self.REV), \
                patch.object(zn, 'sha', return_value=self.REV), \
                patch.object(zn.guard, 'changes', side_effect=[list(x) for x in changes]), \
                patch.object(zn.ck, 'digest', side_effect=list(digest)), \
                patch.object(zn.ck, 'rel', side_effect=lambda name: root / name), \
                patch.object(zn.time, 'sleep'):
            outcome = zn.handle(Child(), 'opencode')
        return outcome, events

    def test_handle_emits_finish_only_after_successful_sync(self):
        self.assertEqual(self.run_handle(), (0, ['start', 'finish']))

    def test_handle_emits_change_and_note_events(self):
        self.assertEqual(self.run_handle(iterations=1, poll_change=True),
                         (0, ['start', 'change', 'finish']))
        self.assertEqual(self.run_handle(iterations=1, flush_file=True, digest=('old', 'new')),
                         (0, ['start', 'note', 'finish']))
        self.assertEqual(self.run_handle(iterations=1, flush_file=True, digest=('same', 'same')),
                         (0, ['start', 'change', 'finish']))

    def test_handle_blocked_on_nonzero_exit(self):
        self.assertEqual(self.run_handle(result=1), (1, ['start', 'blocked']))

    def test_handle_records_blocked_before_final_sync_error(self):
        with self.assertRaisesRegex(ValueError, 'Final synchronization incomplete'):
            self.run_handle(changes=((), ('dirty',)))
        self.assertEqual(self.events, ['start', 'blocked'])
        with self.assertRaisesRegex(ValueError, 'offline'):
            self.run_handle(fail_flush=True)
        self.assertEqual(self.events, ['start', 'blocked'])
