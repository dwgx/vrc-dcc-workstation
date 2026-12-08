"""Real temporary Git indexes exercise the public preflight; no user configuration."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'scripts/vrc_agent_bootstrap.py'
if SCRIPT.is_file():
    spec=importlib.util.spec_from_file_location('bootstrap',SCRIPT)
    bootstrap=importlib.util.module_from_spec(spec); spec.loader.exec_module(bootstrap)
else:
    bootstrap=None

class BootstrapTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(bootstrap,'bootstrap implementation missing')
        bootstrap._results.clear()
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.git('init','-q')

    def git(self,*args):
        return subprocess.run(['git','-C',str(self.root),*args],check=True,capture_output=True)

    def stage(self,name,text):
        path=self.root/name; path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(text,encoding='utf-8'); self.git('add','--',name)

    def test_non_repository_is_failure(self):
        with tempfile.TemporaryDirectory() as other:
            self.assertGreater(bootstrap.privacy_sanitize(other),0)

    def test_git_version_failure_is_not_pass(self):
        with patch.object(bootstrap.shutil,'which',return_value='git'), patch.object(bootstrap,'_run',return_value=(1,'failed')):
            bootstrap.check_git()
        self.assertTrue(any(r['status']=='FAIL' for r in bootstrap._results))

    def test_scene_is_blocked_not_warning(self):
        self.stage('example.unity','synthetic scene')
        self.assertGreater(bootstrap.privacy_sanitize(str(self.root)),0)

    def test_staged_secret_scanned_by_default(self):
        self.stage('readme.txt','token: '+'ghp_'+'A'*40)
        self.assertGreater(bootstrap.privacy_sanitize(str(self.root)),0)

    def test_staged_bytes_not_worktree_bytes(self):
        self.stage('readme.txt','ghp_'+'B'*40)
        (self.root/'readme.txt').write_text('benign',encoding='utf-8')
        self.assertGreater(bootstrap.privacy_sanitize(str(self.root)),0)

    def test_long_content_tail_scanned(self):
        self.stage('readme.txt','x'*270000+'\n'+'ghp_'+'C'*40)
        self.assertGreater(bootstrap.privacy_sanitize(str(self.root)),0)

    def test_untracked_deep_content_scanned(self):
        (self.root/'readme.txt').write_text('ghp_'+'D'*40,encoding='utf-8')
        self.assertGreater(bootstrap.privacy_sanitize(str(self.root),include_untracked=True,deep=True),0)

    def test_generic_security_documentation_not_a_secret(self):
        self.stage('SECURITY.md','Do not store api_key values or set-cookie headers.\n')
        self.assertEqual(bootstrap.privacy_sanitize(str(self.root),deep=True),0)

    def test_staged_deletion_does_not_publish_asset(self):
        self.stage('example.fbx','synthetic not a real mesh')
        self.git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','fixture')
        self.git('rm','example.fbx')
        self.assertEqual(bootstrap.privacy_sanitize(str(self.root)),0)

    def test_git_index_failure_is_not_clean(self):
        original=bootstrap._git
        def failure(repo,*args):
            if args and args[0]=='diff': return 1,'failed'
            return original(repo,*args)
        with patch.object(bootstrap,'_git',side_effect=failure):
            self.assertGreater(bootstrap.privacy_sanitize(str(self.root)),0)

    def test_clean_utf8_filename(self):
        self.stage('文档.md','Generic workflow without personal information.\n')
        self.assertEqual(bootstrap.privacy_sanitize(str(self.root)),0)

if __name__=='__main__':
    unittest.main()
