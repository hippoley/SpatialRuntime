"""Compare the pinned upstream reader to a bounded AEE presentation producer."""
import argparse, collections, copy, hashlib, importlib.util, json, pathlib, subprocess, sys
from adapter import derive, native_projection, digest, CONTRACT

def main():
    p=argparse.ArgumentParser()
    p.add_argument("probity", type=pathlib.Path)
    p.add_argument("spatial", type=pathlib.Path)
    p.add_argument("out", type=pathlib.Path)
    a=p.parse_args()
    probity=a.probity.resolve()
    spatial=a.spatial.resolve()
    lock=json.loads(pathlib.Path(__file__).with_name("inputs.lock.json").read_text())
    for item in lock["files"]:
        path=spatial if item["path"].startswith("spatial/") else probity/item["path"]
        raw=path.read_bytes()
        if hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=item["sha"]:
            raise ValueError("source pin mismatch: "+item["path"])
    sys.path.insert(0,str(probity/"packaging"))
    from agent_evidence_vectors import physicalcompletion as upstream
    corpus=probity/"corpora/vectors-physical-completion"
    count, errors=upstream.check(root=corpus)
    if errors or count!=48: raise AssertionError((count,errors))
    module=importlib.util.spec_from_file_location("aee_v02",spatial)
    aee=importlib.util.module_from_spec(module);module.loader.exec_module(aee)
    manifest=json.loads((corpus/"MANIFEST.json").read_text())
    by_presentation={}
    outcomes={}
    rows=[]
    for entry in manifest["vectors"]:
        path=corpus/entry["path"]/"record.json"
        rec=json.loads(path.read_text())
        # External expected decisions only enter the validation, never derive().
        reference=upstream.judge(rec)
        if reference!=entry["expected"]: raise AssertionError(entry["id"])
        original=rec.get("result",{})
        without_result={k:v for k,v in rec.items() if k not in ("result","recordId")}
        candidate=derive(without_result,aee.evaluate_observation)
        if rec.get("contractId")!=CONTRACT:
            if candidate.get("admission")!="UNRESOLVED": raise AssertionError(entry["id"])
            rows.append({"id":entry["id"],"original_decision":reference,"candidate_admission":"UNRESOLVED"})
            continue
        # For valid envelope records, check *generated* output with native judge.
        projected=copy.deepcopy(rec);projected["result"]=candidate
        new_ref=upstream.judge(projected)
        _, owed=upstream.proposal_owed(rec)
        if candidate.get("physicalCompletion") not in owed or new_ref["decision"]!="conformant":
            raise AssertionError((entry["id"],candidate,new_ref))
        native=native_projection(rec["presented"],aee.evaluate_observation)
        expected_token=next(iter(owed))
        tri={"PROVEN_TO_POLICY":"CONFIRMED","NOT_SATISFIED":"CONTRADICTED"}.get(expected_token,"UNRESOLVED")
        key=digest(rec["presented"])
        summary={"native_status":native["status"],"proposal_owed":expected_token,
                 "candidate_status":candidate["physicalCompletion"],"native_tri_state_agrees":native["status"]==tri}
        if key in by_presentation and by_presentation[key]!=summary: raise AssertionError(key)
        by_presentation[key]=summary
        rows.append({"id":entry["id"],"original_decision":reference,"presentation_sha256":key,
                     **summary,"candidate_reference_decision":new_ref,
                     "candidate_reason":candidate["reason"]})
    # Local robustness controls, not upstream vectors.
    good=json.loads((corpus/"cases/conformant-witness-proven-to-policy/record.json").read_text())
    good.pop("result")
    def ctl(label, change, expected):
        d=copy.deepcopy(good);change(d["presented"])
        output=derive(d,aee.evaluate_observation)
        if output.get("physicalCompletion")!=expected: raise AssertionError((label,output))
        outcomes[label]=output
    ctl("boolean-string",lambda p:p["observation"].update(authenticated="true"),"NOT_PROVIDED")
    ctl("numeric-criterion",lambda p:p["observation"].update(criterionMet=0),"INDETERMINATE")
    ctl("criterion-equal-dispatch",lambda p:p["observation"].update(criterionFixedAtMs=1000),"INDETERMINATE")
    ctl("boolean-time",lambda p:p["observation"].update(criterionFixedAtMs=True),"INDETERMINATE")
    ctl("missing-criterion-digest",lambda p:p["observation"].pop("criterionDigest"),"INDETERMINATE")
    ctl("missing-trust-config",lambda p:p["trust"].pop("configuration"),"INDETERMINATE")
    ctl("unverified-controller",lambda p:p.update(controllerOutcome={"status":"failed","authenticated":False}),"INDETERMINATE")
    ctl("unknown-controller-status",lambda p:p.update(controllerOutcome={"status":"unknown","authenticated":True}),"INDETERMINATE")
    result={
        "scope":"synthetic corpus presentation interpretation; not cryptographic/physical verification; no external consumption",
        "upstream_original_answers":count,
        "original_decisions":dict(collections.Counter(r["original_decision"]["decision"] for r in rows)),
        "valid_envelope_generated_results":sum("candidate_reference_decision" in r for r in rows),
        "invalid_envelope_abstentions":sum("candidate_admission" in r for r in rows),
        "distinct_valid_presentations":len(by_presentation),
        "legacy_projection_tri_state_disagreements":sum(not r["native_tri_state_agrees"] for r in by_presentation.values()),
        "local_controls_passed":len(outcomes),
        "distinct_presentations":by_presentation,"rows":rows,"local_controls":outcomes,
        "production_gate":"UNRESOLVED",
    }
    a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ("distinct_presentations","rows","local_controls")},indent=2))
if __name__=="__main__": main()
