"""Test receipt semantics and refusal before launching a real Editor."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_unity_runtime_fixture import MARKER, SCOPE, expected_cases, validate_receipt, run


class RuntimeReceiptTests(unittest.TestCase):
    def setUp(self):
        self.names = expected_cases()
        self.version = "2022.3.22f1"
        self.data = {"scope": SCOPE, "phase": "candidate", "unity": self.version,
                     "ok": True, "failures": 0,
                     "cases": [{"name": n, "pass": True} for n in sorted(self.names)]}

    def valid(self, data=None, rc=0):
        return validate_receipt(self.data if data is None else data, self.version, self.names, rc)

    def test_exact_cases_pass(self):
        self.assertGreaterEqual(len(self.names), 22)
        self.assertTrue(self.valid())

    def test_wrong_domain_or_version_rejected(self):
        for k, v in (("scope", "client_acceptance"), ("phase", "baseline"), ("unity", "6000.0.1f1")):
            with self.subTest(k=k):
                self.assertFalse(self.valid({**self.data, k: v}))

    def test_exit_nonzero_rejected(self):
        self.assertFalse(self.valid(rc=2))

    def test_missing_or_duplicate_cases_rejected(self):
        for cases in ([], self.data["cases"][:-1], self.data["cases"][:-1] + self.data["cases"][:1]):
            self.assertFalse(self.valid({**self.data, "cases": cases}))

    def test_false_or_numeric_pass_rejected(self):
        for value in (False, 1, "true"):
            data = copy.deepcopy(self.data)
            data["cases"][0]["pass"] = value
            self.assertFalse(self.valid(data))

    def test_false_or_numeric_summary_rejected(self):
        for key, value in (("ok", 1), ("ok", False), ("failures", False), ("failures", 1)):
            self.assertFalse(self.valid({**self.data, key: value}))

    def test_existing_assets_refused_before_launch(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p / "FixtureOnly.marker").write_text(MARKER, encoding="utf-8")
            (p / "Assets").mkdir()
            protected = p / "Assets/owner.txt"
            protected.write_bytes(b"untouched")
            editor = p / "not-launched"
            editor.write_bytes(b"not executable")
            before = sorted(x.relative_to(p) for x in p.rglob("*"))
            with self.assertRaisesRegex(ValueError, "empty Assets"):
                run(p, editor)
            self.assertEqual(protected.read_bytes(), b"untouched")
            self.assertEqual(before, sorted(x.relative_to(p) for x in p.rglob("*")))

    def test_missing_marker_refused_before_writes(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p / "Assets").mkdir()
            editor = p / "not-launched"
            editor.touch()
            with self.assertRaises(OSError):
                run(p, editor)
            self.assertEqual(list((p / "Assets").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
