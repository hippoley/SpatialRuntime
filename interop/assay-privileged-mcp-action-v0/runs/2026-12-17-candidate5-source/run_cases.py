"""Freeze verifier stdout per bundle before loading the manifest."""
import argparse, hashlib, json, pathlib, subprocess, sys
from importlib.metadata import version
def sha(b): return hashlib.sha256(b).hexdigest()
p=argparse.ArgumentParser()
p.add_argument("verifier",type=pathlib.Path)
p.add_argument("vectors",type=pathlib.Path)
p.add_argument("output",type=pathlib.Path)
a=p.parse_args()
a.output.mkdir(parents=True,exist_ok=True)
rows=[]
for case in sorted(a.vectors.glob("*.bundle.tar.gz")):
    run=subprocess.run([sys.executable,str(a.verifier),str(case)],capture_output=True,timeout=15)
    dst=a.output/(case.name.removesuffix(".bundle.tar.gz")+".json")
    dst.write_bytes(run.stdout)
    rows.append({"case":case.name,"bundle_sha256":sha(case.read_bytes()),"stdout_sha256":sha(run.stdout),"returncode":run.returncode,"stderr":run.stderr.decode(errors="replace")})
frozen={"method":"prior-material-disclosed/source-anchored","implementation_sha256":sha(a.verifier.read_bytes()),"rfc8785":version("rfc8785"),"python":sys.version,"rows":rows}
(a.output/"frozen.json").write_text(json.dumps(frozen,indent=2)+"\n")
print(json.dumps({"cases":len(rows),"freeze_sha256":sha((a.output/"frozen.json").read_bytes()),"failures":sum(r["returncode"]!=0 for r in rows)},indent=2))
