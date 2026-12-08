"""Strict read-only routing preflight for the station's CoplayDev HTTP client.

This verifies a provider-reported instance, project path and scene. It is not
a security sandbox, an Avatar GlobalObjectId check, or a build receipt.
"""
from __future__ import annotations

import json
import ntpath
import posixpath
import re
from urllib.parse import urlsplit

INSTANCES = "mcpforunity://instances"
PROJECT = "mcpforunity://project/info"
EDITOR = "mcpforunity://editor/state"


def local_url(url: str) -> str:
    p = urlsplit(url)
    if (p.scheme != "http" or p.hostname not in {"127.0.0.1", "::1"}
            or p.username is not None or p.password is not None
            or p.path != "/mcp" or p.query or p.fragment
            or p.port is None):
        raise RuntimeError("MCP requires an explicit loopback HTTP /mcp endpoint")
    return url


def project_key(value: str) -> tuple[str, str]:
    if not isinstance(value, str) or not value.strip():
        raise RuntimeError("MCP_PROJECT_PATH_MISSING")
    value = value.strip()
    if ntpath.splitdrive(value)[0] and ntpath.isabs(value):
        return "windows", ntpath.normcase(ntpath.normpath(value))
    if posixpath.isabs(value):
        return "posix", posixpath.normpath(value)
    raise RuntimeError("MCP_PROJECT_PATH_NOT_ABSOLUTE")


def scene_key(value: str) -> str:
    if not isinstance(value, str):
        raise RuntimeError("MCP_SCENE_PATH_MISSING")
    value = value.replace("\\", "/")
    parts = value.split("/")
    if (len(parts) < 2 or parts[0] != "Assets"
            or any(x in {"", ".", ".."} for x in parts)
            or not value.endswith(".unity")):
        raise RuntimeError("MCP_SCENE_PATH_INVALID")
    return value


def _result(msg: dict) -> dict:
    if not isinstance(msg, dict) or msg.get("error") is not None:
        raise RuntimeError("MCP_RPC_ERROR")
    result = msg.get("result")
    if not isinstance(result, dict) or result.get("isError"):
        raise RuntimeError("MCP_RESULT_ERROR")
    return result


def _text_object(block: dict) -> dict:
    if not isinstance(block, dict) or not isinstance(block.get("text"), str):
        raise RuntimeError("MCP_RESPONSE_NOT_TEXT")
    try:
        obj = json.loads(block["text"])
    except ValueError as exc:
        raise RuntimeError("MCP_RESPONSE_BAD_JSON") from exc
    if not isinstance(obj, dict):
        raise RuntimeError("MCP_RESPONSE_NOT_OBJECT")
    return obj


def resource_object(msg: dict, uri: str) -> dict:
    rows = _result(msg).get("contents")
    if (not isinstance(rows, list) or len(rows) != 1
            or not isinstance(rows[0], dict) or rows[0].get("uri") != uri):
        raise RuntimeError("MCP_RESOURCE_IDENTITY_MISMATCH")
    obj = _text_object(rows[0])
    if obj.get("success") is not True:
        raise RuntimeError("MCP_RESOURCE_NOT_SUCCESS")
    return obj


def tool_object(msg: dict) -> dict:
    result = _result(msg)
    obj = result.get("structuredContent")
    if obj is None:
        rows = result.get("content")
        if not isinstance(rows, list) or len(rows) != 1:
            raise RuntimeError("MCP_TOOL_RESPONSE_AMBIGUOUS")
        obj = _text_object(rows[0])
    if not isinstance(obj, dict) or obj.get("success") is not True:
        raise RuntimeError("MCP_TOOL_NOT_SUCCESS")
    return obj


def bind_verified(post, *, sid: str, url: str, timeout: int,
                  instance: str, project_root: str, scene: str) -> dict:
    """Do all checks in the same MCP session, before the named tool call.

    HTTP discovery in CoplayDev 10.3.0 does not include projectRoot; read
    project/info after setting the session pin. No prefix/sole-instance fallback.
    """
    if not isinstance(sid, str) or not sid:
        raise RuntimeError("MCP_SESSION_REQUIRED")
    if not isinstance(instance, str) or not re.fullmatch(r"[^@\r\n]+@[0-9a-f]{16}", instance):
        raise RuntimeError("MCP_FULL_HTTP_INSTANCE_REQUIRED")
    expected_root, expected_scene = project_key(project_root), scene_key(scene)
    local_url(url)
    counter = 10

    def request(method, params):
        nonlocal counter
        counter += 1
        msg, returned_sid = post(
            {"jsonrpc": "2.0", "id": counter, "method": method, "params": params},
            sid, timeout=min(timeout, 30), url=url,
        )
        if returned_sid != sid:
            raise RuntimeError("MCP_SESSION_CHANGED")
        return msg

    rows = resource_object(request("resources/read", {"uri": INSTANCES}), INSTANCES)
    if rows.get("transport") != "http":
        raise RuntimeError("MCP_WRONG_TRANSPORT")
    instances = rows.get("instances")
    if not isinstance(instances, list):
        raise RuntimeError("MCP_INSTANCES_MALFORMED")
    hits = [x for x in instances if isinstance(x, dict) and x.get("id") == instance]
    if len(hits) != 1:
        raise RuntimeError("MCP_INSTANCE_MISSING_OR_AMBIGUOUS")
    pin = tool_object(request("tools/call", {
        "name": "set_active_instance", "arguments": {"instance": instance},
    }))
    if (pin.get("data") or {}).get("instance") != instance:
        raise RuntimeError("MCP_PIN_MISMATCH")
    project = resource_object(request("resources/read", {"uri": PROJECT}), PROJECT)
    data = project.get("data") or {}
    if project_key(data.get("projectRoot")) != expected_root:
        raise RuntimeError("MCP_PROJECT_MISMATCH")
    editor = resource_object(request("resources/read", {"uri": EDITOR}), EDITOR)
    state = editor.get("data") or {}
    if (state.get("unity") or {}).get("instance_id") != instance:
        raise RuntimeError("MCP_EDITOR_INSTANCE_MISMATCH")
    current = state.get("editor") or {}
    if scene_key((current.get("active_scene") or {}).get("path")) != expected_scene:
        raise RuntimeError("MCP_SCENE_MISMATCH")
    play = current.get("play_mode") or {}
    if play.get("is_playing") is not False or play.get("is_changing") is not False:
        raise RuntimeError("MCP_EDITOR_PLAY_MODE")
    if ((state.get("advice") or {}).get("ready_for_tools") is not True
            or (state.get("staleness") or {}).get("is_stale") is not False):
        raise RuntimeError("MCP_EDITOR_NOT_READY")
    return {"instance": instance, "project_root": data["projectRoot"],
            "scene": expected_scene, "unity_version": data.get("unityVersion"),
            "scope": "provider route preflight, not avatar or build acceptance"}


def routed_arguments(arguments: dict, instance: str, root_name: str) -> dict:
    if not isinstance(arguments, dict) or not isinstance(root_name, str) or not root_name.strip():
        raise RuntimeError("MCP_ARGUMENTS_OR_ROOT_INVALID")
    if "unity_instance" in arguments:
        raise RuntimeError("MCP_CALLER_ROUTE_OVERRIDE")
    for key in ("avatar", "root"):
        if key in arguments and arguments[key] != root_name:
            raise RuntimeError("MCP_AVATAR_POLICY_MISMATCH")
    out = dict(arguments)
    out.pop("root", None)
    out["avatar"] = root_name
    # Provider middleware removes this parameter before invoking the custom tool.
    out["unity_instance"] = instance
    return out
