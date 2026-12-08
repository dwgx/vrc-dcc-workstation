"""Policy shape regressions; real Unity handlers are exercised by the C# fixture."""
import sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"maps"))
from policy import validate_policy

class PolicyTests(unittest.TestCase):
    def validate(self, **extra):
        return validate_policy("fixture", {"schema":1,"avatar":"fixture","unity_root_name":"FixtureAvatar",**extra})
    def test_schema_is_integer_not_boolean_or_float(self):
        for v in (True,1.0,"1"):
            with self.subTest(v=v): self.assertTrue(self.validate(schema=v))
    def test_numeric_constraints_do_not_coerce_text_or_bool(self):
        for key in ("expected_hips_y","hips_slack"):
            for v in ("0.05",True,float("nan"),float("inf"),10**400):
                with self.subTest(key=key,v=v): self.assertTrue(self.validate(**{key:v}))
    def test_negative_world_hips_are_valid(self):
        self.assertEqual(self.validate(expected_hips_y=-2,hips_slack=0.05),[])
    def test_negative_slack_rejected(self):
        self.assertTrue(self.validate(hips_slack=-1))
    def test_require_prefab_path_is_boolean(self):
        self.assertTrue(self.validate(require_prefab_path="false"))
    def test_body_token_is_string(self):
        self.assertTrue(self.validate(body_token=123))
    def test_unimplemented_named_tool_refused_at_policy_intake(self):
        self.assertTrue(self.validate(allow_mcp_tools=["vrc_unimplemented"]))

if __name__=="__main__": unittest.main()
