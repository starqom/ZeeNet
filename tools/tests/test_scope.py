import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import zn_ops


class OwnerScope(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / 'docs/07-plan/plan-status.json').read_text(encoding='utf-8'))

    def test_external_rows_retain_ids_under_p11(self):
        zn_ops.validate_plan(self.data)
        p11 = next(p for p in self.data['phases'] if p['id'] == 'P11')
        self.assertTrue({'P0-12', 'P0-18', 'P1-14'} <= {r['id'] for r in p11['rows']})

    def test_reject_stale_counts_and_role(self):
        for key in ('count', 'role', 'receipt'):
            data = copy.deepcopy(self.data)
            if key == 'count':
                data['phases'][0]['accepted'] += 1
            elif key == 'role':
                data['phases'][0]['rows'][0]['role'] = 'obsolete'
            else:
                data['phases'][0]['rows'][0]['receipt'] = None
            with self.subTest(key=key), self.assertRaises(zn_ops.OpsError):
                zn_ops.validate_plan(data)

    def test_context_uses_actual_phase_for_moved_rows(self):
        import zn_context
        ctx = zn_context.context('P0-12', 'platform')
        self.assertEqual('P11', ctx['phase'])
        self.assertEqual('P3', zn_context.context('P3-02', 'backend')['phase'])
        self.assertIsNone(zn_context.context('governance', 'platform')['phase'])
