"""Fail closed unless the pinned release, exact coverage and three labels agree."""
import argparse, collections, hashlib, json, pathlib
PIN="09939a5bf7c2752538c0452769c2135972dc3ab658e018f2b4fb1f2bc82876c2"
EXPECTED={"conformant":17,"nonconformant":17,"ambiguous":14}
def main():
    p=argparse.ArgumentParser();p.add_argument("report",type=pathlib.Path);p.add_argument("trace",type=pathlib.Path)
    p.add_argument("receipt",type=pathlib.Path);a=p.parse_args()
    report=json.loads(a.report.read_text())
    rows=[json.loads(x) for x in a.trace.read_text().splitlines() if x.strip()]
    counts=dict(collections.Counter(x["decision"] for x in rows))
    totals=report.get("totals",{})
    conditions={
        "digest":report.get("corpusDigest")==PIN,
        "total":totals.get("vectors")==48,
        "conform":totals.get("conform")==48,
        "fail":totals.get("fail")==0,
        "executed":report.get("verifier",{}).get("vectorsExecuted")==48,
        "distinct_case_ids":len({r["record_id"] for r in rows})==48 and all(isinstance(r["record_id"],str) and r["record_id"] for r in rows),
        "distinct_input_digests":len({r["input_sha256"] for r in rows})==48,
        "trace_count":len(rows)==48,
        "three_way_counts":counts==EXPECTED,
        "no_reported_failures":report.get("failures")==[],
    }
    receipt={"profile":"physical-completion-release-replay.v0.1","upstream_release":"v0.41.0",
        "upstream_commit":"8089b1e6b0206152ed2cacd9cc17bb10807a588d","corpus_digest":report.get("corpusDigest"),
        "checks":conditions,"decision_counts":counts,"report_sha256":hashlib.sha256(a.report.read_bytes()).hexdigest(),
        "trace_sha256":hashlib.sha256(a.trace.read_bytes()).hexdigest(),
        "scope":"source-anchored synthetic verdict replay; not production or independent adoption",
        "result":"PASS" if all(conditions.values()) else "FAIL"}
    a.receipt.write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
    print(json.dumps(receipt,indent=2,sort_keys=True))
    return 0 if all(conditions.values()) else 1
if __name__=="__main__": raise SystemExit(main())
