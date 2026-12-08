# -*- coding: utf-8 -*-
"""Names accepted by the station's optional named-tool client. No HTTP. No Unity.

This is not a global filter for native MCP, an installed provider CLI/SDK, or
project-owned Editor builders. See docs/WORLD_PRODUCTION.md for production.
Prefix is not a ship bit: this client accepts only implemented station tools.
IMPLEMENTED_WORLD stays empty until a station World adapter actually ships.
"""
from __future__ import annotations

from typing import Any

ALWAYS_DENY = frozenset(
    {
        "execute_code",
        "execute_csharp",
        "upload_vrchat_avatar",
        "upload_avatar",
    }
)
AVATAR_PREFIX = "vrc_"
WORLD_PREFIX = "world_"
# Prefix is not a ship bit. S01-c may add world_probe only after an authorized Worlds Editor.
IMPLEMENTED_WORLD = frozenset()
IMPLEMENTED_AVATAR = frozenset(['vrc_audit', 'vrc_clip_missing_paths', 'vrc_dangling_params', 'vrc_leftover_menu', 'vrc_ma_wiring', 'vrc_ot_inventory', 'vrc_pose_bounds', 'vrc_prefab_identity'])


def _names(policy: dict | None, key: str) -> list[str]:
    raw = (policy or {}).get(key)
    if raw is None:
        return []
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    for item in raw:
        if isinstance(item, str) and item.strip():
            out.append(item.strip())
    return out


def _norm(name: str) -> str:
    return (name or "").strip().replace("-", "_").casefold()


def deny_reason(name: str, domain: str = "avatar") -> str | None:
    """Always-deny / upload-publish / wrong-domain prefix. None if not in that set."""
    n = (name or "").strip()
    if not n:
        return "empty tool name"
    low = n.casefold()
    norm = _norm(n)
    if low in {x.casefold() for x in ALWAYS_DENY}:
        return "denied %s (human SDK / upload APIs / execute_code)" % n
    if "execute_code" in norm or "execute_csharp" in norm:
        return "denied %s (human SDK / upload APIs / execute_code)" % n
    if "build_and_publish" in norm:
        return "denied %s (human SDK / upload APIs / execute_code)" % n
    parts = [p for p in norm.split("_") if p]
    if "upload" in parts or "publish" in parts:
        return "denied %s (human SDK / upload APIs / execute_code)" % n
    if domain == "avatar" and low.startswith(WORLD_PREFIX):
        return "cross-domain world_* on an avatar job"
    if domain == "world" and low.startswith(AVATAR_PREFIX):
        return "cross-domain vrc_* on a world job"
    return None


def check_tool(
    name: str,
    policy: dict[str, Any] | None = None,
    *,
    domain: str = "avatar",
) -> tuple[bool, str]:
    """Return (allowed, reason). Avatar: named vrc_*. World: implemented world_* only."""
    n = (name or "").strip()
    if not n:
        return False, "empty tool name"
    d = (domain or "avatar").strip().lower()
    denied = deny_reason(n, d)
    if denied:
        return False, denied
    if d not in {"avatar", "world"}:
        return False, "unknown product domain"
    if policy is not None and not isinstance(policy, dict):
        return False, "invalid POLICY"
    for key in ("disable_mcp_tools", "allow_mcp_tools"):
        raw = (policy or {}).get(key)
        if raw is not None and (
            not isinstance(raw, list)
            or any(not isinstance(v, str) or not v.strip() for v in raw)
        ):
            return False, "invalid POLICY " + key
    disabled = {_norm(x) for x in _names(policy, "disable_mcp_tools")}
    if _norm(n) in disabled:
        return False, "POLICY disable_mcp_tools %r" % n
    shipped = IMPLEMENTED_WORLD if d == "world" else IMPLEMENTED_AVATAR
    prefix = WORLD_PREFIX if d == "world" else AVATAR_PREFIX
    if n not in shipped:
        return False, prefix + " tool not implemented in station registry"
    allow = _names(policy, "allow_mcp_tools")
    if allow:
        if any(x not in shipped for x in allow):
            return False, "POLICY allow_mcp_tools contains unimplemented tool"
        if n not in allow:
            return False, "not on POLICY allow_mcp_tools"
    return True, "implemented station tool"
