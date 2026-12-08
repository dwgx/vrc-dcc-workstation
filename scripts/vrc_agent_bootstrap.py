#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
vrc_agent_bootstrap.py - agent-first preflight and privacy-sanitize verifier for
a portable, project-scoped VRChat DCC workstation.

Self-contained. Python 3.10+ stdlib only. Read-only: it detects installed tools
and audits git staging. It never installs packages or opens an editor GUI,
never touches SDK credentials, and never pushes. Blender --version is a bounded
version-only process. Tool presence is not live editor connectivity.

Usage:
    python -B scripts/vrc_agent_bootstrap.py --check
    python -B scripts/vrc_agent_bootstrap.py --detect-unity
    python -B scripts/vrc_agent_bootstrap.py --detect-blender
    python -B scripts/vrc_agent_bootstrap.py --detect-mcp
    python -B scripts/vrc_agent_bootstrap.py --verify-privacy-sanitize [--repo PATH] [--untracked] [--deep]

Exit codes: 0 ok (WARN/SKIP allowed), 1 usage error, 2 hard check failure,
3 privacy violation found.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

IS_WIN = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"
IS_LINUX = platform.system() == "Linux"

MIN_PYTHON = (3, 10)
EXPECTED_UNITY = "2022.3"  # avatar pipeline targets 2022.3 LTS, not Unity 6
EXPECTED_BLENDER_MAJOR = (4, 5)  # 4.x or 5.x accepted; station targets 5.2 LTS
def declared_mcp_pins():
    """Read this checkout's defaults, not a claim about installed/latest versions."""
    manifest = Path(__file__).resolve().parents[1] / "manifests/mcp.json"
    try:
        data = json.loads(manifest.read_text(encoding="utf-8-sig"))
        servers = data["servers"]
        return {name: value.get("package", "undeclared") for name, value in servers.items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


# ---------------------------------------------------------------- results --

_results = []


def emit(status, name, detail=""):
    _results.append({"status": status, "name": name, "detail": detail})


def render(as_json):
    if as_json:
        print(json.dumps({"scope": "environment_inventory_not_live_editor_or_avatar_acceptance", "results": _results, "summary": _summary()}, indent=2, ensure_ascii=False))
        return
    for r in _results:
        line = "[{status}] {name}".format(**r)
        if r["detail"]:
            line += " -- " + r["detail"]
        print(line)
    s = _summary()
    print("SUMMARY: {PASS} PASS, {WARN} WARN, {FAIL} FAIL, {SKIP} SKIP, {INFO} INFO".format(**s))


def _summary():
    s = {"PASS": 0, "WARN": 0, "FAIL": 0, "SKIP": 0, "INFO": 0}
    for r in _results:
        s[r["status"]] = s.get(r["status"], 0) + 1
    return s


def _run(cmd, timeout=15):
    try:
        out = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout,
            errors="replace",
        )
        return out.returncode, (out.stdout or "") + (out.stderr or "")
    except (OSError, subprocess.TimeoutExpired):
        return None, ""


# -------------------------------------------------------------- detection --

def _walk_find(base, target, max_depth=7, limit=25):
    """Bounded recursive search for files named `target` under `base`."""
    hits = []
    base = os.path.normpath(base)
    for root, dirs, files in os.walk(base):
        depth = root[len(base):].count(os.sep)
        if depth >= max_depth:
            dirs[:] = []
        for f in files:
            if f.lower() == target.lower():
                hits.append(os.path.join(root, f))
                if len(hits) >= limit:
                    return hits
    return hits


def _named_roots(keyword):
    """Drive-relative directories whose name contains `keyword` (Windows)."""
    roots = set()
    for drive in "CDEFGH":
        for parent in (
            drive + ":/",
            drive + ":/Program Files/",
            drive + ":/Program Files (x86)/",
            drive + ":/Software/",
            drive + ":/Tools/",
        ):
            if not os.path.isdir(parent):
                continue
            try:
                names = os.listdir(parent)
            except OSError:
                continue
            for name in names:
                full = os.path.join(parent, name)
                if keyword in name.lower() and os.path.isdir(full):
                    roots.add(full)
    return sorted(roots)


def detect_unity():
    """Return list of dicts {version, path, source} for Unity editors found."""
    found = {}
    bases = set()

    # 1) Unity Hub config files (APPDATA/UnityHub).
    if IS_WIN:
        hub = os.path.join(os.environ.get("APPDATA", ""), "UnityHub")
        for cfg in ("secondaryInstallPath.json",):
            try:
                with open(os.path.join(hub, cfg), "r", encoding="utf-8") as fh:
                    val = json.load(fh)
                if isinstance(val, str) and os.path.isdir(val):
                    bases.add(val)
            except (OSError, ValueError):
                pass
        for cfg in ("editors.json", "editors-v2.json"):
            try:
                with open(os.path.join(hub, cfg), "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                items = data.get("data", data) if isinstance(data, dict) else data
                if isinstance(items, dict):
                    items = items.values()
                for it in items or []:
                    if isinstance(it, dict):
                        p = it.get("path") or it.get("location") or ""
                    else:
                        p = str(it)
                    if p and os.path.isdir(os.path.dirname(p) if p.lower().endswith(".exe") else p):
                        bases.add(os.path.dirname(p) if p.lower().endswith(".exe") else p)
            except (OSError, ValueError):
                pass

    env_p = os.environ.get("VRC_UNITY_EDITOR") or os.environ.get("UNITY_EDITOR_PATH")
    if env_p and os.path.isfile(env_p):
        found[env_p] = "env"

    # 2) Unity-named directory roots (covers nested "Unity Hub/Unity/Hub/Editor").
    if IS_WIN:
        for root in _named_roots("unity"):
            bases.add(root)
    elif IS_MAC:
        bases.add("/Applications/Unity/Hub/Editor")
        bases.add(os.path.expanduser("~/Applications/Unity/Hub/Editor"))
    else:
        bases.add(os.path.expanduser("~/Unity/Hub/Editor"))
        bases.add(os.path.expanduser("~/UnityHub"))
        bases.add("/opt/unity")

    exe_name = "Unity.exe" if IS_WIN else "Unity"
    for base in sorted(bases):
        if not os.path.isdir(base):
            continue
        if IS_MAC:
            for hit in _walk_find(base, exe_name, max_depth=5):
                if ".app/Contents/MacOS" in hit.replace("\\", "/"):
                    found[hit] = "scan"
        else:
            for hit in _walk_find(base, exe_name, max_depth=6):
                parts = hit.replace("\\", "/").split("/")
                if "Editor" in parts:  # .../<ver>/Editor/Unity.exe
                    found[hit] = "scan"

    editors = []
    for path, src in sorted(found.items()):
        m = re.search(r"(20\d\d\.\d+\.\d+[a-z]+\d+)", path)
        editors.append({"version": m.group(1) if m else "unknown",
                        "path": path, "source": src})
    return editors


def detect_blender():
    """Return list of dicts {version, path, source} for Blender installs."""
    found = {}
    which = shutil.which("blender")
    if which:
        found[os.path.normpath(which)] = "PATH"

    env_p = os.environ.get("VRC_BLENDER") or os.environ.get("BLENDER_PATH")
    if env_p and os.path.isfile(env_p):
        found[env_p] = "env"

    if IS_WIN:
        for root in _named_roots("blender"):
            for hit in _walk_find(root, "blender.exe", max_depth=4):
                found[hit] = "scan"
        for drive in "CDEFGH":
            for p in (
                drive + ":/SteamLibrary/steamapps/common/Blender/blender.exe",
                drive + ":/Program Files (x86)/Steam/steamapps/common/Blender/blender.exe",
            ):
                if os.path.isfile(p):
                    found[p] = "steam"
    elif IS_MAC:
        p = "/Applications/Blender.app/Contents/MacOS/Blender"
        if os.path.isfile(p):
            found[p] = "scan"
    else:
        for p in ("/usr/bin/blender", "/usr/local/bin/blender", "/snap/bin/blender"):
            if os.path.isfile(p):
                found[p] = "system"

    installs = []
    for path, src in sorted(found.items()):
        version = "unknown"
        rc, out = _run([path, "--version"], timeout=20)
        m = re.search(r"Blender\s+(\d+\.\d+(?:\.\d+)?)", out or "")
        if m:
            version = m.group(1)
        installs.append({"version": version, "path": path, "source": src})
    return installs


# --------------------------------------------------------------- checks ----

def check_python():
    v = sys.version_info
    detail = "Python {}.{}.{} at {}".format(v.major, v.minor, v.micro, sys.executable)
    if (v.major, v.minor) >= MIN_PYTHON:
        emit("PASS", "python", detail)
    else:
        emit("FAIL", "python", detail + " (need >= {}.{})".format(*MIN_PYTHON))
    if v >= (3, 14):
        emit("INFO", "python.note",
             "host is 3.14+; the blender-mcp pin runs under `uvx --python 3.11`, not the host interpreter")


def check_git():
    git = shutil.which("git")
    if not git:
        emit("FAIL", "git", "not on PATH")
        return
    rc, out = _run([git, "--version"])
    emit("PASS" if rc == 0 else "FAIL", "git", (out or "").strip().splitlines()[0] if out else git)


def check_uvx():
    uvx = shutil.which("uvx")
    if uvx:
        emit("PASS", "uvx", uvx + " (needed for `uvx --python 3.11 blender-mcp==<pin>`)")
    else:
        emit("WARN", "uvx", "not found; Blender MCP pin `blender-mcp` installs via uv/uvx")


def check_unity():
    editors = detect_unity()
    if not editors:
        emit("WARN", "unity", "no Unity Editor found; docs/skills continue, live DCC stays off")
        return
    vers = [e["version"] for e in editors]
    emit("PASS", "unity", "; ".join(v + " @ " + e["path"] for v, e in zip(vers, editors)))
    if not any(v.startswith(EXPECTED_UNITY) for v in vers):
        emit("WARN", "unity.target",
             "no {} LTS editor found; avatar pipeline targets {} (Unity 6 MCP stays off)".format(
                 EXPECTED_UNITY, EXPECTED_UNITY))


def check_blender():
    installs = detect_blender()
    if not installs:
        emit("WARN", "blender", "no Blender found; docs/skills continue, live DCC stays off")
        return
    emit("PASS", "blender",
         "; ".join(i["version"] + " @ " + i["path"] for i in installs))


def check_mcp():
    for k, pin in declared_mcp_pins().items():
        emit("INFO", "mcp.declared_default." + k, str(pin) + " (not detected or latest; preserve compatible installed versions)")
    if IS_WIN:
        unitymcp = os.path.join(os.environ.get("APPDATA", ""), "UnityMCP")
        if os.path.isdir(unitymcp):
            emit("INFO", "mcp.unitymcp", unitymcp + " exists (filesystem footprint only; no handshake was run)")
        else:
            emit("WARN", "mcp.unitymcp", "no %APPDATA%\\UnityMCP; install CoplayDev UPM in the open avatar project")


# -------------------------------------------------------- privacy sanitize --

BANNED_EXT = {
    ".fbx": "mesh asset (paid/base-model redistribution risk)",
    ".obj": "mesh asset (paid/base-model redistribution risk)",
    ".vrm": "VRM avatar bundle",
    ".pmx": "MMD model asset",
    ".pmd": "MMD model asset",
    ".gltf": "mesh asset",
    ".glb": "mesh asset",
    ".unitypackage": "Unity package (paid asset redistribution)",
    ".psd": "Photoshop source (paid asset)",
    ".psb": "Photoshop source (paid asset)",
    ".blend": "Blender source scene",
    ".blend1": "Blender backup file",
    ".exr": "HDR image (review: often paid/author texture)",
}
REVIEW_EXT = {
    ".unity": "Unity scene file - personal scenes stay out of public git",
}
BANNED_NAME_RE = re.compile(
    r"(cookie|credential|secret|passwd|password|token|api[_-]?key|blueprint|avtr_"
    r"|id_rsa|id_ed25519|\.env($|\.)|\.pem$|\.key$|owner\.md$|local\.json$)",
    re.IGNORECASE,
)
BANNED_DIR_RE = re.compile(
    r"(^|/|\\)(cookies?|secrets?|credentials?|\.ssh|booth|gumroad|patreon)(/|\\|$)",
    re.IGNORECASE,
)
CONTENT_SECRET_RE = re.compile(
    r"(?:BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{30,}"
    r"|AKIA[0-9A-Z]{16}|xox[baprs]-[0-9A-Za-z-]{16,}"
    r"|(?m:^set-cookie\s*:\s*[^\s<]+))"
)




BANNED_EXT.update({ext: 'binary/archive payload' for ext in
                   ('.exe','.dll','.zip','.7z','.pyc','.pyd','.tar','.gz')})
BANNED_NAME_RE = re.compile(
    r'(?:^owner\.md$|^local\.json$|^\.mcp\.json$|^\.env(?:\.|$)'
    r'|^id_(?:rsa|ed25519)(?:\.|$)|\.(?:pem|key)$'
    r'|^(?:secrets?|credentials?|tokens|passwords?)(?:[_.-]|$))', re.I)
PRIVATE_ID_RE = re.compile(r'\bavtr_[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b',re.I)
HOME_PATH_RE = re.compile(
    r'(?:[A-Za-z]:[\\/]+Users[\\/]+|/(?:home|Users)/)'
    r'([A-Za-z0-9_.-]+)[\\/]', re.I)
SYNTHETIC_USERS = {'example','user','username','your_name','yourname','test','fixture'}
MAX_BLOB = 16*1024*1024


def _git(repo, *args):
    try:
        p = subprocess.run(['git','-C',str(repo),*args],capture_output=True,
                           timeout=30,encoding='utf-8',errors='strict')
        return p.returncode, p.stdout if p.returncode == 0 else p.stderr
    except (OSError,subprocess.TimeoutExpired,UnicodeError):
        return None,''


def _private_path(rel):
    parts=rel.replace('\\','/').lower().split('/')
    if parts[0] in {'receipts','reports','projects','archive','inbox','vendors'}:
        return True
    if parts[0]=='notes' and '/'.join(parts)!='notes/index.md': return True
    if parts[0]=='maps' and len(parts)>2 and parts[1] not in {'templates','library'}:
        return True
    if '/'.join(parts) in {'.cursor/mcp.json','mcp/local.mcp.json'}: return True
    if parts[0]=='maps' and len(parts)>2 and parts[1]=='library' and parts[2] in {'catalog.json','notes.json','library.md','seed.json'}:
        return True
    return False


def _blob(repo, oid):
    rc,size = _git(repo,'cat-file','-s',oid)
    if rc != 0 or not size.strip().isdigit() or int(size)>MAX_BLOB:
        raise ValueError('unreadable/oversized Git blob')
    try:
        p=subprocess.run(['git','-C',str(repo),'cat-file','blob',oid],capture_output=True,timeout=30)
    except (OSError,subprocess.TimeoutExpired) as exc:
        raise ValueError('cannot read Git blob') from exc
    if p.returncode or len(p.stdout)>MAX_BLOB: raise ValueError('cannot inspect complete Git blob')
    return p.stdout


def _revision(repo, value):
    if not isinstance(value,str) or not value or value.startswith('-'):
        raise ValueError('invalid revision')
    rc,sha=_git(repo,'rev-parse','--verify',value+'^{commit}')
    if rc != 0 or not re.fullmatch(r'[0-9a-f]{40,64}',sha.strip()):
        raise ValueError('revision does not resolve to a commit')
    return sha.strip()


def privacy_sanitize(repo, include_untracked=False, deep=True, treeish=None, base_ref=None):
    """Inspect actual staged/tree/range bytes. An empty index is not a history audit.

    Path/content checks are heuristic, not licensing or complete privacy proof.
    --deep is retained for compatibility; all text is scanned by default.
    """
    rc,out=_git(repo,'rev-parse','--is-inside-work-tree')
    if rc != 0 or out.strip()!='true':
        emit('FAIL','privacy','Cannot establish a Git worktree.'); return 1
    if (treeish is not None and base_ref is not None) or (include_untracked and (treeish is not None or base_ref is not None)):
        emit('FAIL','privacy','Select one scope: staged/untracked, committed tree, or commit range.'); return 1
    entries=[]; scope='staged'
    try:
        if treeish is not None or base_ref is not None:
            if base_ref is not None:
                base,tip=_revision(repo,base_ref),_revision(repo,'HEAD')
                rc,_=_git(repo,'merge-base','--is-ancestor',base,tip)
                if rc != 0: raise ValueError('base must be an ancestor of HEAD')
                rc,out=_git(repo,'rev-list','--reverse',base+'..'+tip)
                if rc != 0: raise ValueError('cannot enumerate commit range')
                commits=out.splitlines();scope='commit_range'
                if len(commits)>500: raise ValueError('range exceeds 500-commit bound')
            else: commits=[_revision(repo,treeish)];scope='committed_tree'
            seen=set()
            for commit in commits:
                rc,out=_git(repo,'ls-tree','-r','-z','--full-tree',commit)
                if rc != 0: raise ValueError('cannot enumerate committed tree')
                for record in out.split('\0'):
                    if not record: continue
                    meta,rel=record.split('\t',1);mode,kind,oid=meta.split()
                    key=(rel,oid)
                    if key not in seen:
                        entries.append((rel,mode,oid));seen.add(key)
        else:
            rc,out=_git(repo,'diff','--cached','--name-only','--diff-filter=ACMRT','-z')
            if rc != 0: raise ValueError('cannot enumerate staged changes')
            names=[p for p in out.split('\0') if p]
            rc,out=_git(repo,'ls-files','--stage','-z')
            if rc != 0: raise ValueError('cannot read index entries')
            index={}
            for record in out.split('\0'):
                if not record: continue
                meta,rel=record.split('\t',1);mode,oid,stage=meta.split()
                if stage!='0': raise ValueError('unmerged index entry')
                index[rel]=(mode,oid)
            for rel in names:
                if rel not in index: raise ValueError('staged path missing from index')
                entries.append((rel,*index[rel]))
            if include_untracked:
                rc,out=_git(repo,'ls-files','--others','--exclude-standard','-z')
                if rc != 0: raise ValueError('cannot enumerate untracked files')
                entries.extend((rel,'untracked',None) for rel in out.split('\0') if rel and rel not in names)
    except (ValueError,TypeError) as exc:
        emit('FAIL','privacy',str(exc));return 1
    if not entries:
        emit('SKIP','privacy',f'No entries in {scope} scope; not a whole-history safety claim.');return 0
    if len(entries)>10000:
        emit('FAIL','privacy','More than 10000 entries; split the review scope.');return 1
    violations=0;total=0;root=Path(repo).resolve()
    for rel,mode,oid in entries:
        reasons=[];base=rel.replace('\\','/').rsplit('/',1)[-1];ext=Path(base).suffix.lower()
        if ext in BANNED_EXT or ext in REVIEW_EXT: reasons.append('model/scene/binary/archive payload')
        if _private_path(rel) or BANNED_NAME_RE.search(base) or BANNED_DIR_RE.search(rel):
            reasons.append('private overlay or credential/paid-asset path')
        if mode not in {'100644','100755','untracked'}:
            reasons.append('unsupported link/submodule/index mode')
        else:
            try:
                if oid is not None: payload=_blob(repo,oid)
                else:
                    f=root/rel
                    if f.is_symlink() or not f.resolve().is_relative_to(root) or f.stat().st_size>MAX_BLOB:
                        raise ValueError('unsafe or oversized untracked file')
                    payload=f.read_bytes()
                total+=len(payload)
                if total>64*1024*1024: raise ValueError('aggregate inspection limit exceeded')
                if b'\0' in payload: raise ValueError('binary text cannot be verified')
                text=payload.decode('utf-8-sig')
                if CONTENT_SECRET_RE.search(text): reasons.append('possible secret (value redacted)')
                if PRIVATE_ID_RE.search(text): reasons.append('private Avatar identifier (value redacted)')
                if any(m.group(1).lower() not in SYNTHETIC_USERS for m in HOME_PATH_RE.finditer(text)):
                    reasons.append('personal home path (value redacted)')
            except (OSError,UnicodeError,ValueError):
                reasons.append('content could not be fully inspected')
        if reasons:
            violations+=1;emit('FAIL','privacy.file',rel+' -- '+'; '.join(reasons))
        if total>64*1024*1024: break
    emit('FAIL' if violations else 'PASS','privacy',f'{len(entries)} entries in {scope}; {violations} flagged. Heuristic only; manual rights/privacy review remains required.')
    return violations


# ------------------------------------------------------------------ main ---

def main(argv=None):
    _results.clear()
    ap = argparse.ArgumentParser(
        prog="vrc_agent_bootstrap.py",
        description="Agent-first preflight & privacy-sanitize verifier for the VRC avatar engineering kit.")
    ap.add_argument("--check", action="store_true", help="run full preflight (python/git/tools/privacy)")
    ap.add_argument("--detect-unity", action="store_true", help="detect installed Unity editors")
    ap.add_argument("--detect-blender", action="store_true", help="detect installed Blender")
    ap.add_argument("--detect-mcp", action="store_true", help="report MCP pins and local footprints")
    ap.add_argument("--verify-privacy-sanitize", action="store_true",
                    help="fail if staged files contain paid assets / personal / secrets")
    ap.add_argument("--repo", default=".", help="git repo for the privacy scan (default: cwd)")
    ap.add_argument("--untracked", action="store_true", help="also audit untracked files")
    ap.add_argument("--deep", action="store_true", help="compatibility flag; content inspection is always enabled")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument('--treeish', help='Audit all blobs in one committed revision')
    ap.add_argument('--base-ref', help='Audit every new commit tree from an ancestor through HEAD, including transient deleted files')
    args = ap.parse_args(argv)

    any_action = any([args.check, args.detect_unity, args.detect_blender,
                      args.detect_mcp, args.verify_privacy_sanitize])
    if not any_action:
        ap.print_help()
        return 1

    hard_fail = 0
    if args.check:
        check_python()
        check_git()
        check_uvx()
        check_unity()
        check_blender()
        check_mcp()
        violations = privacy_sanitize(os.path.abspath(args.repo),
                                      include_untracked=args.untracked, deep=args.deep, treeish=args.treeish, base_ref=args.base_ref)
        hard_fail += violations
    else:
        if args.detect_unity:
            editors = detect_unity()
            if editors:
                emit("PASS", "unity",
                     "; ".join(e["version"] + " @ " + e["path"] for e in editors))
            else:
                emit("WARN", "unity", "no Unity Editor detected")
        if args.detect_blender:
            installs = detect_blender()
            if installs:
                emit("PASS", "blender",
                     "; ".join(i["version"] + " @ " + i["path"] for i in installs))
            else:
                emit("WARN", "blender", "no Blender detected")
        if args.detect_mcp:
            check_mcp()
        if args.verify_privacy_sanitize:
            hard_fail += privacy_sanitize(os.path.abspath(args.repo),
                                          include_untracked=args.untracked, deep=args.deep, treeish=args.treeish, base_ref=args.base_ref)

    render(args.json)

    if args.verify_privacy_sanitize or args.check:
        if hard_fail:
            return 3
    if any(r["status"] == "FAIL" for r in _results):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
