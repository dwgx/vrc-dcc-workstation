"""Synthetic regression cases; no avatar assets or private measurements."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/repair_review.py'
if SCRIPT.is_file():
    spec = importlib.util.spec_from_file_location('repair_review', SCRIPT)
    review = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(review)
else:
    review = None


def fit():
    frame = dict(measured_verts=100, pen_count=4, deep_count=0, max_depth_mm=1.0)
    improved = dict(measured_verts=100, pen_count=0, deep_count=0, max_depth_mm=0.0)
    return {'params': {'max_strain_pct': 15.0}, 'body_shapes': {}, 'results': [
        {'object': 'example-stocking', 'verts': 100, 'status': 'PASS',
         'edge_strain_p95_pct': 2.0, 'edge_strain_macro_max_pct': 4.0,
         'edge_strain_raw_max_pct': 4.0,
         'before': {'rest': deepcopy(frame), 'sit': deepcopy(frame)},
         'after': {'rest': deepcopy(improved), 'sit': deepcopy(improved)}}]}


def lesson():
    return {'schema_version': 1, 'id': 'example-depth-regression',
        'status': 'candidate', 'scope': 'offline_report_semantics',
        'trigger': 'An exporter reports PASS despite a worse held-out pose.',
        'changed_behavior': 'Compare maximum depth for every matched pose.',
        'limits': 'Geometric proxy only; this does not prove visual fit.',
        'counterexample': 'Fewer intersections but greater maximum depth.',
        'regression': {'test_path': 'tests/test_repair_review.py',
                       'test_name': 'FitReviewTests.test_fewer_points_deeper_rejected',
                       'before': 'FAIL', 'after': 'PASS'},
        'evidence': {'scope': 'offline_report_semantics', 'reference': 'synthetic fixture'},
        'review': {'decision': 'approved', 'reviewer': 'example-reviewer'}}


class FitReviewTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(review, 'repair_review implementation is not installed')

    def assess(self, data):
        return review.review_fit(data)

    def codes(self, result):
        return {x['code'] for x in result['findings']}

    def test_improvement_is_measurement_only(self):
        result = self.assess(fit())
        self.assertEqual(result['verdict'], 'MEASUREMENT_REVIEW_ONLY')
        self.assertFalse(result['avatar_accepted'])
        self.assertFalse(result['promotion_authorized'])

    def test_fewer_points_deeper_rejected(self):
        data = fit(); row = data['results'][0]
        row['after']['sit'].update(pen_count=2, deep_count=1, max_depth_mm=3.0)
        result = self.assess(data)
        self.assertEqual(result['verdict'], 'DO_NOT_PROMOTE')
        self.assertIn('DEPTH_REGRESSION', self.codes(result))

    def test_deep_intersections_can_regress_independently(self):
        data = fit(); row = data['results'][0]
        row['before']['sit'].update(deep_count=0, max_depth_mm=4.0)
        row['after']['sit'].update(pen_count=2, deep_count=2, max_depth_mm=3.0)
        self.assertIn('DEEP_COUNT_REGRESSION', self.codes(self.assess(data)))

    def test_warn_strain_is_not_promotable(self):
        data = fit(); data['results'][0]['status'] = 'WARN_STRAIN'
        self.assertIn('SOLVER_WARNING', self.codes(self.assess(data)))

    def test_pass_label_does_not_override_strain(self):
        data = fit(); data['results'][0]['edge_strain_macro_max_pct'] = 120
        self.assertIn('STRAIN_EXCEEDED', self.codes(self.assess(data)))

    def test_missing_pose_rejected(self):
        data = fit(); del data['results'][0]['after']['sit']
        self.assertIn('POSE_SET_MISMATCH', self.codes(self.assess(data)))

    def test_empty_pose_sets_rejected(self):
        data = fit(); data['results'][0].update(before={}, after={})
        self.assertEqual(self.assess(data)['verdict'], 'DO_NOT_PROMOTE')

    def test_zero_coverage_rejected(self):
        data = fit(); data['results'][0]['after']['sit']['measured_verts'] = 0
        self.assertIn('INVALID_MEASUREMENT', self.codes(self.assess(data)))

    def test_changed_coverage_rejected(self):
        data = fit(); data['results'][0]['after']['sit']['measured_verts'] = 99
        self.assertIn('COVERAGE_CHANGED', self.codes(self.assess(data)))

    def test_nonfinite_rejected(self):
        for value in [float('nan'), float('inf'), -1, True, '0']:
            with self.subTest(value=value):
                data = fit(); data['results'][0]['after']['sit']['max_depth_mm'] = value
                self.assertEqual(self.assess(data)['verdict'], 'DO_NOT_PROMOTE')

    def test_impossible_counts_rejected(self):
        data = fit(); data['results'][0]['after']['sit'].update(pen_count=101)
        self.assertIn('INVALID_MEASUREMENT', self.codes(self.assess(data)))

    def test_duplicate_objects_rejected(self):
        data = fit(); data['results'].append(deepcopy(data['results'][0]))
        self.assertIn('DUPLICATE_OBJECT', self.codes(self.assess(data)))

    def test_missing_results_is_not_pass(self):
        for data in [{}, {'results': []}, {'results': [None]}, None]:
            with self.subTest(data=data):
                self.assertEqual(self.assess(data)['verdict'], 'DO_NOT_PROMOTE')

    def test_missing_strain_limit_rejected(self):
        data = fit(); del data['params']
        self.assertIn('INVALID_STRAIN_POLICY', self.codes(self.assess(data)))

    def test_raw_strain_warning_preserved(self):
        data = fit(); data['results'][0]['edge_strain_raw_max_pct'] = 160
        self.assertIn('RAW_STRAIN_REVIEW', self.codes(self.assess(data)))

    def test_residual_not_silently_zero(self):
        data = fit(); data['results'][0]['after']['sit'].update(pen_count=1, max_depth_mm=0.4)
        self.assertIn('RESIDUAL_INTERSECTIONS', self.codes(self.assess(data)))

    def test_cli_returns_nonzero_for_rejected_candidate(self):
        data = fit(); data['results'][0]['status'] = 'WARN_STRAIN'
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'fit.json'; path.write_text(json.dumps(data), encoding='utf-8')
            run = subprocess.run([sys.executable, '-B', str(SCRIPT), 'fit', str(path)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 2, run.stderr)
            self.assertFalse(json.loads(run.stdout)['avatar_accepted'])

    def test_cli_malformed_input_is_structured_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'bad.json'; path.write_text('{',encoding='utf-8')
            run=subprocess.run([sys.executable,'-B',str(SCRIPT),'fit',str(path)],capture_output=True,text=True)
            self.assertEqual(run.returncode,2)
            self.assertEqual(json.loads(run.stdout)['verdict'],'INVALID_INPUT')


class LessonReviewTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(review, 'repair_review implementation is not installed')

    def test_candidate_is_not_automatically_promoted(self):
        result=review.review_lesson(lesson(),ROOT)
        self.assertEqual(result['verdict'],'READY_FOR_REVIEW')
        self.assertFalse(result['promotion_authorized'])

    def test_no_counterexample_not_ready(self):
        data=lesson(); data['counterexample']=''
        self.assertEqual(review.review_lesson(data,ROOT)['verdict'],'NEEDS_EVIDENCE')

    def test_no_red_before_green_not_ready(self):
        data=lesson(); data['regression']['before']='PASS'
        self.assertEqual(review.review_lesson(data,ROOT)['verdict'],'NEEDS_EVIDENCE')

    def test_no_regression_file_not_ready(self):
        data=lesson(); data['regression']['test_path']='tests/no-such-test.py'
        self.assertEqual(review.review_lesson(data,ROOT)['verdict'],'NEEDS_EVIDENCE')

    def test_scope_mismatch_not_ready(self):
        data=lesson(); data['evidence']['scope']='client_runtime'
        self.assertEqual(review.review_lesson(data,ROOT)['verdict'],'NEEDS_EVIDENCE')

    def test_paths_cannot_escape_repository(self):
        for path in ['../private.py','/etc/passwd','C:/Users/example/private.py']:
            data=lesson(); data['regression']['test_path']=path
            self.assertEqual(review.review_lesson(data,ROOT)['verdict'],'NEEDS_EVIDENCE')

    def test_review_is_required(self):
        data=lesson(); data['review']['decision']='pending'
        self.assertEqual(review.review_lesson(data,ROOT)['verdict'],'NEEDS_EVIDENCE')

    def test_schema_unknown_rejected(self):
        data=lesson(); data['schema_version']=999
        self.assertEqual(review.review_lesson(data,ROOT)['verdict'],'NEEDS_EVIDENCE')

    def test_retired_lesson_not_promoted(self):
        data=lesson(); data['status']='retired'
        self.assertEqual(review.review_lesson(data,ROOT)['verdict'],'RETIRED')


class ReceiptReviewTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(callable(getattr(review, 'review_receipt', None)), 'nested receipt reviewer missing')

    def test_outer_ok_cannot_hide_inner_failure(self):
        result=review.review_receipt({'status':'OK','scenes':[{'status':'OK','gate1':{'pass':False}}]})
        self.assertEqual(result['verdict'],'CHECK_FAILURES_FOUND')
        self.assertFalse(result['avatar_accepted'])

    def test_nested_error_not_success(self):
        result=review.review_receipt({'success':True,'data':{'error':'probe failed'}})
        self.assertEqual(result['verdict'],'CHECK_FAILURES_FOUND')

    def test_skipped_build_is_not_build_pass(self):
        result=review.review_receipt({'status':'OK','data':{'allowSdkBuild':False,'bundle':None,'status':'audit_only'}})
        self.assertEqual(result['verdict'],'NOT_FULLY_VERIFIED')

    def test_skipped_and_not_run_preserved(self):
        result=review.review_receipt({'status':'PASS','runtime':'NOT_RUN','skipped':1})
        self.assertEqual(result['verdict'],'NOT_FULLY_VERIFIED')
        self.assertGreaterEqual(len(result['gaps']),2)

    def test_all_pass_still_not_avatar_acceptance(self):
        result=review.review_receipt({'status':'PASS','tests':{'passed':3,'failed':0}})
        self.assertEqual(result['verdict'],'RECORD_REVIEW_ONLY')
        self.assertFalse(result['promotion_authorized'])

    def test_empty_unknown_receipt_not_ready(self):
        for data in [None,{},[],{'message':'done'}]:
            self.assertEqual(review.review_receipt(data)['verdict'],'NOT_FULLY_VERIFIED')


if __name__=='__main__':
    unittest.main()
