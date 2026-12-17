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
        (self.root/'tests/test_extra.py').write_text('import unittest\\nclass A(unittest.TestCase):\\n    def test_extra(self): pass\\n')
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
        with patch.object(zn.shutil,'which',return_value='opencode'),patch.object(zn.subprocess,'run') as cli:
            cli.return_value.stdout=b'--standalone --prompt --agent'
            cli.return_value.stderr=b''
            self.assertIn('zn-conductor',zn.command('opencode'))
            cli.return_value.stdout=b'--agent'
            with self.assertRaises(ValueError):zn.command('opencode')
