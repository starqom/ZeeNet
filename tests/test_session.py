import os
import unittest
from unittest.mock import patch
from tools import guard, publish, team, zn, zn_checklist as ck
from test_team import TeamLease as _Fixture, git


class Session(unittest.TestCase):
    def setUp(self):
        self.fixture_setup()
        with (self.a/'.gitignore').open('a') as f:f.write('.zeenet/scores/\n')
        git(self.a,'commit','-qam','Monitor')
        git(self.a,'push','-q','origin','main')
        self.base=git(self.a,'rev-parse','HEAD')
        for mocked in (patch.object(ck,'ROOT',self.a),patch.object(zn,'ROOT',self.a),
                       patch.object(publish.memory,'refresh'),
                       patch.object(publish,'frozen_checks')):
            mocked.start()
            self.addCleanup(mocked.stop)
        self.assertTrue(team.acquire(self.a))
        self.watch=publish.Watch(self.a)
        self.file=self.a/'README.md'

    def test_quiet_window_and_handoff(self):
        with patch.object(publish,'time') as clock:
            clock.monotonic.return_value=0
            self.file.write_text('a')
            self.watch.poll()
            clock.monotonic.return_value=14
            self.file.write_text('b')
            self.watch.poll()
            clock.monotonic.return_value=16
            self.watch.poll()
            self.assertEqual(self.base,team.tip(self.a))
            clock.monotonic.return_value=29
            self.watch.poll()
        self.assertNotEqual(self.base,team.tip(self.a))
        team.release(self.a)
        team.sync(self.b)
        self.assertEqual((self.b/'README.md').read_text(),'b')
        self.assertFalse(guard.changes(self.a))

    def test_retry_without_new_edit(self):
        self.file.write_text('checkpoint')
        with patch.object(team,'push',side_effect=ValueError('offline')):
            with self.assertRaises(ValueError):self.watch.flush()
        self.assertTrue((self.a/'.zeenet/local/pending.json').exists())
        self.assertEqual(self.base,team.tip(self.a))
        self.watch.flush()
        self.assertEqual(team.tip(self.a),git(self.a,'rev-parse','HEAD'))
        self.assertFalse((self.a/'.zeenet/local/pending.json').exists())

    def test_edit_during_checks(self):
        self.file.write_text('before')
        publish.frozen_checks.side_effect=lambda *a:self.file.write_text('after')
        with self.assertRaisesRegex(ValueError,'Changes arrived'):self.watch.flush()
        self.assertEqual(self.base,team.tip(self.a))
        self.assertEqual(self.file.read_text(),'after')

    def test_rename_delete_and_bad_data(self):
        self.file.write_text('first')
        self.watch.flush()
        new=self.a/'tests/تغییر.md'
        new.parent.mkdir()
        self.file.rename(new)
        self.watch.flush()
        self.assertEqual(git(self.hub,'show','main:tests/تغییر.md'),'first')
        new.unlink()
        self.watch.flush()
        self.assertEqual(git(self.hub,'ls-tree','main','tests'),'')
        rev=team.tip(self.a)
        self.file.write_text('ghp_'+'a'*36)
        with self.assertRaises(ValueError):self.watch.flush()
        self.assertEqual(team.tip(self.a),rev)

    def test_monitor_oversize_and_recovery(self):
        import json
        self.file.write_bytes(b'a'*(guard.MAX_FILE+1))
        with self.assertRaises(ValueError):self.watch.poll()
        log=self.a/'.zeenet/scores/monitor.jsonl'
        row=json.loads(log.read_text().splitlines()[-1])
        self.assertEqual(row['status'],'blocked')
        self.assertIn('size',row['reason'])
        self.assertEqual(row['test'],'path-and-type')
        self.file.write_text('fixed')
        self.watch.poll()
        self.assertIsNotNone(self.watch.due)
        self.watch.flush()
        self.assertEqual(git(self.hub,'show','main:README.md'),'fixed')

    def test_no_session_no_notes(self):
        with patch.dict(os.environ,ZN_SESSION=''):
            with self.assertRaises(ValueError):zn.identity()

    def test_busy_viewer(self):
        with patch.object(zn,'launch') as launch,patch.object(zn,'view') as view:
            zn.start('terminal',False)
            view.assert_called_once()
            launch.assert_not_called()


Session.fixture_setup=_Fixture.setUp
del _Fixture


class Reuse(unittest.TestCase):
    def test_only_handoff_reuses_success(self):
        tree='100644 blob 123\ttools/run.py\0'
        inputs=[tree+'100644 blob '+n+'\tPROJECT_STATE.json\0' for n in ('a','b')]
        with patch.object(publish,'_last_verified',None),patch.object(publish,'git',side_effect=inputs+[tree+'100644 blob x\ttests/test_roles.py\0']),patch.object(publish,'verify_tests') as tests,patch.object(publish.product_check,'verify') as product:
            for n in range(3):publish.verify_once('repo',n,'export')
            self.assertEqual((tests.call_count,product.call_count),(2,2))

    def test_failure_is_never_cached(self):
        with patch.object(publish,'_last_verified',None),patch.object(publish,'git',return_value='100644 blob abc\ta\0'),patch.object(publish,'verify_tests',side_effect=ValueError) as tests:
            for _ in range(2):
                with self.assertRaises(ValueError):publish.verify_once('repo','rev','export')
            self.assertEqual(tests.call_count,2)

    def test_no_duplicate_note(self):
        m=publish.memory
        with patch.object(ck,'data',return_value=dict(actor='a',tool='b',summary='c',next='d',tests='e',blockers='f')),patch.object(ck,'write') as write:
            self.assertFalse(m.note('a','b','a'*40,'c','d','e','f'))
            write.assert_not_called()
