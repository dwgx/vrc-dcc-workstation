#!/usr/bin/env python3
"""Offline, explicit-target DCC package install with preimages and recovery.

Default is a read-only plan. This does not open Unity, resolve packages, compile
C#, verify a live Descriptor, or authorize an Avatar upload. The caller must
hold exclusive project ownership; the lock coordinates this installer only.
"""
from __future__ import annotations
import argparse
import base64
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import uuid

FILES = ('Packages/manifest.json', 'Assets/VrcDcc/POLICY.json')
MAX_FILE = 8 * 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def encode(data):
    return base64.b64encode(data).decode('ascii') if data is not None else None


def decode(value):
    if value is None: return None
    if not isinstance(value,str) or len(value) > MAX_FILE*2: raise RuntimeError('Invalid stored preimage')
    try: return base64.b64decode(value, validate=True)
    except ValueError as exc: raise RuntimeError('Invalid stored preimage') from exc


def safe_path(path):
    """Reject symlink/junction ancestors, rather than following them silently."""
    p=Path(os.path.abspath(path))
    for part in (p,*p.parents):
        if part.is_symlink() or (part.exists() and getattr(part.lstat(),'st_file_attributes',0) & 0x400):
            raise RuntimeError('Linked/reparse path is not supported: '+str(part))
    return p


def read_bytes(path):
    p=safe_path(path)
    if not p.exists(): return None
    if not p.is_file() or p.stat().st_size>MAX_FILE: raise RuntimeError('Not a bounded regular file: '+str(p))
    return p.read_bytes()


def read_object(data):
    try:
        def unique(pairs):
            result={}
            for key,value in pairs:
                if key in result: raise ValueError('duplicate JSON key')
                result[key]=value
            return result
        obj=json.loads(data.decode('utf-8-sig'),object_pairs_hook=unique)
    except (AttributeError,UnicodeError,ValueError) as exc:
        raise RuntimeError('Expected a valid JSON object') from exc
    if not isinstance(obj,dict): raise RuntimeError('Expected a JSON object')
    return obj


def package_digest(package):
    entries={}
    for p in sorted(package.rglob('*')):
        safe_path(p)
        if p.is_file(): entries[p.relative_to(package).as_posix()]=digest(read_bytes(p))
        if len(entries)>10000: raise RuntimeError('Package exceeds bounded source inventory')
    return digest(json.dumps(entries,sort_keys=True).encode())


def plan_install(project, station, avatar, scene, root_name):
    project,station=safe_path(project),safe_path(station)
    if project == station or project.is_relative_to(station):
        raise RuntimeError('Use a distinct explicit Avatar project, not the station tree')
    if not isinstance(avatar,str) or not re.fullmatch(r'[a-z][a-z0-9-]*',avatar):
        raise RuntimeError('Explicit avatar map id is required')
    if not isinstance(root_name,str) or not root_name.strip() or root_name in {'AVATAR_ID','?'}:
        raise RuntimeError('Explicit observed Unity root name is required')
    if not isinstance(scene,str): raise RuntimeError('Explicit scene is required')
    parts=scene.replace('\\','/').split('/')
    if len(parts)<2 or parts[0]!='Assets' or any(p in {'','.','..'} or ':' in p for p in parts) or not scene.endswith('.unity'):
        raise RuntimeError('Scene must be an Assets-relative .unity path')
    scene='/'.join(parts)
    if not (project/'Assets').is_dir(): raise RuntimeError('Not a Unity project')
    version=read_bytes(project/'ProjectSettings/ProjectVersion.txt')
    if not version or not re.search(rb'^m_EditorVersion: 2022\.3\.',version,re.M):
        raise RuntimeError('This installer supports the declared Unity 2022.3 Avatar pipeline only')
    scene_bytes=read_bytes(project/scene)
    if scene_bytes is None: raise RuntimeError('Selected saved scene does not exist')
    package=station/'unity/vrc-dcc-tools'
    if read_object(read_bytes(package/'package.json')).get('name')!='com.vrc-dcc.tools':
        raise RuntimeError('Package identity mismatch')
    if (project/'Packages/com.vrc-dcc.tools').exists():
        raise RuntimeError('Embedded package overrides manifest entry; do not shadow it')
    policy_bytes=read_bytes(station/'maps'/avatar/'POLICY.json');policy=read_object(policy_bytes)
    if type(policy.get('schema')) is not int or policy['schema']!=1 or policy.get('avatar')!=avatar or policy.get('unity_root_name')!=root_name:
        raise RuntimeError('Map policy does not match explicit avatar/root identity')
    manifest_bytes=read_bytes(project/FILES[0]);manifest=read_object(manifest_bytes)
    deps=manifest.get('dependencies')
    if not isinstance(deps,dict) or 'com.vrchat.avatars' not in deps:
        raise RuntimeError('VRChat Avatar dependency was not found')
    intended='file:'+package.as_posix()
    existing=deps.get('com.vrc-dcc.tools')
    if existing is not None and existing!=intended:
        raise RuntimeError('Existing DCC dependency differs; explicit migration is a separate operation')
    after_manifest=manifest_bytes
    if existing is None:
        deps['com.vrc-dcc.tools']=intended
        after_manifest=(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
    old_policy=read_bytes(project/FILES[1])
    if old_policy is not None and read_object(old_policy)!=policy:
        raise RuntimeError('Existing project policy differs; refusing overwrite')
    after_policy=old_policy if old_policy is not None else policy_bytes
    writes=[]
    for name,before,after in ((FILES[0],manifest_bytes,after_manifest),(FILES[1],old_policy,after_policy)):
        writes.append({'path':name,'before_sha256':digest(before),'after_sha256':digest(after),
                       'before':encode(before),'after':encode(after)})
    return {'schema_version':1,'status':'PLANNED','project':str(project),'station':str(station),
            'avatar':avatar,'scene':scene,'root_name':root_name,
            'inputs':{'scene':digest(scene_bytes),'version':digest(version),
                      'source_policy':digest(policy_bytes),'package':package_digest(package)},
            'writes':writes,'scope':'offline_file_install_not_editor_or_avatar_acceptance'}


def atomic_write(path,data):
    path=safe_path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,temp=tempfile.mkstemp(prefix='.'+path.name+'.',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as stream:
            stream.write(data);stream.flush();os.fsync(stream.fileno())
        os.replace(temp,path)
    finally:
        if os.path.exists(temp): os.unlink(temp)


def write_journal(path,record):
    atomic_write(path,(json.dumps(record,indent=2,ensure_ascii=False)+'\n').encode('utf-8'))


def idle(project):
    if (project/'Temp/UnityLockfile').exists():
        raise RuntimeError('Unity lock marker exists; close the intended Editor normally before offline apply/recovery')


@contextmanager
def transaction_lock(project,receipt):
    lock=safe_path(project/'.vrc-dcc-install.lock')
    try: fd=os.open(lock,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    except FileExistsError as exc: raise RuntimeError('Installer lock already exists; inspect its receipt before recovery') from exc
    token={'transaction':str(receipt),'nonce':uuid.uuid4().hex,'pid':os.getpid()}
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(token,f);f.flush();os.fsync(f.fileno())
        yield
    finally:
        pending=False
        if receipt.exists():
            try: pending=read_object(read_bytes(receipt)).get('status') in {'PREPARED','ROLLING_BACK','RECOVERY_REQUIRED'}
            except (OSError,RuntimeError): pending=True
        if not pending and lock.is_file() and read_object(read_bytes(lock))==token:
            lock.unlink()


def validate_record(project,record):
    if record.get('schema_version')!=1 or safe_path(record.get('project',''))!=project:
        raise RuntimeError('Receipt project identity mismatch')
    rows=record.get('writes')
    if not isinstance(rows,list) or [r.get('path') for r in rows if isinstance(r,dict)]!=list(FILES):
        raise RuntimeError('Unexpected receipt write set')
    for row in rows:
        for phase in ('before','after'):
            if digest(decode(row.get(phase)))!=row.get(phase+'_sha256'):
                raise RuntimeError('Receipt bytes and digest disagree')
        if decode(row['after']) is None: raise RuntimeError('Missing intended bytes')
    return rows


def verify_restore(project,rows,allow_partial=False):
    # Preflight every file before restoring any. Do not erase an unrelated edit.
    for row in rows:
        current=digest(read_bytes(project/row['path']))
        allowed={row['after_sha256']}
        if allow_partial: allowed.add(row['before_sha256'])
        if current not in allowed: raise RuntimeError('Rollback refused: current bytes changed at '+row['path'])
def restore(project,rows,allow_partial=False):
    verify_restore(project,rows,allow_partial)
    for row in reversed(rows):
        path=project/row['path'];before=decode(row['before'])
        if digest(read_bytes(path))==row['before_sha256']: continue
        if before is None:
            path.unlink()
        else: atomic_write(path,before)


def apply_install(plan,receipt_root):
    if not isinstance(plan,dict): raise RuntimeError('Invalid plan')
    args={k:plan.get(k) for k in ('project','station','avatar','scene','root_name')}
    fresh=plan_install(**args)
    if plan!=fresh: raise RuntimeError('Plan or inputs changed; inspect a fresh dry-run')
    project=safe_path(plan['project']);idle(project)
    if all(r['before_sha256']==r['after_sha256'] for r in plan['writes']):
        return {'status':'NO_CHANGE','scope':plan['scope']}
    root=safe_path(receipt_root)
    if root.is_relative_to(project): raise RuntimeError('Store private installation receipts outside the Avatar project')
    receipt=root/(uuid.uuid4().hex+'.json')
    with transaction_lock(project,receipt):
        idle(project)
        if plan_install(**args)!=plan: raise RuntimeError('Inputs changed before transaction')
        journal={**plan,'status':'PREPARED','receipt':str(receipt)}
        write_journal(receipt,journal)  # durable preimages before the first project write
        try:
            for row in plan['writes']:
                if row['before_sha256']==row['after_sha256']: continue
                path=project/row['path']
                if digest(read_bytes(path))!=row['before_sha256']:
                    raise RuntimeError('Concurrent source change at '+row['path'])
                atomic_write(path,decode(row['after']))
            for row in plan['writes']:
                if digest(read_bytes(project/row['path']))!=row['after_sha256']:
                    raise RuntimeError('Installed bytes did not match')
            journal['status']='COMMITTED';write_journal(receipt,journal)
        except Exception as exc:
            try:
                restore(project,plan['writes'],allow_partial=True)
                journal['status']='ROLLED_BACK';write_journal(receipt,journal)
            except Exception as rollback_error:
                journal['status']='RECOVERY_REQUIRED'
                try: write_journal(receipt,journal)
                except OSError: pass
                raise RuntimeError('Recovery required; preserve original receipt '+str(receipt)) from rollback_error
            raise RuntimeError('Install failed; project file bytes restored; receipt '+str(receipt)) from exc
    return {'status':'COMMITTED','receipt':str(receipt),'scope':plan['scope'],
            'note':'Package resolution, compilation and live tool attachment are NOT_RUN.'}


def rollback_install(project,receipt,recover_lock=False):
    project=safe_path(project);receipt=safe_path(receipt);idle(project)
    record=read_object(read_bytes(receipt));rows=validate_record(project,record)
    pending={'PREPARED','ROLLING_BACK','RECOVERY_REQUIRED'}
    if record.get('status') not in pending|{'COMMITTED'}:
        raise RuntimeError('Receipt is not a rollback/recovery candidate')
    partial=record['status'] in pending
    verify_restore(project,rows,allow_partial=partial)
    lock=safe_path(project/'.vrc-dcc-install.lock')
    if recover_lock and lock.exists():
        token=read_object(read_bytes(lock))
        if not partial or token.get('transaction')!=str(receipt):
            raise RuntimeError('Recovery lock does not belong to this unfinished receipt')
        # Explicit operator action only, after independently confirming the recorded
        # process stopped. PID reuse means a PID alone cannot prove stale ownership.
        lock.unlink()
    with transaction_lock(project,receipt):
        verify_restore(project,rows,allow_partial=partial)
        record['status']='ROLLING_BACK';write_journal(receipt,record)
        try:
            restore(project,rows,allow_partial=partial)
            record['status']='ROLLED_BACK';write_journal(receipt,record)
        except Exception as exc:
            record['status']='RECOVERY_REQUIRED'
            try: write_journal(receipt,record)
            except OSError: pass
            raise RuntimeError('Rollback interrupted; retain receipt and inspect before retry: '+str(receipt)) from exc
    return {'status':'ROLLED_BACK','receipt':str(receipt),'scope':'file_bytes_only_not_package_resolution'}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project',type=Path,required=True)
    parser.add_argument('--station',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--avatar');parser.add_argument('--scene');parser.add_argument('--root-name')
    parser.add_argument('--apply',action='store_true');parser.add_argument('--rollback',type=Path)
    parser.add_argument('--receipt-root',type=Path)
    parser.add_argument('--recover-lock',action='store_true',help='Explicit recovery only after verifying the recorded prior writer has stopped')
    args=parser.parse_args(argv)
    try:
        if args.recover_lock and not args.rollback: raise RuntimeError('--recover-lock requires --rollback')
        if args.apply and args.rollback: raise RuntimeError('Choose apply or rollback, not both')
        if args.apply or args.rollback:
            # Windows shells can expand an 8.3 alias while the explicit argument
            # retains it. Verify filesystem identity, not path spelling; both
            # paths still pass the symlink/junction rejection first.
            if not safe_path(Path.cwd()).samefile(safe_path(args.project)):
                raise RuntimeError('Apply/recovery must run from the explicitly selected Avatar project directory')
        if args.rollback: result=rollback_install(args.project,args.rollback,recover_lock=args.recover_lock)
        else:
            plan=plan_install(args.project,args.station,args.avatar,args.scene,args.root_name)
            if args.apply:
                result=apply_install(plan,args.receipt_root or args.station/'Reports/installs')
            else:
                result={**plan,'writes':[{k:v for k,v in row.items() if k not in {'before','after'}} for row in plan['writes']]}
    except (OSError,ValueError,TypeError,RuntimeError) as exc:
        result={'status':'REFUSED','error':str(exc),'avatar_accepted':False}
    print(json.dumps(result,ensure_ascii=True,indent=2))
    return 2 if result['status']=='REFUSED' else 0


if __name__=='__main__':raise SystemExit(main())
