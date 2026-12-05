"""Probe the upstream comparator using copies of its archived evidence.
Usage: python probe_comparator.py /path/to/research/mutation-discrimination
No upstream files are modified. Exit 1 if any negative control is accepted.
"""
import json
import shutil
import subprocess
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
    for case in ("C00", "C01", "C02", "C03", "C04", "C05", "C06"):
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
            out = t/"comparison.json"
            p = subprocess.run([sys.executable, str(root/"compare_artifacts.py"), str(a), str(b), str(out)], capture_output=True, text=True, timeout=60)
            if p.returncode not in (0,1) or not out.exists():
                raise RuntimeError(f"{case}: comparator execution error: {p.stderr}")
            accepted = json.loads(out.read_text())["overall_match"]
            if accepted != (p.returncode == 0):
                raise RuntimeError(f"{case}: exit/report mismatch")
            yield {"case":case, "accepted":accepted, "expected":case=="C00"}

if __name__ == "__main__":
    rows = list(probe(Path(sys.argv[1]).resolve()))
    print(json.dumps(rows, indent=2))
    raise SystemExit(int(any(r["accepted"] != r["expected"] for r in rows)))
