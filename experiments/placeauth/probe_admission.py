"""Admission controls against archived PR #2 evidence."""
import json
import shutil
from admit_evidence import compare_admission
import sys
import tempfile
from pathlib import Path

def edit(path, fn):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    fn(data)
    path.write_text(json.dumps(data), encoding="utf-8")

def decision(data):
    return next(v for v in data.values() if isinstance(v, dict) and "decision_id" in v)

def duplicate(data):
    vals = [v for v in data.values() if isinstance(v, dict) and "decision_id" in v]
    vals[1]["decision_id"] = vals[0]["decision_id"]

def probe(root):
    for case in ("C00", "C01", "C02", "C03", "C04", "C05", "C06", "C07", "C08", "C09"):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            a, b = t/"external", t/"independent"
            shutil.copytree(root/"external/artifact-extracted", a)
            shutil.copytree(root/"independent/raw", b)
            if case == "C01":
                for d in (a,b):
                    edit(d/"summary.json", lambda x: x.update(toolkit="0"*40))
            if case == "C02":
                for d in (a,b):
                    def replace(x):
                        x["substituted-case"] = x.pop("nearest-deny")
                    edit(d/"baseline.results.json", replace)
            if case == "C03":
                edit(b/"baseline.results.json", duplicate)
            if case == "C04":
                edit(a/"baseline.results.json", lambda x: decision(x).update(decision_id="invalid"))
            if case == "C05":
                edit(b/"baseline.results.json", lambda x: decision(x).update(evaluated_at="2026-12-04T00:00:00"))
            if case == "C06":
                edit(b/"summary.json", lambda x: x["dependencies"].update(jsonschema="0.0.0"))
            if case == "C07":
                p = a/"baseline.results.json"
                raw = p.read_text(encoding="utf-8-sig")
                p.write_text('{"nearest-deny": {},' + raw.lstrip()[1:], encoding="utf-8")
            if case == "C08":
                edit(a/"baseline.results.json", lambda x: x.update({"nearest-deny": {"rejected": True}}))
            if case == "C09":
                edit(b/"baseline.results.json", lambda x: x.update({"unknown-space": dict(decision(x))}))
            result = compare_admission(a, b)
            expected = case in ("C00", "C06")
            environment_ok = case != "C06" or result["environment"]["dependencies"]["match"] is False
            yield {"case": case, "accepted": result["admitted"], "expected": expected,
                   "environment_ok": environment_ok, "detail": result}

if __name__ == "__main__":
    rows = list(probe(Path(sys.argv[1]).resolve()))
    print(json.dumps(rows, indent=2))
    raise SystemExit(int(any(r["accepted"] != r["expected"] or not r["environment_ok"] for r in rows)))
