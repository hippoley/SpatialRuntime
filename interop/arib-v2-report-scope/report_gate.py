"""Report-scope receipt for ARIB schema 2, not a runtime or release verdict."""
import json
from collections import Counter

def classify(report, observed_exit, expected_checks):
    """expected_checks: nonempty set of (scenario, adapter, id) caller requirements.

    A HELD receipt means only that the untrusted report claims all required
    checks held. This routine checks scope and plumbing, not effect consistency.
    """
    base = {'claim_ceiling': 'producer_report_status_and_scope_only',
            'producer_identity_authenticated': False, 'independent_sdk_reexecution': False}
    def done(status, reason):
        return {**base, 'status': status, 'reason': reason}
    if not expected_checks:
        return done('UNRESOLVED', 'no_caller_scope')
    if not isinstance(report, dict):
        return done('UNRESOLVED', 'no_report')
    if report.get('bench') != 'agent-runtime-integrity-bench' or type(report.get('schema_version')) is not int or report['schema_version'] != 2:
        return done('UNRESOLVED', 'unsupported_schema')
    for key in ('harness_version', 'harness_commit'):
        if not isinstance(report.get(key), str) or not report[key]:
            return done('UNRESOLVED', 'missing_' + key)
    if not isinstance(report.get('skipped_adapters'), list) or report['skipped_adapters']:
        return done('UNRESOLVED', 'skipped_or_unknown_adapter_coverage')
    rows = report.get('findings')
    if not isinstance(rows, list) or any(not isinstance(r, dict) for r in rows):
        return done('UNRESOLVED', 'malformed_findings')
    keys = [(r.get('scenario'), r.get('adapter'), r.get('id')) for r in rows]
    if any(not all(isinstance(k, str) and k for k in key) for key in keys):
        return done('UNRESOLVED', 'malformed_check_key')
    if set(keys) != set(expected_checks) or any(n != 1 for n in Counter(keys).values()):
        return done('UNRESOLVED', 'missing_unexpected_or_duplicate_check')
    verdicts = [r.get('verdict') for r in rows]
    if any(v not in ('held','violated','error','not_applicable') for v in verdicts):
        return done('UNRESOLVED', 'unknown_verdict')
    if 'error' in verdicts:
        return done('UNRESOLVED', 'harness_error')
    if 'not_applicable' in verdicts:
        return done('UNRESOLVED', 'required_check_not_applicable')
    predicted = 1 if 'violated' in verdicts else 0
    if type(observed_exit) is not int or observed_exit != predicted:
        return done('UNRESOLVED', 'exit_report_mismatch')
    return done('REPORTED_VIOLATED' if predicted else 'REPORTED_HELD', 'required_report_scope_complete')
