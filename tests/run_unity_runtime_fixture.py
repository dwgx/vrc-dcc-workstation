#!/usr/bin/env python3
"""Run the synthetic DCC fixture in an explicitly empty, disposable Unity project.

No package installation, Unity GUI, MCP server startup, SDK upload or production
asset copying. A local Editor and already prepared, legitimate dependencies are
required. A generated scene and all logs remain in the disposable project.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from install_dcc_tools import safe_path

FIXTURE = ROOT / "tests/fixtures/UnityDccRuntimeFixture.cs"
MARKER = "synthetic fixture; no production assets"
SCOPE = "real_editor_named_handlers_and_generated_synthetic_wardrobe_not_mcp_transport_or_client"


def expected_cases():
    names = re.findall(r'Check\("([^"\n]+)"\s*,', FIXTURE.read_text(encoding="utf-8-sig"))
    if not names or len(names) != len(set(names)):
        raise ValueError("Fixture case list missing or ambiguous")
    return set(names)


def validate_receipt(data, version, expected, exit_code):
    if not isinstance(data, dict) or data.get("scope") != SCOPE or data.get("phase") != "candidate":
        return False
    if exit_code != 0 or data.get("ok") is not True or type(data.get("failures")) is not int or data["failures"] != 0:
        return False
    if data.get("unity") != version or not isinstance(data.get("cases"), list):
        return False
    cases = data["cases"]
    if any(not isinstance(c, dict) or type(c.get("name")) is not str or c.get("pass") is not True for c in cases):
        return False
    return len(cases) == len(expected) and {c["name"] for c in cases} == expected


def package_fingerprints(package):
    files = [package / "package.json", *sorted((package / "Editor").rglob("*.cs")),
             *sorted((package / "Editor").rglob("*.asmdef"))]
    return {p.relative_to(package).as_posix(): hashlib.sha256(safe_path(p).read_bytes()).hexdigest()
            for p in files}


def run(project, editor):
    project, editor = safe_path(project), safe_path(editor)
    if not editor.is_file() or not project.is_dir():
        raise ValueError("Select an installed Editor and existing disposable project")
    if (project / "Library").exists() or (project / "Temp").exists():
        raise ValueError("Use a fresh disposable project; do not reuse an imported project")
    if safe_path(project / "FixtureOnly.marker").read_text(encoding="utf-8").strip() != MARKER:
        raise ValueError("Explicit fixture-only marker required")
    assets = safe_path(project / "Assets")
    if not assets.is_dir() or any(assets.iterdir()):
        raise ValueError("Fixture requires empty Assets, never a production Avatar project")
    version_file = safe_path(project / "ProjectSettings/ProjectVersion.txt")
    versions = re.findall(r"(?m)^m_EditorVersion:\s*(\S+)", version_file.read_text(encoding="utf-8-sig"))
    if len(versions) != 1 or not versions[0].startswith("2022.3."):
        raise ValueError("Select the supported Unity 2022.3 fixture project version")
    actual = safe_path(project / "Packages/com.vrc-dcc.tools")
    wanted = package_fingerprints(ROOT / "unity/vrc-dcc-tools")
    if package_fingerprints(actual) != wanted:
        raise ValueError("Embed exactly the checkout's DCC package source in the fixture")
    receipt = project / "fixture-candidate.json"
    log = project / "fixture-unity.log"
    if receipt.exists() or log.exists():
        raise ValueError("Existing fixture evidence must be preserved; use a new project")
    # No writes until the selected fixture and source preconditions pass.
    (assets / "Editor").mkdir()
    (assets / "VrcDcc").mkdir()
    shutil.copyfile(FIXTURE, assets / "Editor/UnityDccRuntimeFixture.cs")
    env = os.environ.copy()
    env.pop("UNITY_MCP_ALLOW_BATCH", None)
    env["VRC_DCC_FIXTURE_PROJECT"] = str(project)
    env["VRC_DCC_FIXTURE_PHASE"] = "candidate"
    cmd = [str(editor), "-batchmode", "-nographics", "-quit", "-projectPath", str(project),
           "-executeMethod", "UnityDccRuntimeFixture.Run", "-logFile", str(log)]
    try:
        rc = subprocess.run(cmd, cwd=project, env=env, timeout=300).returncode
    except subprocess.TimeoutExpired:
        rc = 124
    data = json.loads(receipt.read_text(encoding="utf-8-sig")) if receipt.is_file() else None
    ok = validate_receipt(data, versions[0], expected_cases(), rc)
    ok = ok and package_fingerprints(actual) == wanted
    return {"ok": ok, "scope": SCOPE, "exit_code": rc, "receipt": str(receipt),
            "log": str(log), "source_sha256": wanted, "case_count": len(expected_cases()),
            "avatar_accepted": False, "promotion_authorized": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project", type=Path, required=True)
    p.add_argument("--editor", type=Path, required=True)
    args = p.parse_args()
    try:
        result = run(args.project, args.editor)
    except (OSError, ValueError, RuntimeError, TypeError) as exc:
        result = {"ok": False, "error": str(exc), "avatar_accepted": False, "promotion_authorized": False}
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
