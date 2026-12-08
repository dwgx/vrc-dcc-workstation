# -*- coding: utf-8 -*-
"""Streamable HTTP client for CoplayDev Unity MCP at http://127.0.0.1:8080/mcp.

Named vrc_* only. Does not write the avatar Unity project tree from a station cwd.

Owner may have Unity MCP off or another product on 8080 — do not Start
CoplayDev from a station window to "fix" a missing catalog.

JSON-RPC errors and MCP result isError are nonzero. Progress notifications
are ignored until the matching request id arrives.

Examples:
  python maps/unity_mcp_call.py list
  python maps/unity_mcp_call.py vrc_audit args.json --avatar <id> --instance Name@hash16\n      --project-root <absolute path> --scene Assets/<scene>.unity
      (set VRC_DCC_JOB_HOLDER, then python maps/gate.py <id> begin <review-id>)
"""
from __future__ import annotations

import json
import copy
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from allowlist import check_tool
from gate import load_job
from lease import require_http, resolve_holder
from policy import validate_policy
from mcp_route import bind_verified, local_url, routed_arguments, tool_object

URL_DEFAULT = "http://127.0.0.1:8080/mcp"


def mcp_url() -> str:
    return (os.environ.get("VRC_DCC_MCP_URL") or URL_DEFAULT).rstrip("/")


def _iter_json_messages(raw: bytes) -> list[dict]:
    text = raw.decode("utf-8", "replace")
    found: list[dict] = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("data:"):
            line = line[5:].strip()
        if not line or not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            found.append(obj)
    if not found and text.strip().startswith("{"):
        obj = json.loads(text)
        if isinstance(obj, dict):
            found.append(obj)
    return found


def _ids_equal(left: object, right: object) -> bool:
    if left is None or right is None:
        return False
    return str(left) == str(right)


def _message_for_id(messages: list[dict], req_id: int | str) -> dict:
    wanted = req_id
    matched = [m for m in messages if "id" in m and _ids_equal(m.get("id"), wanted)]
    if matched:
        return matched[-1]
    # Notifications have method and no id — not a result.
    notify = [m for m in messages if m.get("method") and "id" not in m]
    if notify and not matched:
        raise RuntimeError("notify-before-result: no JSON-RPC result for id %r" % wanted)
    if not messages:
        raise RuntimeError("no json in response")
    raise RuntimeError("no JSON-RPC result for id %r in %s" % (wanted, json.dumps(messages)[:400]))


def _unwrap(msg: dict) -> dict:
    if "error" in msg and msg.get("error") is not None:
        err = msg["error"]
        raise RuntimeError("jsonrpc error: " + json.dumps(err, ensure_ascii=False)[:800])
    result = msg.get("result")
    if isinstance(result, dict) and result.get("isError"):
        raise RuntimeError("tool isError: " + json.dumps(result, ensure_ascii=False)[:800])
    if result is None and "result" not in msg:
        raise RuntimeError("missing result: " + json.dumps(msg, ensure_ascii=False)[:400])
    return msg


def _post(payload: dict, session: str | None, timeout: int = 180, url: str | None = None) -> tuple[dict, str | None]:
    target = local_url(url or mcp_url())
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(target, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json, text/event-stream")
    if session:
        # Keep the CoplayDev session pin. MCP 2026-07-28 dropped protocol
        # sessions; do not delete this header to chase that spec.
        req.add_header("Mcp-Session-Id", session)
    req_id = payload.get("id")
    try:
        # No external proxy or redirect for the station's loopback-only client.
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                raise RuntimeError("MCP_HTTP_REDIRECT_REFUSED")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect)
        with opener.open(req, timeout=timeout) as resp:
            sid = resp.headers.get("mcp-session-id") or session
            data = resp.read()
            if not data:
                if payload.get("method", "").startswith("notifications/"):
                    return {}, sid
                raise RuntimeError("empty MCP body")
            messages = _iter_json_messages(data)
            if req_id is None:
                return (messages[-1] if messages else {}), sid
            return _unwrap(_message_for_id(messages, req_id)), sid
    except urllib.error.HTTPError as e:
        err = e.read()
        raise RuntimeError("HTTP %s %s" % (e.code, err[:1500].decode("utf-8", "replace"))) from e


def _session(timeout: int = 30, url: str | None = None) -> tuple[dict, str | None]:
    init_msg, sid = _post(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "vrc-dcc-unity-http", "version": "1.2"},
            },
        },
        None,
        timeout=timeout,
        url=url,
    )
    _post(
        {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
        sid,
        timeout=15,
        url=url,
    )
    return init_msg, sid


def list_tools(timeout: int = 60, url: str | None = None) -> list[str]:
    _, sid = _session(timeout=30, url=url)
    listed, _ = _post(
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        sid,
        timeout=timeout,
        url=url,
    )
    tools = listed.get("result", {}).get("tools") or []
    return [t.get("name") for t in tools if t.get("name")]


def load_policy_file(path: Path | None) -> dict | None:
    if path is None or not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else None


def call_tool(
    name: str,
    arguments: dict,
    timeout: int = 180,
    *,
    policy: dict | None = None,
    url: str | None = None,
    avatar: str | None = None,
    holder: str = "",
    skip_lease: bool = False,
    instance: str = "",
    project_root: str = "",
    scene: str = "",
) -> dict:
    ok, reason = check_tool(name, policy)
    if not ok:
        raise RuntimeError("refused %s: %s. Use named vrc_* after gate.py begin." % (name, reason))
    target_url = local_url(url or mcp_url())
    route_args = arguments
    if not skip_lease:
        who = (avatar or "").strip().lower()
        if not who:
            raise RuntimeError("tools/call needs avatar for JOB lease")
        if who in {".", ".."} or any(ch in who for ch in "/\\:"):
            raise RuntimeError("invalid avatar map id")
        initial_job = copy.deepcopy(load_job(who))
        held = require_http(initial_job, resolve_holder(holder))
        if held:
            raise RuntimeError(held)
        registered = load_policy_file(Path(__file__).resolve().parent / who / "POLICY.json")
        if registered is None or validate_policy(who, registered):
            raise RuntimeError("MCP_MAP_POLICY_REQUIRED")
        if policy is not None and policy != registered:
            raise RuntimeError("MCP_POLICY_OVERRIDE_REFUSED")
        ok, reason = check_tool(name, registered)
        if not ok:
            raise RuntimeError("refused: " + reason)
        if not instance or not project_root or not scene:
            raise RuntimeError("MCP_ROUTE_REQUIRED: pass --instance, --project-root, --scene")
        route_args = routed_arguments(arguments, instance, registered["unity_root_name"])
    # skip_lease is a fixture seam, never exposed as a CLI switch.
    _, sid = _session(timeout=min(30, timeout), url=target_url)
    if not skip_lease:
        bind_verified(_post, sid=sid, url=target_url, timeout=timeout,
                      instance=instance, project_root=project_root, scene=scene)
        # Recheck both ownership and its identity: a new lease can be valid but
        # belong to a different slice after a reset by the same holder.
        current_job = load_job(who)
        held = require_http(current_job, resolve_holder(holder))
        if held:
            raise RuntimeError(held)
        if (current_job.get('lease') != initial_job.get('lease')
                or current_job.get('open_slice') != initial_job.get('open_slice')):
            raise RuntimeError('MCP_LEASE_CHANGED')
        if load_policy_file(Path(__file__).resolve().parent / who / 'POLICY.json') != registered:
            raise RuntimeError('MCP_POLICY_CHANGED')
    result, returned_sid = _post(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": name, "arguments": route_args},
        },
        sid,
        timeout=timeout,
        url=target_url,
    )
    if not skip_lease:
        if returned_sid != sid:
            raise RuntimeError("MCP_SESSION_CHANGED")
        tool_object(result)
    return result


def _load_arguments(path: str) -> dict:
    if not path.lower().endswith(".json"):
        raise RuntimeError(
            "args must be .json (named vrc_*). Do not pass .txt as codedom execute_code."
        )
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise RuntimeError("args json must be an object")
    return data


def _take_opt(argv: list[str], flag: str) -> str:
    if flag not in argv:
        return ""
    i = argv.index(flag)
    if i + 1 >= len(argv):
        raise RuntimeError("%s needs a value" % flag)
    val = argv[i + 1]
    del argv[i : i + 2]
    return val


def main() -> int:
    if len(sys.argv) < 2:
        print(
            "usage: unity_mcp_call.py list\n"
            "       unity_mcp_call.py <vrc_tool> <args.json> --avatar <id> [--holder H] [--policy POLICY.json] --instance Name@hash16 --project-root PATH --scene Assets/SCENE.unity",
            file=sys.stderr,
        )
        return 2
    cmd = sys.argv[1]
    argv = list(sys.argv[2:])
    try:
        policy_path = _take_opt(argv, "--policy")
        avatar = _take_opt(argv, "--avatar").strip().lower()
        holder = _take_opt(argv, "--holder")
        instance = _take_opt(argv, "--instance")
        project_root = _take_opt(argv, "--project-root")
        scene = _take_opt(argv, "--scene")
    except RuntimeError as ex:
        print("error:", ex, file=sys.stderr)
        return 2
    policy = load_policy_file(Path(policy_path)) if policy_path else None
    ok, reason = check_tool(cmd, policy) if cmd != "list" else (True, "")
    if cmd != "list" and not ok:
        print("error: refused %s: %s" % (cmd, reason), file=sys.stderr)
        return 2
    if cmd == "list":
        try:
            names = list_tools()
        except Exception as ex:
            print("error:", ex, file=sys.stderr)
            return 2
        vrc = [n for n in names if n.startswith("vrc_")]
        print("count", len(names))
        print("vrc", " ".join(vrc) if vrc else "-")
        print("execute_code", "execute_code" in names)
        return 0
    if not avatar:
        print(
            "error: tools/call needs --avatar after python maps/gate.py <avatar> begin <id>",
            file=sys.stderr,
        )
        return 2
    if avatar in {".", ".."} or any(ch in avatar for ch in "/\\:"):
        print("error: invalid avatar map id", file=sys.stderr)
        return 2
    held = require_http(load_job(avatar), resolve_holder(holder))
    if held:
        print("error:", held, file=sys.stderr)
        return 2
    if not argv:
        print("usage: unity_mcp_call.py <vrc_tool> <args.json> --avatar <id>", file=sys.stderr)
        return 2
    try:
        arguments = _load_arguments(argv[0])
        out = call_tool(cmd, arguments, policy=policy, avatar=avatar, holder=holder,
                        instance=instance, project_root=project_root, scene=scene)
    except Exception as ex:
        print("error:", ex, file=sys.stderr)
        return 2
    text = json.dumps(out, ensure_ascii=False, indent=2)
    out_path = argv[0] + ".out.json"
    with open(out_path, "w", encoding="utf-8") as wf:
        wf.write(text)
        wf.write("\n")
    print("wrote", out_path, "chars", len(text))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
