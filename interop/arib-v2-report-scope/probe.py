"""Rerun pinned upstream selftest and native report emitter with fake stores."""
import argparse, contextlib, copy, hashlib, io, json, pathlib, subprocess, sys, tempfile
from report_gate import classify
PINS = {
    'bench/__init__.py': '2c8371906b83e5f6025b04c188546ee6e02e00ac',
    'bench/core.py': '987ff155a102b51d799f1d54999d45b04af0de6e',
    'bench/adapters.py': '897e9735ff9aec378b256cc68468b79ac28684ee',
    'bench/s2_replay.py': '4e7e825b7de5646cbe2972176a5b7c24b7239508',
    'bench/s3_concurrent_memory.py': '73cf1f0e7198bda2cc05c4ba8a748815e6bdf6b1',
    'selftest.py': 'bf0f9ea233a0b25244481f3e8de5c0fcf1e1f4b1',
    'run_bench.py': '847a05d5586db244ffc57d194d6a578c18badd09',
}
def main():
    p = argparse.ArgumentParser()
    p.add_argument('upstream', type=pathlib.Path)
    p.add_argument('out', type=pathlib.Path)
    a = p.parse_args()
    src = a.upstream.resolve()
    for name, pin in PINS.items():
        b = (src/name).read_bytes()
        if hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest() != pin:
            raise ValueError('unexpected source: '+name)
    x = subprocess.run([sys.executable, 'selftest.py'], cwd=src, capture_output=True, text=True, timeout=60)
    if x.returncode != 0: raise RuntimeError(x.stdout+x.stderr)
    sys.path.insert(0, str(src))
    from bench import core, s2_replay
    from selftest import GoodStore, RacyBadStore, HangStore
    from bench.adapters import ADAPTERS
    def measure(store):
        ADAPTERS[store.name] = store
        return s2_replay.run([store.name], check_timeout=.05)[0]
    good, bad, hang = map(measure, (GoodStore, RacyBadStore, HangStore))
    def key(row): return (row.scenario, row.adapter, row.id)
    def emit(findings, skip=None):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(io.StringIO()):
            rc = core.emit(findings, None, '2026-12-17', skipped_adapters=skip)
        return (json.loads(stdout.getvalue()) if stdout.getvalue() else None, rc)
    rows = {}
    def record(label, report, rc, expected, kind, status, reason):
        outcome = classify(report, rc, expected)
        if (outcome['status'],outcome['reason']) != (status,reason):
            raise AssertionError((label, outcome))
        rows[label] = {'input_origin':kind, 'native_exit_or_simulated_observed_exit':rc,
                       'required_scope':sorted(expected),
                       'verdicts':[r['verdict'] for r in report['findings']] if report else [],
                       'reported_skipped_adapters':report.get('skipped_adapters') if report else None,
                       'receipt':outcome}
    g, gc = emit([good]); b, bc = emit([bad]); h, hc = emit([hang])
    scope = {key(good)}
    record('native-good-fake',g,gc,scope,'native_emitter_fake_store','REPORTED_HELD','required_report_scope_complete')
    record('native-duplicate-fake',b,bc,{key(bad)},'native_emitter_fake_store','REPORTED_VIOLATED','required_report_scope_complete')
    record('native-hang-fake',h,hc,{key(hang)},'native_emitter_fake_store','UNRESOLVED','harness_error')
    mixed, mc = emit([good,hang])
    record('native-held-plus-timeout',mixed,mc,{key(good),key(hang)},'native_emitter_fake_store','UNRESOLVED','harness_error')
    skipped, sc = emit([good],['synthetic-unavailable'])
    if sc != 0: raise AssertionError(sc)
    record('native-held-plus-skipped-exit-zero',skipped,sc,scope,'native_emitter_fake_store','UNRESOLVED','skipped_or_unknown_adapter_coverage')
    empty, ec = emit([])
    record('native-empty',empty,ec,scope,'native_emitter_fake_store','UNRESOLVED','no_report')
    import dataclasses
    na=dataclasses.replace(hang, verdict='not_applicable')
    mixed_na, nc=emit([good,na])
    record('native-held-plus-required-NA',mixed_na,nc,{key(good),key(na)},'native_emitter_constructed_NA','UNRESOLVED','required_check_not_applicable')
    def mutate(label, fn, reason, rc=gc, required=scope):
        d=copy.deepcopy(g);fn(d)
        record(label,d,rc,required,'local_synthetic_mutation','UNRESOLVED',reason)
    mutate('unknown-schema',lambda d:d.update(schema_version=99),'unsupported_schema')
    mutate('duplicate-check',lambda d:d['findings'].append(copy.deepcopy(d['findings'][0])),'missing_unexpected_or_duplicate_check')
    mutate('missing-required-check',lambda d:None,'missing_unexpected_or_duplicate_check',required={key(good),key(hang)})
    mutate('exit-status-mismatch',lambda d:None,'exit_report_mismatch',rc=4)
    mutate('unknown-verdict',lambda d:d['findings'][0].update(verdict='green'),'unknown_verdict')
    mutate('missing-harness-version',lambda d:d.pop('harness_version'),'missing_harness_version')
    a.out.write_text(json.dumps({'upstream_commit':'c1eb592c175ad3adb2289319159ff096d64afabc',
      'source_blob_pins':PINS,'native_selftest':x.stdout.strip(),'source_scope':'fake stores; no real SDK execution',
      'harness_version':g['harness_version'], 'schema_version':g['schema_version'], 'cases':rows},indent=2)+'\n')
    print(f'{len(rows)} status/scope cases passed; {x.stdout.strip()}')
if __name__=='__main__': main()
