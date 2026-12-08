"""Offline tests for the strict CoplayDev route. Never connects to a real Editor."""
from __future__ import annotations

import copy
import json
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "maps"))
from allowlist import check_tool
import allowlist
IMPLEMENTED_AVATAR = getattr(allowlist, "IMPLEMENTED_AVATAR", frozenset())
try:
    from mcp_route import INSTANCES, PROJECT, EDITOR, bind_verified, local_url, routed_arguments
except ImportError:
    INSTANCES, PROJECT, EDITOR = "instances", "project", "editor"
    bind_verified = local_url = routed_arguments = None
import unity_mcp_call as client

INSTANCE = "Fixture@1234567890abcdef"
FOREIGN = "Fixture@abcdef1234567890"
SID = "fixture-mcp-session"
URL = "http://127.0.0.1:8080/mcp"
PROJECT_ROOT = r"D:\Fixture"
SCENE = "Assets/fixture.unity"
POLICY = {"schema": 1, "avatar": "fixture", "unity_root_name": "FixtureRoot"}


class FakeRoute:
    def __init__(self):
        self.instances = {"success": True, "transport": "http",
                          "instances": [{"id": FOREIGN}, {"id": INSTANCE}]}
        self.pin = {"success": True, "data": {"instance": INSTANCE}}
        self.project = {"success": True, "data": {"projectRoot": "D:/Fixture", "unityVersion": "2022.3.22f1"}}
        self.editor = {"success": True, "data": {
            "unity": {"instance_id": INSTANCE},
            "editor": {"active_scene": {"path": SCENE},
                       "play_mode": {"is_playing": False, "is_changing": False}},
            "advice": {"ready_for_tools": True}, "staleness": {"is_stale": False}}}
        self.calls = []
        self.returned_sid = SID
        self.wrong_uri = False
        self.tool_calls = []

    def post(self, payload, sid, timeout=30, url=URL):
        self.calls.append((payload, sid, url))
        assert sid == SID and url == URL
        method, params = payload["method"], payload["params"]
        if method == "resources/read":
            uri = params["uri"]
            val = {INSTANCES: self.instances, PROJECT: self.project, EDITOR: self.editor}[uri]
            result = {"contents": [{"uri": PROJECT if self.wrong_uri else uri, "text": json.dumps(val)}]}
        elif params["name"] == "set_active_instance":
            assert params["arguments"] == {"instance": INSTANCE}
            result = {"structuredContent": self.pin}
        else:
            self.tool_calls.append(params)
            result = {"structuredContent": {"success": True, "data": {"test_only": True}}}
        return {"jsonrpc": "2.0", "id": payload["id"], "result": result}, self.returned_sid

    def bind(self, **overrides):
        params = dict(sid=SID, url=URL, timeout=5, instance=INSTANCE,
                      project_root=PROJECT_ROOT, scene=SCENE)
        params.update(overrides)
        return bind_verified(self.post, **params)


class RegistryTests(unittest.TestCase):
    def test_registry_matches_csharp_registrations(self):
        names = set()
        for f in (ROOT / "unity/vrc-dcc-tools/Editor").glob("*.cs"):
            names.update(re.findall(r'McpForUnityTool\("(vrc_[a-z_]+)"', f.read_text(encoding="utf-8-sig")))
        self.assertEqual(IMPLEMENTED_AVATAR, names)

    def test_prefix_is_not_permission(self):
        for name in ["vrc_unpublished_menu", "vrc_custom_shell", "manage_scene"]:
            self.assertFalse(check_tool(name)[0])
            self.assertFalse(check_tool(name, {"allow_mcp_tools": [name]})[0])

    def test_bad_policy_is_not_default(self):
        for raw in ("vrc_audit", [1], [""]):
            self.assertFalse(check_tool("vrc_audit", {"allow_mcp_tools": raw})[0])

    def test_case_normalized_disable(self):
        self.assertFalse(check_tool("vrc_audit", {"disable_mcp_tools": ["VRC-AUDIT"]})[0])


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(callable(bind_verified), "strict route is not installed")
        self.f = FakeRoute()

    def test_route_order(self):
        self.assertEqual(self.f.bind()["instance"], INSTANCE)
        self.assertEqual([x[0]["method"] for x in self.f.calls],
                         ["resources/read", "tools/call", "resources/read", "resources/read"])
        self.assertEqual({x[1] for x in self.f.calls}, {SID})

    def test_no_prefix_or_stdio_id(self):
        for value in ["Fixture", "Fixture@12345678", "1234567890abcdef"]:
            with self.assertRaisesRegex(RuntimeError, "FULL_HTTP"):
                self.f.bind(instance=value)

    def test_missing_or_duplicate(self):
        for rows in [[{"id": FOREIGN}], [{"id": INSTANCE}, {"id": INSTANCE}]]:
            self.f.instances["instances"] = rows
            with self.assertRaisesRegex(RuntimeError, "MISSING_OR_AMBIGUOUS"):
                self.f.bind()

    def test_wrong_transport(self):
        self.f.instances["transport"] = "stdio"
        with self.assertRaisesRegex(RuntimeError, "WRONG_TRANSPORT"):
            self.f.bind()

    def test_wrong_pin(self):
        self.f.pin["data"]["instance"] = FOREIGN
        with self.assertRaisesRegex(RuntimeError, "PIN_MISMATCH"):
            self.f.bind()

    def test_wrong_project(self):
        self.f.project["data"]["projectRoot"] = "D:/Other"
        with self.assertRaisesRegex(RuntimeError, "PROJECT_MISMATCH"):
            self.f.bind()

    def test_wrong_scene(self):
        self.f.editor["data"]["editor"]["active_scene"]["path"] = "Assets/other.unity"
        with self.assertRaisesRegex(RuntimeError, "SCENE_MISMATCH"):
            self.f.bind()

    def test_wrong_editor_instance(self):
        self.f.editor["data"]["unity"]["instance_id"] = FOREIGN
        with self.assertRaisesRegex(RuntimeError, "EDITOR_INSTANCE"):
            self.f.bind()

    def test_play_or_reload(self):
        for key in ("is_playing", "is_changing"):
            self.f.editor["data"]["editor"]["play_mode"][key] = True
            with self.assertRaisesRegex(RuntimeError, "PLAY_MODE"):
                self.f.bind()
            self.f.editor["data"]["editor"]["play_mode"][key] = False
        self.f.editor["data"]["advice"]["ready_for_tools"] = False
        with self.assertRaisesRegex(RuntimeError, "NOT_READY"):
            self.f.bind()

    def test_stale_state(self):
        self.f.editor["data"]["staleness"]["is_stale"] = True
        with self.assertRaisesRegex(RuntimeError, "NOT_READY"):
            self.f.bind()

    def test_resource_uri(self):
        self.f.wrong_uri = True
        with self.assertRaisesRegex(RuntimeError, "RESOURCE_IDENTITY"):
            self.f.bind()

    def test_changed_or_missing_session(self):
        self.f.returned_sid = "new"
        with self.assertRaisesRegex(RuntimeError, "SESSION_CHANGED"):
            self.f.bind()
        with self.assertRaisesRegex(RuntimeError, "SESSION_REQUIRED"):
            self.f.bind(sid="")

    def test_url_boundary(self):
        self.assertEqual(local_url(URL), URL)
        for url in ["https://example.com/mcp", "http://localhost:8080/mcp",
                    "http://0.0.0.0:8080/mcp", "http://127.0.0.1:8080/other",
                    "http://user@127.0.0.1:8080/mcp"]:
            with self.assertRaises(RuntimeError):
                local_url(url)

    def test_argument_identity(self):
        self.assertEqual(routed_arguments({"renderer": "Body"}, INSTANCE, "FixtureRoot"),
                         {"renderer": "Body", "avatar": "FixtureRoot", "unity_instance": INSTANCE})
        for args in [{"avatar": "Wrong"}, {"root": "Wrong"}, {"unity_instance": FOREIGN}]:
            with self.assertRaises(RuntimeError):
                routed_arguments(args, INSTANCE, "FixtureRoot")

    def test_client_routes_before_dispatch(self):
        with patch.object(client, "load_policy_file", return_value=POLICY), \
             patch.object(client, "load_job", return_value={}), \
             patch.object(client, "require_http", return_value=None), \
             patch.object(client, "_session", return_value=({}, SID)), \
             patch.object(client, "_post", side_effect=self.f.post):
            client.call_tool("vrc_audit", {}, avatar="fixture", holder="tester", url=URL,
                             instance=INSTANCE, project_root=PROJECT_ROOT, scene=SCENE)
        self.assertEqual(self.f.tool_calls, [{"name": "vrc_audit", "arguments":
                                              {"avatar": "FixtureRoot", "unity_instance": INSTANCE}}])

    def test_client_refuses_before_dispatch(self):
        self.f.project["data"]["projectRoot"] = "D:/Other"
        with patch.object(client, "load_policy_file", return_value=POLICY), \
             patch.object(client, "load_job", return_value={}), \
             patch.object(client, "require_http", return_value=None), \
             patch.object(client, "_session", return_value=({}, SID)), \
             patch.object(client, "_post", side_effect=self.f.post):
            with self.assertRaisesRegex(RuntimeError, "PROJECT_MISMATCH"):
                client.call_tool("vrc_audit", {}, avatar="fixture", holder="tester", url=URL,
                                 instance=INSTANCE, project_root=PROJECT_ROOT, scene=SCENE)
        self.assertEqual(self.f.tool_calls, [])

    def test_map_policy_cannot_be_overridden(self):
        with patch.object(client, "load_policy_file", return_value=POLICY), \
             patch.object(client, "load_job", return_value={}), \
             patch.object(client, "require_http", return_value=None), \
             patch.object(client, "_session") as session:
            with self.assertRaisesRegex(RuntimeError, "POLICY_OVERRIDE"):
                client.call_tool("vrc_audit", {}, avatar="fixture", holder="tester", url=URL,
                                 instance=INSTANCE, project_root=PROJECT_ROOT, scene=SCENE,
                                 policy={**POLICY, "unity_root_name": "Wrong"})
            session.assert_not_called()

    def test_lease_expires_before_dispatch(self):
        with patch.object(client, "load_policy_file", return_value=POLICY), \
             patch.object(client, "load_job", return_value={}), \
             patch.object(client, "require_http", side_effect=[None, "LEASE_EXPIRED"]), \
             patch.object(client, "_session", return_value=({}, SID)), \
             patch.object(client, "_post", side_effect=self.f.post):
            with self.assertRaisesRegex(RuntimeError, "LEASE_EXPIRED"):
                client.call_tool("vrc_audit", {}, avatar="fixture", holder="tester", url=URL,
                                 instance=INSTANCE, project_root=PROJECT_ROOT, scene=SCENE)
        self.assertEqual(self.f.tool_calls, [])



    def test_replaced_lease_refused_after_preflight(self):
        jobs=[{'lease':{'id':'old'},'open_slice':'one'}, {'lease':{'id':'new'},'open_slice':'one'}]
        with patch.object(client,'load_policy_file',return_value=POLICY), \
             patch.object(client,'load_job',side_effect=jobs), \
             patch.object(client,'require_http',return_value=None), \
             patch.object(client,'_session',return_value=({},SID)), \
             patch.object(client,'_post',side_effect=self.f.post):
            with self.assertRaisesRegex(RuntimeError,'LEASE_CHANGED'):
                client.call_tool('vrc_audit',{},avatar='fixture',holder='tester',url=URL,
                                 instance=INSTANCE,project_root=PROJECT_ROOT,scene=SCENE)
        self.assertEqual(self.f.tool_calls,[])

    def test_changed_policy_refused_after_preflight(self):
        policies=[POLICY,{**POLICY,'unity_root_name':'Changed'}]
        with patch.object(client,'load_policy_file',side_effect=policies), \
             patch.object(client,'load_job',return_value={}), \
             patch.object(client,'require_http',return_value=None), \
             patch.object(client,'_session',return_value=({},SID)), \
             patch.object(client,'_post',side_effect=self.f.post):
            with self.assertRaisesRegex(RuntimeError,'POLICY_CHANGED'):
                client.call_tool('vrc_audit',{},avatar='fixture',holder='tester',url=URL,
                                 instance=INSTANCE,project_root=PROJECT_ROOT,scene=SCENE)
        self.assertEqual(self.f.tool_calls,[])

if __name__ == "__main__":
    unittest.main(verbosity=2)
