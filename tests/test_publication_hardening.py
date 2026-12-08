"""Publication checks against real disposable Git indexes and commit history."""
import importlib.util
import inspect
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import vrc_agent_bootstrap as guard

class PublicationHardening(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name); self.git('init','-q'); self.git('config','user.name','Fixture')
        self.git('config','user.email','fixture@example.invalid'); self.git('config','core.autocrlf','false')
        guard._results.clear()
    def git(self,*args):
        p=subprocess.run(['git','-C',str(self.root),*args],capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr); return p.stdout.strip()
    def stage(self,name,content):
        p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(content if isinstance(content,bytes) else content.encode('utf-8'))
        self.git('add','-f','--',name)
    def check(self,**kw):
        return guard.privacy_sanitize(str(self.root),**kw)
    def tree_check(self,**kw):
        if 'treeish' not in inspect.signature(guard.privacy_sanitize).parameters:
            self.fail('No committed-tree audit exists')
        return self.check(**kw)
    def test_forced_mcp_configuration_rejected(self):
        self.stage('.mcp.json','{}');self.assertGreater(self.check(),0)
    def test_forced_receipts_rejected(self):
        self.stage('receipts/test.json','{}');self.assertGreater(self.check(),0)
    def test_live_avatar_map_rejected(self):
        self.stage('maps/my-avatar/notes.json','{}');self.assertGreater(self.check(),0)
    def test_private_lesson_rejected(self):
        self.stage('notes/lessons/private.json','{}');self.assertGreater(self.check(),0)
    def test_synthetic_map_template_allowed(self):
        self.stage('maps/templates/POLICY.json','{"avatar":"AVATAR_ID"}');self.assertEqual(self.check(),0)
    def test_archive_payload_rejected(self):
        self.stage('backup.zip',b'PK\x03\x04fixture');self.assertGreater(self.check(),0)
    def test_unknown_binary_rejected(self):
        self.stage('payload.dat',b'\xff\x00\xfe\x80');self.assertGreater(self.check(),0)
    def test_avatar_identifier_in_text_rejected(self):
        self.stage('report.md','avtr_'+'11111111-2222-4333-8444-555555555555');self.assertGreater(self.check(),0)
    def test_personal_home_path_in_text_rejected(self):
        self.stage('report.md','C:'+r'\Users\real-person\Project');self.assertGreater(self.check(),0)
    def test_unknown_unicode_staged_content_inspected_without_loss(self):
        self.stage('说明.md','正常说明');self.assertEqual(self.check(),0)
    def test_committed_secret_detected_with_clean_index(self):
        self.stage('readme.md','ghp_'+'Q'*40);self.git('commit','-qm','fixture')
        self.assertGreater(self.tree_check(treeish='HEAD'),0)
    def test_secret_removed_at_tip_still_detected_in_range(self):
        self.stage('readme.md','base');self.git('commit','-qm','base');base=self.git('rev-parse','HEAD')
        self.stage('transient.md','ghp_'+'R'*40);self.git('commit','-qm','bad fixture')
        self.git('rm','-q','transient.md');self.git('commit','-qm','remove fixture')
        self.assertGreater(self.tree_check(base_ref=base),0)
    def test_clean_tree_allowed(self):
        self.stage('readme.md','generic methods');self.git('commit','-qm','base')
        self.assertEqual(self.tree_check(treeish='HEAD'),0)
    def test_invalid_ref_cannot_succeed(self):
        self.stage('readme.md','generic');self.git('commit','-qm','base')
        self.assertGreater(self.tree_check(treeish='does-not-exist'),0)
    def test_tree_and_untracked_scope_not_silently_mixed(self):
        self.stage('readme.md','generic');self.git('commit','-qm','base')
        self.assertGreater(self.tree_check(treeish='HEAD',include_untracked=True),0)

if __name__=='__main__':unittest.main(verbosity=2)
