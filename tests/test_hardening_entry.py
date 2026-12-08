"""Entry consistency; not a substitute for observing an actual agent."""
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
class EntryConsistency(unittest.TestCase):
    def test_required_playbooks_have_no_obsolete_session_caps(self):
        for rel in ('skills/vrc-dcc/references/dcc-session.md','skills/vrc-dcc/references/token-budget.md','skills/vrc-dcc/references/slice-loop.md'):
            s=(ROOT/rel).read_text(encoding='utf-8')
            for old in ('~100 silent','install **0**','One Booth SKU until','Quote `session-probe`.','~100 silent','One Booth SKU until','If you authored new C# this turn'):
                with self.subTest(path=rel,old=old):self.assertNotIn(old,s)
    def test_installer_guide_has_real_dry_run_apply_and_recovery(self):
        p=ROOT/'docs/INSTALL_TRANSACTION.md';self.assertTrue(p.exists())
        s=p.read_text(encoding='utf-8')
        for value in ('--avatar','--root-name','--scene','--apply','--rollback','--recover-lock','NOT_RUN'):
            self.assertIn(value,s)
    def test_required_task_contract_example_has_independent_poses(self):
        p=ROOT/'templates/FIT_CONTRACT.example.json';self.assertTrue(p.exists())
        import json
        d=json.loads(p.read_text(encoding='utf-8'))
        self.assertGreater(len(d['required_poses']),1);self.assertTrue(d['require_sample_identity'])
    def test_ci_uses_committed_publication_guard(self):
        s=(ROOT/'.github/workflows/ci.yml').read_text(encoding='utf-8')
        self.assertIn('--treeish HEAD',s)
        self.assertIn('--base-ref',s)
        self.assertIn('test_install_transaction.py',s)
if __name__=='__main__':unittest.main(verbosity=2)
