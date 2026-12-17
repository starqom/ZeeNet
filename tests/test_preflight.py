from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools import product_check, publish, zn


class Checks(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        mock=patch.object(product_check,'run',return_value=True)
        self.run_check=mock.start()
        self.addCleanup(mock.stop)

    def files(self,*names):
        for name in names:
            path=self.root/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.touch()

    def test_p0_no_install(self):
        product_check.verify(self.root)
        self.run_check.assert_not_called()

    def test_missing_suite(self):
        self.files(*('tests/test_dummy'+str(n)+'.py' for n in range(20)))
        with self.assertRaisesRegex(ValueError,'suite missing'):
            publish.verify_tests(self.root)

    def test_required_suites_must_run(self):
        names='cockpit graph_check guard host phase_control profile progress release roles session team template preflight'.split()
        self.files(*('tests/test_'+n+'.py' for n in names))
        valid="import unittest\nclass A(unittest.TestCase):\n    def test_extra(self): pass\n"
        compile(valid,'test_extra.py','exec')
        (self.root/'tests/test_extra.py').write_text(valid)
        with self.assertRaisesRegex(ValueError,'Unit tests failed'):publish.verify_tests(self.root)

    def test_mobile_variants(self):
        from tools import guard
        for digits in ('۰۹'+'۱۲ ۰۰۰ ۰۰۰۰','٠٩'+'١٢-٠٠٠-٠٠٠٠','+98 '+'912 000 0000','09'+'12 000 0000'):
            with self.assertRaisesRegex(ValueError,'private'):
                guard.score('tools/example.txt',digits.encode(),{})

    def test_web_stops_on_install_or_types(self):
        self.files('web/package.json','web/pnpm-lock.yaml','web/tsconfig.json')
        with patch.object(product_check.shutil,'which',return_value='pnpm'):
            self.run_check.side_effect=[False,True,False]
            for step in ('web install','typecheck'):
                with self.assertRaisesRegex(ValueError,step):product_check.verify(self.root)
        self.assertEqual(self.run_check.call_count,3)
        self.assertIn('tsc',self.run_check.call_args.args[1])

    def test_failed_install_retried_and_migrations_checked_again(self):
        self.files('backend/manage.py','backend/requirements.txt')
        self.run_check.side_effect=[True,False]
        with self.assertRaisesRegex(ValueError,'backend install'):
            product_check.verify(self.root)
        self.run_check.side_effect=None
        product_check.verify(self.root)
        self.files('backend/a/migrations/0002_check.py')
        product_check.verify(self.root)
        cmds=[call.args[1] for call in self.run_check.call_args_list]
        self.assertEqual(sum('install' in c for c in cmds),3)
        self.assertEqual(sum('makemigrations' in c for c in cmds),2)

    def test_blocks_migration_drift(self):
        self.files('backend/manage.py','backend/requirements.txt')
        self.run_check.side_effect=lambda _,c,e:'makemigrations' not in c
        with self.assertRaisesRegex(ValueError,'migration drift'):
            product_check.verify(self.root)
        self.assertFalse(any('test' in c.args[1] for c in self.run_check.call_args_list))

    def test_client_flags_checked(self):
        with patch.object(zn.ck,'phase',return_value='P0'),patch.object(zn.ck,'load',return_value={'rows':{}}),patch.object(zn.shutil,'which',return_value='opencode'),patch.object(zn.subprocess,'run') as cli:
            cli.return_value.stdout=b'--standalone --prompt --agent'
            cli.return_value.stderr=b''
            cmd=zn.command('opencode')
            self.assertIn('zn-conductor',cmd)
            self.assertIn('HOST.md',cmd[-1])
            cli.return_value.stdout=b'--agent'
            with self.assertRaises(ValueError):zn.command('opencode')

    @patch.object(zn,'identity',return_value='writer')
    @patch.object(zn.ck,'phase',return_value='P0')
    @patch.dict(zn.os.environ,ZN_CLIENT='opencode')
    def test_missing_host_no_transfer(self,*_):
        with patch.object(zn.release,'_config',side_effect=ValueError('hidden')),patch.object(zn.release,'_connect') as ftp:
            with self.assertRaisesRegex(ValueError,'local test profile'):zn.host_check()
            ftp.assert_not_called()

    @patch.object(zn,'identity',return_value='writer')
    @patch.object(zn.ck,'phase',return_value='P0')
    @patch.dict(zn.os.environ,ZN_CLIENT='opencode')
    def test_unverified_host_no_release(self,*_):
        with patch.object(zn,'sha',return_value='a'*40),patch.object(zn.ck,'load',return_value={'rows':{}}),patch.object(zn.release,'deploy') as send:
            with self.assertRaisesRegex(ValueError,'P0-12 evidence'):zn.main(['host-release'])
            send.assert_not_called()

    def test_desktop_dedicated_loopback(self):
        with patch.object(zn.shutil,'which',return_value='opencode'),patch.object(zn.subprocess,'run') as cli:
            cli.return_value.stdout=b'--hostname --port'
            cli.return_value.stderr=b''
            self.assertEqual(zn.command('opencode',desktop=True),
                             ['opencode','serve','--hostname','127.0.0.1','--port','4096'])
            cli.return_value.stdout=b'--port'
            with self.assertRaises(ValueError):zn.command('opencode',desktop=True)

    def test_desktop_uses_writer_and_ephemeral_password(self):
        from contextlib import redirect_stdout
        import io
        with patch.object(zn.team,'assert_writer'),patch.object(zn.publish,'retry'),patch.object(zn,'show'),patch.object(zn.ck,'write'),patch.object(zn,'command',return_value=['opencode','serve']),patch.object(zn.subprocess,'Popen') as child,patch.object(zn,'handle',return_value=0),redirect_stdout(io.StringIO()):
            child.return_value.poll.return_value=0
            self.assertEqual(zn.launch('opencode',desktop=True),0)
            env=child.call_args.kwargs['env']
            self.assertEqual(env['ZN_CLIENT'],'opencode')
            self.assertEqual(len(env['ZN_SESSION']),64)
            self.assertEqual(len(env['OPENCODE_PASSWORD']),48)
            self.assertEqual(env['OPENCODE_PASSWORD'],env['OPENCODE_SERVER_PASSWORD'])
