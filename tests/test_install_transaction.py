"""Installer tests use disposable Unity-shaped folders, never the real project."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'scripts/install_dcc_tools.py'
if SCRIPT.exists():
    spec=importlib.util.spec_from_file_location('install_dcc_tools',SCRIPT)
    installer=importlib.util.module_from_spec(spec);spec.loader.exec_module(installer)
else:installer=None

class InstallTransaction(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(installer,'transactional installer is not present')
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name);self.project=self.base/'Documents'/'DifferentProjectName'
        self.station=self.base/'station';self.receipts=self.base/'receipts'
        for p in ['Assets','Packages','ProjectSettings']:(self.project/p).mkdir(parents=True,exist_ok=True)
        self.manifest=self.project/'Packages/manifest.json'; self.policy=self.project/'Assets/VrcDcc/POLICY.json'
        self.original=b'{"dependencies":{"com.vrchat.avatars":"3.10.6"},"scopedRegistries":[]}\n'
        self.manifest.write_bytes(self.original)
        (self.project/'ProjectSettings/ProjectVersion.txt').write_text('m_EditorVersion: 2022.3.22f1\n')
        (self.project/'Assets/fixture.unity').write_text('%YAML 1.1\n# synthetic')
        pkg=self.station/'unity/vrc-dcc-tools';pkg.mkdir(parents=True)
        (pkg/'package.json').write_text('{"name":"com.vrc-dcc.tools","version":"0.1.0"}')
        self.source=self.station/'maps/fixture/POLICY.json';self.source.parent.mkdir(parents=True)
        self.source.write_text(json.dumps({'schema':1,'avatar':'fixture','unity_root_name':'Exact Root'}))
    def plan(self):
        return installer.plan_install(self.project,self.station,'fixture','Assets/fixture.unity','Exact Root')
    def apply(self,plan=None):
        return installer.apply_install(plan or self.plan(),self.receipts)
    def snapshot(self):
        return {p.relative_to(self.project).as_posix():p.read_bytes() for p in self.project.rglob('*') if p.is_file()}
    def test_dry_run_does_not_write(self):
        before=self.snapshot();r=self.plan();self.assertEqual(r['status'],'PLANNED');self.assertEqual(before,self.snapshot())
    def test_documents_project_with_different_basename_supported(self):
        r=self.apply();self.assertEqual(r['status'],'COMMITTED')
        self.assertEqual(json.loads(self.policy.read_text())['avatar'],'fixture')
    def test_root_identity_mismatch_refused_before_writes(self):
        self.source.write_text('{"schema":1,"avatar":"fixture","unity_root_name":"Wrong"}')
        before=self.snapshot()
        with self.assertRaises(RuntimeError):self.plan()
        self.assertEqual(before,self.snapshot())
    def test_existing_dependency_not_overwritten(self):
        d=json.loads(self.original);d['dependencies']['com.vrc-dcc.tools']='https://example.invalid/owner-package.git'
        self.manifest.write_text(json.dumps(d));before=self.snapshot()
        with self.assertRaises(RuntimeError):self.plan()
        self.assertEqual(before,self.snapshot())
    def test_existing_policy_not_overwritten(self):
        self.policy.parent.mkdir();self.policy.write_text('{"schema":1,"avatar":"other","unity_root_name":"Other"}')
        before=self.snapshot()
        with self.assertRaises(RuntimeError):self.plan()
        self.assertEqual(before,self.snapshot())
    def test_idempotent_second_apply_does_not_rewrite(self):
        self.apply();before=self.snapshot();r=self.apply()
        self.assertEqual(r['status'],'NO_CHANGE');self.assertEqual(before,self.snapshot())
    def test_manifest_drift_after_plan_refused(self):
        plan=self.plan();self.manifest.write_bytes(self.original+b' ');before=self.snapshot()
        with self.assertRaises(RuntimeError):self.apply(plan)
        self.assertEqual(before,self.snapshot())
    def test_source_package_drift_after_plan_refused(self):
        plan=self.plan();(self.station/'unity/vrc-dcc-tools/new.cs').write_text('// changed');before=self.snapshot()
        with self.assertRaises(RuntimeError):self.apply(plan)
        self.assertEqual(before,self.snapshot())
    def test_second_write_failure_restores_original_bytes(self):
        plan=self.plan();original=installer.atomic_write;failed=[False]
        def fail_once(path,data):
            if Path(path)==self.policy and not failed[0]:failed[0]=True;raise OSError('injected policy write failure')
            return original(path,data)
        with patch.object(installer,'atomic_write',side_effect=fail_once):
            with self.assertRaises(RuntimeError):self.apply(plan)
        self.assertEqual(self.manifest.read_bytes(),self.original);self.assertFalse(self.policy.exists())
        self.assertFalse((self.project/'.vrc-dcc-install.lock').exists())
    def test_explicit_rollback_restores_bytes(self):
        r=self.apply();rr=installer.rollback_install(self.project,Path(r['receipt']))
        self.assertEqual(rr['status'],'ROLLED_BACK');self.assertEqual(self.manifest.read_bytes(),self.original)
        self.assertFalse(self.policy.exists())
    def test_rollback_refuses_concurrent_changes(self):
        r=self.apply();self.manifest.write_text('{"dependencies":{},"owner_change":true}')
        before=self.snapshot()
        with self.assertRaises(RuntimeError):installer.rollback_install(self.project,Path(r['receipt']))
        self.assertEqual(before,self.snapshot())
    def test_lock_blocks_second_writer(self):
        (self.project/'.vrc-dcc-install.lock').write_text('other writer');before=self.snapshot()
        with self.assertRaises(RuntimeError):self.apply()
        self.assertEqual(before,self.snapshot())
    def test_live_editor_marker_blocks_apply(self):
        (self.project/'Temp').mkdir();(self.project/'Temp/UnityLockfile').write_text('busy')
        before=self.snapshot()
        with self.assertRaises(RuntimeError):self.apply()
        self.assertEqual(before,self.snapshot())
    def test_embedded_package_blocks_shadow_install(self):
        (self.project/'Packages/com.vrc-dcc.tools').mkdir()
        with self.assertRaises(RuntimeError):self.plan()
    def test_scene_path_escape_refused(self):
        with self.assertRaises(RuntimeError):installer.plan_install(self.project,self.station,'fixture','../else.unity','Exact Root')
    def test_tampered_plan_cannot_write_arbitrary_file(self):
        plan=self.plan();plan['writes'][0]['path']='Assets/unrelated.txt';before=self.snapshot()
        with self.assertRaises(RuntimeError):self.apply(plan)
        self.assertEqual(before,self.snapshot())
    def test_wrong_project_rollback_refused(self):
        r=self.apply()
        with self.assertRaises(RuntimeError):installer.rollback_install(self.base/'other',Path(r['receipt']))
    def test_cli_dry_run_outputs_structured_plan(self):
        p=subprocess.run([sys.executable,'-B',str(SCRIPT),'--project',str(self.project),'--station',str(self.station),'--avatar','fixture','--scene','Assets/fixture.unity','--root-name','Exact Root'],capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr);self.assertEqual(json.loads(p.stdout)['status'],'PLANNED')
        self.assertEqual(self.manifest.read_bytes(),self.original);self.assertFalse(self.policy.exists())


    def test_prepared_journal_write_failure_keeps_project_untouched(self):
        before=self.snapshot()
        with patch.object(installer,'write_journal',side_effect=OSError('journal storage unavailable')):
            with self.assertRaises((OSError,RuntimeError)):self.apply()
        self.assertEqual(before,self.snapshot())

    def test_committed_journal_failure_restores_project(self):
        before=self.snapshot();original=installer.write_journal
        def fail_terminal(path,record):
            if record['status']=='COMMITTED':raise OSError('terminal receipt failure')
            return original(path,record)
        with patch.object(installer,'write_journal',side_effect=fail_terminal):
            with self.assertRaises(RuntimeError):self.apply()
        self.assertEqual(before,self.snapshot())

    def test_incomplete_rollback_retains_lock_for_explicit_recovery(self):
        original=installer.atomic_write
        def fail_target(path,data):
            if Path(path)==self.policy:raise OSError('policy failure')
            if Path(path)==self.manifest and data==self.original:raise OSError('restore failure')
            return original(path,data)
        with patch.object(installer,'atomic_write',side_effect=fail_target):
            with self.assertRaises(RuntimeError):self.apply()
        lock=self.project/'.vrc-dcc-install.lock'
        self.assertTrue(lock.exists(),'incomplete recovery must not unlock a half-written project')
        rec=next(self.receipts.glob('*.json'))
        self.assertEqual(json.loads(rec.read_text())['status'],'RECOVERY_REQUIRED')
        self.assertIn('recover_lock',__import__('inspect').signature(installer.rollback_install).parameters)
        r=installer.rollback_install(self.project,rec,recover_lock=True)
        self.assertEqual(r['status'],'ROLLED_BACK');self.assertEqual(self.manifest.read_bytes(),self.original)
        self.assertFalse(lock.exists())

    def test_rollback_second_file_failure_is_retryable(self):
        r=self.apply();original=installer.atomic_write
        def fail_restore(path,data):
            if Path(path)==self.manifest:raise OSError('restore failure')
            return original(path,data)
        with patch.object(installer,'atomic_write',side_effect=fail_restore):
            with self.assertRaises((OSError,RuntimeError)):installer.rollback_install(self.project,Path(r['receipt']))
        rec=Path(r['receipt']);self.assertEqual(json.loads(rec.read_text())['status'],'RECOVERY_REQUIRED')
        installer.rollback_install(self.project,rec,recover_lock=True)
        self.assertEqual(self.manifest.read_bytes(),self.original)

    def test_corrupt_preimage_rejected_before_rollback(self):
        r=self.apply();rec=Path(r['receipt']);data=json.loads(rec.read_text());data['writes'][0]['before']='bm90LXRoZS1vcmlnaW5hbA=='
        rec.write_text(json.dumps(data));before=self.snapshot()
        with self.assertRaises(RuntimeError):installer.rollback_install(self.project,rec)
        self.assertEqual(before,self.snapshot())

    def test_linked_policy_parent_refused(self):
        target=self.base/'outside';target.mkdir()
        try:(self.project/'Assets/VrcDcc').symlink_to(target,target_is_directory=True)
        except OSError:self.skipTest('OS does not permit fixture symlinks')
        with self.assertRaises(RuntimeError):self.plan()

    def test_source_policy_drift_after_plan_refused(self):
        plan=self.plan();self.source.write_text(self.source.read_text()+' ')
        before=self.snapshot()
        with self.assertRaises(RuntimeError):self.apply(plan)
        self.assertEqual(before,self.snapshot())

    def test_duplicate_manifest_keys_refused(self):
        self.manifest.write_text('{"dependencies":{},"dependencies":{"com.vrchat.avatars":"3"}}')
        with self.assertRaises(RuntimeError):self.plan()


    def test_powershell_wrapper_dry_run_and_rollback(self):
        shell=__import__('shutil').which('pwsh') or __import__('shutil').which('powershell')
        if not shell:self.skipTest('PowerShell unavailable on this test runner')
        command=[shell,'-NoProfile','-ExecutionPolicy','Bypass','-File',str(ROOT/'scripts/install-vrc-dcc-tools.ps1'),
                 '-ProjectPath',str(self.project),'-StationPath',str(self.station),'-Avatar','fixture',
                 '-Scene','Assets/fixture.unity','-RootName','Exact Root','-ReceiptRoot',str(self.receipts)]
        def call(args):
            p=subprocess.run(args,cwd=self.project,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=60)
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)
            return json.loads(p.stdout)
        before=self.snapshot();self.assertEqual(call(command)['status'],'PLANNED');self.assertEqual(before,self.snapshot())
        result=call(command+['-Apply']);self.assertEqual(result['status'],'COMMITTED')
        result=call(command+['-RollbackReceipt',result['receipt']]);self.assertEqual(result['status'],'ROLLED_BACK')
        self.assertEqual(before,self.snapshot())

    def test_cli_apply_refuses_control_plane_cwd(self):
        args=[sys.executable,'-B',str(SCRIPT),'--project',str(self.project),'--station',str(self.station),
              '--avatar','fixture','--scene','Assets/fixture.unity','--root-name','Exact Root','--apply']
        before=self.snapshot();p=subprocess.run(args,cwd=self.base,capture_output=True,text=True)
        self.assertEqual(p.returncode,2,p.stderr);self.assertEqual(json.loads(p.stdout)['status'],'REFUSED')
        self.assertEqual(before,self.snapshot())


    @unittest.skipUnless(sys.platform == 'win32', 'Windows 8.3 alias regression')
    def test_cli_same_project_short_path_alias_is_not_wrong_cwd(self):
        import ctypes
        buffer=ctypes.create_unicode_buffer(32768)
        size=ctypes.windll.kernel32.GetShortPathNameW(str(self.project),buffer,len(buffer))
        if not size or Path(buffer.value)==self.project:
            self.skipTest('Filesystem does not generate a distinct short alias')
        alias=Path(buffer.value)
        self.assertTrue(alias.samefile(self.project))
        args=[sys.executable,'-B',str(SCRIPT),'--project',str(alias),'--station',str(self.station),
              '--avatar','fixture','--scene','Assets/fixture.unity','--root-name','Exact Root',
              '--receipt-root',str(self.receipts),'--apply']
        proc=subprocess.run(args,cwd=self.project,capture_output=True,text=True)
        self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)
        installed=json.loads(proc.stdout);self.assertEqual(installed['status'],'COMMITTED')
        proc=subprocess.run([sys.executable,'-B',str(SCRIPT),'--project',str(alias),'--rollback',installed['receipt']],
                            cwd=self.project,capture_output=True,text=True)
        self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)
        self.assertEqual(self.manifest.read_bytes(),self.original);self.assertFalse(self.policy.exists())

if __name__=='__main__':unittest.main(verbosity=2)
