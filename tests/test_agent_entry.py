"""Portable-entry smoke checks. These do not evaluate an LLM or an avatar."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class AgentEntryTests(unittest.TestCase):
    def test_entry_and_repair_reference_exist(self):
        for path in ('docs/DROP_ON_AGENT.md', 'docs/REPAIR_FIRST.md',
                     'docs/AGENT_EVOLUTION.md', 'templates/LESSON.example.json'):
            with self.subTest(path=path):
                self.assertTrue((ROOT/path).is_file(), path)

    def test_each_locale_routes_to_same_repair_reference(self):
        for locale in ('', '.zh-CN', '.ja', '.ko'):
            text = (ROOT/('AGENTS'+locale+'.md')).read_text(encoding='utf-8')
            self.assertIn('docs/REPAIR_FIRST.md', text)

    def test_real_preflight_command_is_readonly_inventory(self):
        proc = subprocess.run([sys.executable, '-B', 'scripts/vrc_agent_bootstrap.py',
                               '--detect-mcp', '--json'], cwd=ROOT,
                              capture_output=True, text=True, timeout=15)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertEqual(result['scope'], 'environment_inventory_not_live_editor_or_avatar_acceptance')
        self.assertFalse(any(row['status'] == 'FAIL' for row in result['results']))

    def test_example_lesson_is_valid_but_not_authority(self):
        proc = subprocess.run([sys.executable, '-B', 'scripts/repair_review.py', 'lesson',
                               'templates/LESSON.example.json'], cwd=ROOT,
                              capture_output=True, text=True, timeout=15)
        self.assertEqual(proc.returncode, 0, proc.stderr+proc.stdout)
        result = json.loads(proc.stdout)
        self.assertEqual(result['verdict'], 'READY_FOR_REVIEW')
        self.assertFalse(result['promotion_authorized'])

    def test_synthetic_bad_fit_is_rejected_from_documented_command(self):
        proc = subprocess.run([sys.executable, '-B', 'scripts/repair_review.py', 'fit',
                               'tests/fixtures/fit-depth-regression.json'], cwd=ROOT,
                              capture_output=True, text=True, timeout=15)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertEqual(result['verdict'], 'DO_NOT_PROMOTE')
        self.assertTrue(any(row['code']=='DEPTH_REGRESSION' for row in result['findings']))


if __name__ == '__main__':
    unittest.main()
