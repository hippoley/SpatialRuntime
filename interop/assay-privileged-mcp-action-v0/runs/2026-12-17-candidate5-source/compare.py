"""Compare frozen outputs against pinned manifest, checking all digests first."""
import argparse, hashlib, json, pathlib
def sha(b):return hashlib.sha256(b).hexdigest()
p=argparse.ArgumentParser()
p.add_argument("manifest",type=pathlib.Path);p.add_argument("reports",type=pathlib.Path)
a=p.parse_args()
m=json.loads(a.manifest.read_text()); f=json.loads((a.reports/"frozen.json").read_text())
records={r["case"]:r for r in f["rows"]}; rows=[]
assert len(records)==len(m["vectors"])
assert "sha256:"+sha("".join(x["sha256"]+"\n" for x in m["vectors"]).encode())==m["corpus_digest"]
for x in m["vectors"]:
    name=pathlib.Path(x["file"]).name;r=records[name]
    assert "sha256:"+r["bundle_sha256"]==x["sha256"],name
    report=(a.reports/(x["id"]+".json")).read_bytes()
    assert sha(report)==r["stdout_sha256"]
    observed=json.loads(report); exp=x["expected"]
    diff={k:{"expected":v,"actual":observed.get(k)} for k,v in exp.items() if k in ("bundle_integrity","verdict","claims") and observed.get(k)!=v}
    rows.append({"id":x["id"],"match":r["returncode"]==0 and not diff,"differences":diff})
output={"source_corpus_digest":m["corpus_digest"],"freeze_sha256":sha((a.reports/"frozen.json").read_bytes()),"total":len(rows),"matches":sum(x["match"] for x in rows),"rows":rows}
(a.reports/"comparison.json").write_text(json.dumps(output,indent=2)+"\n");print(json.dumps(output,indent=2))
