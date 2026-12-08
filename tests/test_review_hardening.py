"""Post-release counterexamples. All inputs are synthetic; no Avatar operation."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import repair_review as review


def fixture():
    a = dict(measured_verts=100, pen_count=4, deep_count=0, max_depth_mm=1.0,
             sample_ids_sha256='a'*64)
    b = dict(measured_verts=100, pen_count=0, deep_count=0, max_depth_mm=0.0,
             sample_ids_sha256='a'*64)
    return {'params': {'max_strain_pct':15}, 'results':[{
        'object':'example-stocking','verts':100,'status':'PASS',
        'edge_strain_p95_pct':2,'edge_strain_macro_max_pct':4,'edge_strain_raw_max_pct':4,
        'before':{'rest':deepcopy(a),'sit':deepcopy(a)},
        'after':{'rest':deepcopy(b),'sit':deepcopy(b)}}]}


def contract():
    return {'schema_version':1,'required_poses':['rest','sit'],
            'required_objects':['example-stocking'], 'min_coverage_ratio':1.0,
            'require_sample_identity':True, 'max_raw_strain_pct':15.0}


class ReportHardening(unittest.TestCase):
    def assess(self, data, policy=None):
        if 'contract' not in __import__('inspect').signature(review.review_fit).parameters:
            self.fail('fit reviewer has no independent task contract')
        return review.review_fit(data, contract=policy or contract())

    def test_complete_contract_is_diagnostic_only(self):
        r=self.assess(fixture()); self.assertEqual(r['verdict'],'MEASUREMENT_REVIEW_ONLY')
        self.assertTrue(r['contract_verified']); self.assertFalse(r['avatar_accepted'])

    def test_both_sides_missing_required_pose(self):
        d=fixture(); del d['results'][0]['before']['sit']; del d['results'][0]['after']['sit']
        self.assertEqual(self.assess(d)['verdict'],'DO_NOT_PROMOTE')

    def test_missing_required_object(self):
        c=contract(); c['required_objects'].append('example-lining')
        self.assertEqual(self.assess(fixture(),c)['verdict'],'DO_NOT_PROMOTE')

    def test_same_count_partial_coverage_rejected_by_contract(self):
        d=fixture()
        for frames in ('before','after'):
            for f in d['results'][0][frames].values(): f.update(measured_verts=1,pen_count=0,deep_count=0,max_depth_mm=0)
        self.assertEqual(self.assess(d)['verdict'],'DO_NOT_PROMOTE')

    def test_same_count_different_samples_rejected(self):
        d=fixture(); d['results'][0]['after']['sit']['sample_ids_sha256']='b'*64
        self.assertEqual(self.assess(d)['verdict'],'DO_NOT_PROMOTE')

    def test_missing_sample_identity_rejected(self):
        d=fixture(); del d['results'][0]['after']['sit']['sample_ids_sha256']
        self.assertEqual(self.assess(d)['verdict'],'DO_NOT_PROMOTE')

    def test_bad_contract_does_not_fall_back(self):
        for c in [[],{'schema_version':2},dict(contract(),min_coverage_ratio=0),dict(contract(),required_poses=[])]:
            with self.subTest(c=c): self.assertEqual(self.assess(fixture(),c or {'schema_version':2})['verdict'],'DO_NOT_PROMOTE')

    def test_raw_strain_over_contract_rejected(self):
        d=fixture(); d['results'][0]['edge_strain_raw_max_pct']=1000
        self.assertEqual(self.assess(d)['verdict'],'DO_NOT_PROMOTE')

    def test_raw_strain_missing_under_contract_rejected(self):
        d=fixture(); del d['results'][0]['edge_strain_raw_max_pct']
        self.assertEqual(self.assess(d)['verdict'],'DO_NOT_PROMOTE')

    def test_inconsistent_strain_rejected_without_contract(self):
        d=fixture(); d['results'][0]['edge_strain_raw_max_pct']=1
        self.assertEqual(review.review_fit(d)['verdict'],'DO_NOT_PROMOTE')

    def test_positive_penetrations_require_positive_depth(self):
        d=fixture(); d['results'][0]['after']['sit'].update(pen_count=1,max_depth_mm=0)
        self.assertEqual(review.review_fit(d)['verdict'],'DO_NOT_PROMOTE')

    def test_frame_pose_label_cannot_disagree(self):
        d=fixture(); d['results'][0]['after']['sit']['pose']='rest'
        self.assertEqual(review.review_fit(d)['verdict'],'DO_NOT_PROMOTE')

    def test_nested_nonzero_exit_code(self):
        r=review.review_receipt({'status':'OK','child':{'exit_code':9}})
        self.assertEqual(r['verdict'],'CHECK_FAILURES_FOUND')

    def test_nested_error_collection(self):
        for value in [['failure'],{'renderer':'missing'}]:
            with self.subTest(value=value):
                self.assertEqual(review.review_receipt({'status':'OK','errors':value})['verdict'],'CHECK_FAILURES_FOUND')

    def test_nested_preprocess_failed(self):
        self.assertEqual(review.review_receipt({'status':'OK','child':{'status':'PREPROCESS_FAILED'}})['verdict'],'CHECK_FAILURES_FOUND')

    def test_nested_do_not_promote(self):
        self.assertEqual(review.review_receipt({'status':'OK','child':{'verdict':'DO_NOT_PROMOTE'}})['verdict'],'CHECK_FAILURES_FOUND')

    def test_warning_and_unknown_states_are_gaps(self):
        for state in ['WARN_STRAIN','SOMETHING_NEW']:
            with self.subTest(state=state):
                self.assertEqual(review.review_receipt({'status':'OK','child':{'status':state}})['verdict'],'NOT_FULLY_VERIFIED')

    def test_unaccepted_is_gap_not_failed_execution(self):
        r=review.review_receipt({'status':'OK','avatar_accepted':False})
        self.assertEqual(r['verdict'],'NOT_FULLY_VERIFIED'); self.assertEqual(r['failures'],[])

    def test_nonfinite_and_boolean_exit_codes_are_gaps(self):
        for value in [True,'0',float('nan')]:
            with self.subTest(value=value):
                self.assertEqual(review.review_receipt({'status':'OK','exit_code':value})['verdict'],'NOT_FULLY_VERIFIED')

    def test_failure_word_in_description_is_not_status(self):
        r=review.review_receipt({'status':'OK','description':'Previously FAILED, now documented.'})
        self.assertEqual(r['verdict'],'RECORD_REVIEW_ONLY')

    def test_malformed_test_name_returns_json(self):
        d=json.loads((ROOT/'templates/LESSON.example.json').read_text())
        for value in [None,7,[]]:
            with self.subTest(value=value), tempfile.TemporaryDirectory() as temp:
                d['regression']['test_name']=value; p=Path(temp)/'lesson.json'; p.write_text(json.dumps(d))
                proc=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/repair_review.py'),'lesson',str(p)],capture_output=True,text=True)
                self.assertEqual(proc.returncode,2,proc.stderr); self.assertFalse(json.loads(proc.stdout)['promotion_authorized'])

    def test_exact_qualified_test_name_required(self):
        d=json.loads((ROOT/'templates/LESSON.example.json').read_text())
        d['regression']['test_name']='DoesNotExist.test_fewer_points_deeper_rejected'
        self.assertEqual(review.review_lesson(d,ROOT)['verdict'],'NEEDS_EVIDENCE')


if __name__=='__main__': unittest.main(verbosity=2)
