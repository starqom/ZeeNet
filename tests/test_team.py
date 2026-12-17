"""Loopback-free team tests. Only file:// or path transport to a disposable bare repo."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch

from tools import team


def git(root, *args):
    return subprocess.check_output(
        ['git', '-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid',
         '-c', 'commit.gpgsign=false', *args], cwd=root, encoding='utf-8', stderr=subprocess.PIPE).strip()


def phases(n):
    return json.dumps({'phases': [{'id': f'P{i}', 'status': 'done' if i < n else
                                   'active' if i == n else 'pending'} for i in range(12)]})


def record(root, name, text):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    git(root, 'add', '--', name)
    git(root, 'commit', '-qm', 'Fixture')
    return git(root, 'rev-parse', 'HEAD')


class TeamLease(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name).resolve()
        env = patch.dict(os.environ, GIT_ALLOW_PROTOCOL='file', GIT_CONFIG_GLOBAL=os.devnull,
                         GIT_CONFIG_NOSYSTEM='1')
        env.start()
        self.addCleanup(env.stop)
        self.hub, self.a, self.b = home/'hub', home/'اول', home/'second'
        git(home, 'init', '-qb', 'main', '--bare', 'hub')
        git(home, 'init', '-qb', 'main', self.a.name)
        git(self.a, 'remote', 'add', 'origin', str(self.hub))
        record(self.a, '.gitignore', '.zeenet/local/\n*.cache\n.env\n')
        self.base = record(self.a, '.zeenet/state/phases.json', phases(0))
        git(self.a, 'push', '-q', 'origin', 'main')
        git(home, 'clone', '-q', str(self.hub), self.b.name)
        self.clock = 10_000
        fake = patch.object(team, '_identity', side_effect=lambda root: (self.clock, 'public'))
        fake.start()
        self.addCleanup(fake.stop)

    def test_handoff_full_round_trip(self):
        self.assertTrue(team.acquire(self.a))
        self.assertFalse(team.acquire(self.b))
        rev = record(self.a, 'تغییر.md', 'اول')
        team.push(self.a, self.base, rev)
        self.assertEqual(git(self.hub, 'rev-parse', 'main'), rev)
        self.assertFalse(team.acquire(self.b))
        team.release(self.a)
        self.assertTrue(team.acquire(self.b))
        self.assertEqual(git(self.b, 'rev-parse', 'HEAD'), rev)
        newer = record(self.b, 'تغییر.md', 'دوم')
        team.push(self.b, rev, newer)
        team.release(self.b)
        self.assertEqual(team.sync(self.a), newer)
        self.assertEqual((self.a/'تغییر.md').read_text(encoding='utf-8'), 'دوم')

    def test_simultaneous_first_acquire(self):
        barrier = Barrier(2)
        original = team._append

        def together(*args, **kwargs):
            barrier.wait(timeout=30)
            return original(*args, **kwargs)

        with patch.object(team, '_append', side_effect=together), ThreadPoolExecutor(2) as pool:
            result = list(pool.map(team.acquire, [self.a, self.b]))
        self.assertEqual(sorted(result), [False, True])
        self.assertEqual(git(self.hub, 'rev-list', '--count', 'zn-session'), '1')

    def test_expiry_and_stale_owner(self):
        team.acquire(self.a)
        self.clock += 120
        team.renew(self.a)
        self.clock += 120
        self.assertFalse(team.acquire(self.b))
        self.clock += 65
        self.assertTrue(team.acquire(self.b))
        rev = record(self.a, 'a.md', 'no push')
        for action in (team.assert_writer, team.renew, team.release):
            with self.assertRaises(ValueError):
                action(self.a)
        with self.assertRaises(ValueError):
            team.push(self.a, self.base, rev)
        self.assertEqual(git(self.hub, 'rev-parse', 'main'), self.base)
        team.assert_writer(self.b)

    def test_lost_lease_during_publication_rejects_both_refs(self):
        team.acquire(self.a)
        rev = record(self.a, 'a.md', 'no push')
        original = team._append

        def race(*args, **kwargs):
            self.clock += 181
            with patch.object(team, '_append', original):
                self.assertTrue(team.acquire(self.b))
            return original(*args, **kwargs)

        with patch.object(team, '_append', side_effect=race), self.assertRaises(ValueError):
            team.push(self.a, self.base, rev)
        self.assertEqual(git(self.hub, 'rev-parse', 'main'), self.base)
        team.assert_writer(self.b)

    def test_no_session_key_in_git_or_transfer(self):
        team.acquire(self.a)
        key = self.a/'.zeenet/local/writer.key'
        self.assertEqual(git(self.a, 'status', '--porcelain'), '')
        self.assertEqual(git(self.hub, 'ls-tree', '--name-only', 'zn-session'), 'lease.json')
        self.assertNotIn(key.read_text().strip(), git(self.hub, 'show', 'zn-session:lease.json'))
        copied = self.b/'.zeenet/local/writer.key'
        copied.parent.mkdir(exist_ok=True, parents=True)
        copied.write_bytes(key.read_bytes())
        with self.assertRaises(ValueError):
            team.assert_writer(self.b)
        self.assertFalse(team.acquire(self.a))

    def test_dirty_only_explicit_same_head_recovery(self):
        untracked = self.a/'تازه.md'
        untracked.write_text('keep')
        with self.assertRaises(ValueError):
            team.acquire(self.a)
        self.assertTrue(team.acquire(self.a, recover=True))
        team.renew(self.a)
        team.release(self.a)
        git(self.a, 'add', '--', untracked.name)
        with self.assertRaises(ValueError):
            team.acquire(self.a, recover=True)
        self.assertEqual(untracked.read_text(), 'keep')

    def test_offline_retry_must_match_local_receipt(self):
        team.acquire(self.a)
        rev = record(self.a, 'work.md', 'preserve')
        hidden = self.hub.rename(self.hub.with_name('offline'))
        with self.assertRaises(ValueError):
            team.push(self.a, self.base, rev)
        hidden.rename(self.hub)
        self.clock += 181
        pending = self.a/'.zeenet/local/pending.json'
        data = dict(parent=self.base, revision=rev, tree='0'*40)
        pending.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            team.acquire(self.a, recover=True)
        data['tree'] = git(self.a, 'rev-parse', 'HEAD^{tree}')
        pending.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            team.acquire(self.a)
        self.assertTrue(team.acquire(self.a, recover=True))
        team.push(self.a, self.base, rev)
        self.assertEqual(git(self.hub, 'rev-parse', 'main'), rev)

    def test_refuse_wrong_branch_divergence_and_dirty_behind(self):
        git(self.a, 'switch', '-qc', 'topic')
        record(self.a, 'work.md', 'preserve')
        with self.assertRaises(ValueError):
            team.acquire(self.a)
        self.assertEqual(git(self.a, 'rev-parse', 'main'), self.base)
        git(self.a, 'switch', '-q', 'main')
        record(self.b, 'other.md', 'other')
        git(self.b, 'push', 'origin', 'main')
        (self.a/'.gitignore').write_text('preserve\n.zeenet/local/\n')
        with self.assertRaises(ValueError):
            team.acquire(self.a, recover=True)
        local = record(self.a, '.gitignore', 'preserve\n.zeenet/local/\n')
        with self.assertRaises(ValueError):
            team.sync(self.a)
        self.assertEqual(git(self.a, 'rev-parse', 'HEAD'), local)

    def test_public_p4_blocked_both_directions(self):
        team.acquire(self.a)
        rev = record(self.a, '.zeenet/state/phases.json', phases(4))
        with self.assertRaises(ValueError):
            team.push(self.a, self.base, rev)
        git(self.a, 'push', 'origin', 'main')
        with self.assertRaises(ValueError):
            team.sync(self.b)
        self.assertEqual(git(self.b, 'rev-parse', 'HEAD'), self.base)
        with patch.object(team, '_identity', return_value=(self.clock, 'private')):
            self.assertEqual(team.sync(self.b), rev)

    def test_unknown_origin_and_rewrites(self):
        with self.assertRaises(ValueError):
            team.check_origin(self.a)
        git(self.a, 'remote', 'set-url', 'origin', team.URL)
        team.check_origin(self.a)
        git(self.a, 'remote', 'set-url', '--push', 'origin', str(self.hub))
        with self.assertRaises(ValueError):
            team.check_origin(self.a)

    def test_ignored_collision(self):
        (self.a/'work.cache').write_text('keep')
        (self.b/'work.cache').write_text('incoming')
        git(self.b, 'add', '-f', 'work.cache')
        git(self.b, 'commit', '-qm', 'ignored')
        git(self.b, 'push', 'origin', 'main')
        with self.assertRaises(ValueError):
            team.sync(self.a)
        self.assertEqual((self.a/'work.cache').read_text(), 'keep')

    def test_require_private(self):
        with self.assertRaises(ValueError):
            team.require_private(self.a)
        with patch.object(team, '_identity', return_value=(self.clock, 'private')):
            team.require_private(self.a)

    def test_staged_changes_during_write_stop_push(self):
        team.acquire(self.a)
        rev = record(self.a, 'work.md', 'ready')
        record_path = self.a/'work.md'
        record_path.write_text('subsequent change')
        git(self.a, 'add', '--', 'work.md')
        with self.assertRaises(ValueError):
            team.push(self.a, self.base, rev)
        with self.assertRaises(ValueError):
            team.push(self.a, self.base, rev, allow_unstaged=True)
        self.assertEqual(git(self.hub, 'rev-parse', 'main'), self.base)
        self.assertEqual(git(self.a, 'show', ':work.md'), 'subsequent change')

    def test_receipt_allows_retry_with_unstaged_changes(self):
        team.acquire(self.a)
        rev = record(self.a, 'work.md', 'approved')
        (self.a/'work.md').write_text('newer')
        (self.a/'extra.md').write_text('also newer')
        self.clock += 181
        pending = self.a/'.zeenet/local/pending.json'
        data = dict(parent=self.base, revision=rev, tree='0'*40)
        pending.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            team.acquire(self.a, recover=True)
        data['tree'] = git(self.a, 'rev-parse', 'HEAD^{tree}')
        pending.write_text(json.dumps(data))
        self.assertTrue(team.acquire(self.a, recover=True))
        with self.assertRaises(ValueError):
            team.push(self.a, self.base, rev)
        team.push(self.a, self.base, rev, allow_unstaged=True)
        self.assertEqual(git(self.hub, 'show', 'main:work.md'), 'approved')
        self.assertNotIn('extra.md', git(self.hub, 'ls-tree', '--name-only', 'main'))
        self.assertEqual((self.a/'work.md').read_text(), 'newer')
        self.assertEqual((self.a/'extra.md').read_text(), 'also newer')


class ServerIdentity(unittest.TestCase):
    def test_gh_metadata_and_clock(self):
        good = dict(full_name='starqom/ZeeNet', id=1499613882, default_branch='main',
                    visibility='public', private=False, archived=False, permissions={'push': True})
        header = "HTTP/2.0 200 OK\r\nDate: Thu, 01 Jan 1970 12:00:00 GMT\r\n\r\n"
        with patch.object(team, 'check_origin'), patch.object(team, '_run') as command:
            command.return_value = header + json.dumps(good)
            self.assertEqual(team._identity(Path.cwd()), (43200, 'public'))
            for update in (dict(id=123), dict(full_name='other/project'), dict(private=True),
                           dict(permissions={'push': False}), dict(default_branch='other'),
                           dict(archived=True)):
                command.return_value = header + json.dumps({**good, **update})
                with self.assertRaises(ValueError):
                    team._identity(Path.cwd())
            command.return_value = json.dumps(good)
            with self.assertRaises(ValueError):
                team._identity(Path.cwd())
