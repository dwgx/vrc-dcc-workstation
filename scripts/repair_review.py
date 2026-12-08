#!/usr/bin/env python3
"""Read-only review of garment-fit reports and evidence-backed workflow lessons.

A successful command validates report invariants, NOT mesh quality, installation,
client behavior, or permission to promote. No editor, network, or mutator calls.
"""
from __future__ import annotations
import argparse
import ast
import json
import math
import re
from pathlib import Path, PureWindowsPath
import sys


def number(value):
    try:
        return type(value) in (int, float) and math.isfinite(value) and value >= 0
    except OverflowError:
        return False


def integer(value, positive=False):
    return type(value) is int and value >= (1 if positive else 0)


def review_fit(data, depth_tolerance_mm=0.05, contract=None):
    findings = []
    def add(code, message, subject='', severity='error'):
        findings.append(dict(code=code, severity=severity, subject=subject, message=message))

    if not number(depth_tolerance_mm):
        add('INVALID_TOLERANCE', 'Depth tolerance must be finite and non-negative.')
        depth_tolerance_mm = 0.05
    if not isinstance(data, dict):
        data = {}
    params = data.get('params')
    limit = params.get('max_strain_pct') if isinstance(params, dict) else None
    if not number(limit):
        add('INVALID_STRAIN_POLICY', 'A finite max_strain_pct is required; no silent default.')
    rows = data.get('results')
    if not isinstance(rows, list) or not rows:
        add('MISSING_RESULTS', 'No object measurements were provided.')
        rows = []
    seen = set(); poses_checked = 0
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            add('INVALID_OBJECT', 'Object result must be a mapping.', str(index)); continue
        name = row.get('object')
        if not isinstance(name, str) or not name.strip():
            add('INVALID_OBJECT', 'Object identity is missing.', str(index)); continue
        if name in seen:
            add('DUPLICATE_OBJECT', 'Repeated object names make report identity ambiguous.', name)
        seen.add(name)
        if row.get('status') != 'PASS':
            add('SOLVER_WARNING', 'Exporter status is not PASS; do not silently promote it.', name)
        for key in ('edge_strain_p95_pct', 'edge_strain_macro_max_pct'):
            value = row.get(key)
            if not number(value):
                add('INVALID_STRAIN', f'{key} is missing or invalid.', name)
            elif number(limit) and value > limit:
                add('STRAIN_EXCEEDED', f'{key}={value} exceeds declared limit={limit}.', name)
        raw = row.get('edge_strain_raw_max_pct')
        if raw is not None and not number(raw):
            add('INVALID_STRAIN', 'Raw edge strain is invalid.', name)
        elif number(raw) and number(limit) and raw > limit:
            add('RAW_STRAIN_REVIEW', 'Inspect local edges; a percentile can hide severe local distortion.', name, 'warning')
        macro, percentile = row.get('edge_strain_macro_max_pct'), row.get('edge_strain_p95_pct')
        if number(raw) and number(macro) and raw < macro:
            add('INCONSISTENT_STRAIN', 'Raw maximum cannot be below the macro maximum.', name)
        total = row.get('verts')
        if not integer(total, positive=True):
            add('INVALID_OBJECT', 'Positive integer vertex count is required.', name)
        before, after = row.get('before'), row.get('after')
        if not isinstance(before, dict) or not isinstance(after, dict) or not before or not after:
            add('POSE_SET_MISMATCH', 'Both nonempty pose maps are required.', name); continue
        if set(before) != set(after):
            add('POSE_SET_MISMATCH', 'Before/after pose names differ.', name)
        for pose in sorted(set(before) & set(after)):
            subject = f'{name}/{pose}'; a, b = before[pose], after[pose]
            valid = True
            for frame in (a, b):
                if not isinstance(frame, dict):
                    valid = False; continue
                count = frame.get('measured_verts'); pen = frame.get('pen_count'); deep = frame.get('deep_count')
                depth = frame.get('max_depth_mm')
                if not (integer(count, positive=True) and integer(pen) and integer(deep) and number(depth)):
                    valid = False; continue
                if deep > pen or pen > count or (integer(total, positive=True) and count > total):
                    valid = False
                if (pen == 0) != (depth == 0):
                    valid = False
                if 'pose' in frame and frame['pose'] != pose:
                    valid = False
            if not valid:
                add('INVALID_MEASUREMENT', 'Require finite depths and 0 <= deep <= penetrations <= positive coverage <= vertices.', subject)
                continue
            poses_checked += 1
            if a['measured_verts'] != b['measured_verts']:
                add('COVERAGE_CHANGED', 'Different measured populations are not an equal-sample improvement.', subject)
            if integer(total, positive=True) and b['measured_verts'] < total:
                add('PARTIAL_COVERAGE', 'Excluded vertices need explicit visibility and finite-sample justification.', subject, 'warning')
            if b['max_depth_mm'] > a['max_depth_mm'] + depth_tolerance_mm:
                add('DEPTH_REGRESSION', f"Worst depth increased {a['max_depth_mm']} -> {b['max_depth_mm']} mm.", subject)
            if b['deep_count'] > a['deep_count']:
                add('DEEP_COUNT_REGRESSION', 'Deep intersections increased, independently of total count.', subject)
            if b['pen_count'] > a['pen_count']:
                add('COUNT_REGRESSION', 'Intersection count increased.', subject)
            if b['pen_count'] > 0:
                add('RESIDUAL_INTERSECTIONS', 'Residual intersections are not a zero-defect fit.', subject, 'warning')
    if not poses_checked:
        add('NO_VALID_POSES', 'No comparable pose was successfully measured.')
    add('IDENTITY_AND_VISUAL_PROOF_REQUIRED', 'Matching counts do not prove vertex correspondence. Confirm current generated renderer, shapes, units, visibility, hold-out poses and actual runtime separately.', severity='warning')
    contract_errors = check_fit_contract(data, contract) if contract is not None else []
    for message in contract_errors:
        add('TASK_CONTRACT_MISMATCH', message)
    errors = sum(x['severity'] == 'error' for x in findings)
    return {'schema_version': 1, 'scope': 'offline_fit_report_invariants',
            'verdict': 'DO_NOT_PROMOTE' if errors else 'MEASUREMENT_REVIEW_ONLY',
            'avatar_accepted': False, 'promotion_authorized': False,
            'objects_seen': len(seen), 'poses_checked': poses_checked,
            'contract_verified': contract is not None and not contract_errors and not errors,
            'contract_note': 'Declared sample hashes are compared, not independently measured. No contract means pose completeness and coverage policy were not checked.',
            'depth_tolerance_mm': depth_tolerance_mm, 'errors': errors, 'findings': findings}


def check_fit_contract(data, contract):
    """Compare against a separate task contract, never infer it from surviving rows."""
    errors = []
    if not isinstance(contract, dict) or type(contract.get('schema_version')) is not int or contract['schema_version'] != 1:
        return ['Unsupported task contract.']
    def names(values, nonempty=False):
        return (isinstance(values, list) and (bool(values) or not nonempty)
                and all(isinstance(x, str) and x.strip() for x in values)
                and len(set(values)) == len(values))
    required = contract.get('required_poses')
    objects = contract.get('required_objects', [])
    coverage = contract.get('min_coverage_ratio')
    raw_limit = contract.get('max_raw_strain_pct')
    identity = contract.get('require_sample_identity')
    if not names(required, True) or not names(objects):
        return ['Required poses/objects must be unique named lists; poses cannot be empty.']
    if not number(coverage) or not 0 < coverage <= 1 or not number(raw_limit) or type(identity) is not bool:
        return ['Require coverage in (0,1], finite raw-strain limit and explicit sample-identity policy.']
    rows = data.get('results', []) if isinstance(data, dict) else []
    rows = [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []
    actual = {r.get('object') for r in rows if isinstance(r.get('object'), str)}
    if not set(objects).issubset(actual): errors.append('Required object measurements are missing.')
    for row in rows:
        name = row.get('object', '?'); total = row.get('verts')
        raw = row.get('edge_strain_raw_max_pct')
        if not number(raw) or raw > raw_limit:
            errors.append(f'{name}: missing or excessive raw strain.')
        before, after = row.get('before'), row.get('after')
        if not isinstance(before, dict) or not isinstance(after, dict):
            errors.append(f'{name}: missing before/after poses.'); continue
        if not set(required).issubset(before) or not set(required).issubset(after):
            errors.append(f'{name}: required pose is missing on one or both sides.')
        for pose in set(before) & set(after):
            a,b=before[pose],after[pose]
            if not isinstance(a,dict) or not isinstance(b,dict):
                errors.append(f'{name}/{pose}: invalid frame.'); continue
            if not integer(total,True) or any(not integer(f.get('measured_verts'),True) or f['measured_verts']/total < coverage for f in (a,b)):
                errors.append(f'{name}/{pose}: required coverage not met.')
            if identity:
                ah,bh=a.get('sample_ids_sha256'),b.get('sample_ids_sha256')
                if not isinstance(ah,str) or not re.fullmatch(r'[0-9a-f]{64}',ah) or ah != bh:
                    errors.append(f'{name}/{pose}: sample identity missing or changed.')
    return errors


def review_lesson(data, repo):
    """Validate metadata for a reviewed lesson; never trust it as executable instructions."""
    errors = []
    if not isinstance(data, dict):
        data = {}
    if data.get('schema_version') != 1 or type(data.get('schema_version')) is not int:
        errors.append('Unsupported schema_version.')
    for key in ('id', 'scope', 'trigger', 'changed_behavior', 'limits', 'counterexample'):
        if not isinstance(data.get(key), str) or not data[key].strip():
            errors.append(f'Missing {key}.')
    status = data.get('status')
    if status not in ('candidate', 'verified', 'retired'):
        errors.append('Unknown lesson status.')
    regression = data.get('regression')
    if not isinstance(regression, dict):
        regression = {}
    if regression.get('before') != 'FAIL' or regression.get('after') != 'PASS':
        errors.append('A recorded failing counterexample and passing regression are required.')
    root = Path(repo).resolve(); relative = regression.get('test_path')
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute() or PureWindowsPath(relative).drive:
        errors.append('Regression path must be repository-relative.')
    else:
        target = (root/relative).resolve()
        if not target.is_relative_to(root) or not target.is_file() or target.suffix != '.py':
            errors.append('Regression test does not resolve to a Python file inside this repository.')
        else:
            try:
                tree = ast.parse(target.read_text(encoding='utf-8-sig'))
                name = regression.get('test_name')
                parts = name.split('.') if isinstance(name, str) else []
                nodes = tree.body
                found = bool(parts) and parts[-1].startswith('test_')
                for index, part in enumerate(parts):
                    kind = (ast.FunctionDef, ast.AsyncFunctionDef) if index == len(parts)-1 else (ast.ClassDef,)
                    hits = [n for n in nodes if isinstance(n,kind) and n.name == part]
                    if len(hits) != 1:
                        found = False; break
                    nodes = getattr(hits[0], 'body', [])
                if not found:
                    errors.append('Named regression test is not present in that file.')
            except (OSError, SyntaxError, UnicodeError):
                errors.append('Regression source could not be parsed.')
    evidence = data.get('evidence'); evidence = evidence if isinstance(evidence, dict) else {}
    if evidence.get('scope') != data.get('scope') or not isinstance(evidence.get('reference'), str) or not evidence['reference'].strip():
        errors.append('Evidence scope/reference does not support this lesson scope.')
    decision = data.get('review'); decision = decision if isinstance(decision, dict) else {}
    if decision.get('decision') != 'approved' or not isinstance(decision.get('reviewer'), str) or not decision['reviewer'].strip():
        errors.append('Review decision and reviewer are required.')
    verdict = 'NEEDS_EVIDENCE' if errors else 'READY_FOR_REVIEW'
    if status == 'retired' and not errors:
        verdict = 'RETIRED'
    return {'schema_version': 1, 'scope': 'lesson_metadata_only', 'verdict': verdict,
            'promotion_authorized': False, 'avatar_accepted': False, 'errors': errors,
            'note': 'Recorded outcomes/reviewer identities are declarations, not verified execution. Re-run the named test and inspect original evidence before merging a rule. No files were changed.'}



def review_receipt(data):
    """Expose nested failures/gaps without converting arbitrary schemas to acceptance."""
    failures = []; gaps = []; recognized = 0
    stack = [('$', data, '')]; visited = 0
    while stack:
        path, value, key = stack.pop(); visited += 1
        if visited > 100000:
            gaps.append({'path': '$', 'reason': 'Receipt exceeds bounded review traversal.'})
            break
        normalized = key.lower().replace('_', '')
        if normalized in ('error', 'exception') and value:
            failures.append({'path': path, 'reason': 'Nested error is present; inspect the original private receipt.'})
            recognized += 1
        if normalized in ('exitcode', 'returncode'):
            recognized += 1
            if type(value) is not int:
                gaps.append({'path':path,'reason':'Exit code is not an integer.'})
            elif value != 0:
                failures.append({'path':path,'reason':f'Nonzero process exit code: {value}.'})
        if normalized in ('errors', 'failures') and isinstance(value, (list, dict)):
            recognized += 1
            if value:
                failures.append({'path':path,'reason':'Nonempty failure collection; inspect original evidence.'})
        if normalized == 'avataraccepted' and value is False:
            recognized += 1
            gaps.append({'path':path,'reason':'Avatar acceptance is explicitly absent; not an execution failure.'})
        if normalized in ('success', 'pass', 'accepted', 'ndmfprocessed') and type(value) is bool:
            recognized += 1
            if not value:
                failures.append({'path': path, 'reason': 'A nested check explicitly failed.'})
        if normalized == 'iserror' and value is True:
            recognized += 1
            failures.append({'path': path, 'reason': 'Tool response isError is true.'})
        if normalized in ('failed', 'failures', 'errors') and type(value) is int:
            recognized += 1
            if value > 0:
                failures.append({'path': path, 'reason': 'Nonzero failure count.'})
        if normalized in ('skipped', 'notrun') and type(value) is int and value > 0:
            recognized += 1
            gaps.append({'path': path, 'reason': 'Skipped/unexecuted cases are not passed cases.'})
        if normalized == 'allowsdkbuild' and value is False:
            recognized += 1
            gaps.append({'path': path, 'reason': 'SDK build was not requested.'})
        if normalized == 'bundle' and value is None:
            recognized += 1
            gaps.append({'path': path, 'reason': 'No bundle evidence in this field.'})
        if isinstance(value, str) and normalized in ('status', 'verdict', 'runtime', 'sdkbuild', 'clientvalidation'):
            state = value.upper()
            if state in ('PASS', 'OK', 'SUCCESS'):
                recognized += 1
            elif state in ('FAIL', 'FAILED', 'ERROR', 'REJECTED', 'PREPROCESS_FAILED', 'DO_NOT_PROMOTE', 'CHECK_FAILURES_FOUND', 'INVALID_INPUT'):
                recognized += 1
                failures.append({'path': path, 'reason': 'Nested status is '+state+'.'})
            elif state in ('BLOCKED', 'NOT_RUN', 'SKIPPED', 'AUDIT_ONLY', 'UNKNOWN'):
                recognized += 1
                gaps.append({'path': path, 'reason': 'Nested status is '+state+'.'})
            else:
                recognized += 1
                gaps.append({'path': path, 'reason': 'Unclassified or review-only status: '+state+'.'})
        if isinstance(value, dict):
            stack.extend((path+'.'+str(k), v, str(k)) for k, v in value.items())
        elif isinstance(value, list):
            stack.extend((path+'['+str(i)+']', v, '') for i, v in enumerate(value))
    if not recognized:
        gaps.append({'path': '$', 'reason': 'No supported evidence fields; unknown schema is not success.'})
    verdict = 'CHECK_FAILURES_FOUND' if failures else 'NOT_FULLY_VERIFIED' if gaps else 'RECORD_REVIEW_ONLY'
    return {'schema_version': 1, 'scope': 'nested_receipt_semantics_only', 'verdict': verdict,
            'avatar_accepted': False, 'promotion_authorized': False,
            'failures': failures, 'gaps': gaps,
            'note': 'This reader did not run any check or certify reported evidence. Failure may be local to a subtask; do not infer the entire avatar is unusable.'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('fit', 'lesson', 'receipt'))
    parser.add_argument('report', type=Path)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--contract', type=Path, help='Independent fit task contract; never inferred from exporter output')
    args = parser.parse_args(argv)
    try:
        if args.report.stat().st_size > 16*1024*1024:
            raise ValueError('Report exceeds 16 MiB read limit.')
        data = json.loads(args.report.read_text(encoding='utf-8-sig'))
        task_contract = None
        if args.contract:
            if args.mode != 'fit': raise ValueError('--contract is only supported for fit mode.')
            if args.contract.stat().st_size > 1024*1024: raise ValueError('Contract exceeds 1 MiB.')
            task_contract = json.loads(args.contract.read_text(encoding='utf-8-sig'))
        result = review_fit(data, contract=task_contract) if args.mode == 'fit' else review_lesson(data, args.repo) if args.mode == 'lesson' else review_receipt(data)
    except (OSError, ValueError, TypeError, RecursionError, OverflowError) as exc:
        result = {'verdict': 'INVALID_INPUT', 'error': str(exc), 'avatar_accepted': False, 'promotion_authorized': False}
    print(json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2))
    return 2 if result['verdict'] in ('INVALID_INPUT', 'DO_NOT_PROMOTE', 'NEEDS_EVIDENCE', 'CHECK_FAILURES_FOUND', 'NOT_FULLY_VERIFIED') else 0


if __name__ == '__main__':
    raise SystemExit(main())
