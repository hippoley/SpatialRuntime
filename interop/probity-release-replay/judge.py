"""Source-anchored AEE-backed judgment of physical-completion corpus records.

This is a synthetic verifier-result check, not evidence of physical truth.
Never reads case IDs, manifest expectations, or the upstream reader.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"probity-physical-completion"))
sys.path.insert(0, str(ROOT/"agent-effect-authority"))
from adapter import CONTRACT, derive
from verify_effect_observation_v02 import evaluate_observation

DRAFT = "draft-noa-scitt-ai-agent-receipt-01"
PROOF = "PROVEN_TO_POLICY"
NEGATIVE = "NOT_SATISFIED"
TOKENS = {"NOT_CLAIMED","NOT_PROVIDED","NOT_APPLICABLE","INDETERMINATE",PROOF,NEGATIVE,"CONFLICT"}
CODES = {"conformant":0, "nonconformant":1, "ambiguous":2}

def read_record(path):
    def unique(pairs):
        result = {}
        for key, val in pairs:
            if key in result: raise ValueError("duplicate key")
            result[key] = val
        return result
    def reject(x):
        raise ValueError("nonfinite number")
    raw = path.read_bytes()
    if len(raw)>1024*1024: raise ValueError("oversized record")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject), hashlib.sha256(raw).hexdigest()

def judge(record):
    def fail(reason): return {"decision":"nonconformant","reason":reason}
    def open_rule(reason): return {"decision":"ambiguous","reason":reason}
    if "contractId" not in record: return fail("contract_id_missing")
    if record["contractId"] != CONTRACT: return fail("contract_id_unknown")
    reported=record["result"].get("physicalCompletion")
    if reported is None: return fail("result_member_absent")
    if not isinstance(reported,str): raise ValueError("unsupported reported value type")
    # Draft-level mandatory checks before proposal-level rules.
    if reported in {"PROVEN","PHYSICAL_COMPLETION_PROVEN"} or (reported==PROOF and not record["result"].get("trustConfiguration")):
        return fail("proven_without_policy")
    if reported not in TOKENS: return fail("result_outside_vocabulary")
    if reported=="CONFLICT" and record["result"].get("vocabulary")==DRAFT:
        return fail("untokenised_result_as_profile_token")
    p=record["presented"]
    obs=p.get("observation")
    if obs is None:
        if reported==PROOF:
            return fail("completion_from_controller_report" if p.get("controllerOutcome") is not None else "completion_from_receipt")
        if reported==NEGATIVE: return fail("negative_without_observation")
        if reported not in {"NOT_PROVIDED","NOT_CLAIMED"}: return fail("absence_not_reported_as_not_provided")
    elif reported==NEGATIVE and obs.get("criterionMet") is not False:
        return fail("negative_without_observation")
    # The previously tested SpatialRuntime producer computes the owed result,
    # with no supplied result or semantic case identity as its input.
    derived=derive({"contractId":record["contractId"],"intent":record["intent"],"presented":p}, evaluate_observation)
    owed=derived.get("physicalCompletion")
    if owed is None: raise ValueError("unsupported presentation in bounded dialect")
    if owed!=reported:
        why=derived["reason"]
        mapped={
            "NO_OBSERVATION":"absence_reported_as_not_claimed",
            "CRITERION_UNKNOWN":"criterion_unreported",
            "CONTROLLER_WITNESS_DISAGREE":"conflict_erased",
            "WITNESS_FIXTURE_MEETS_CRITERION":"observation_outcome_not_reported",
            "WITNESS_FIXTURE_REPORTS_UNMET":"observation_outcome_not_reported",
        }
        if why=="NO_ADMISSIBLE_OBSERVATION":
            reason="observation_unauthenticated" if obs.get("authenticated") is not True else "observation_unbound"
        elif why=="WITNESS_NOT_TRUSTED":
            reason="witness_unidentified" if not obs.get("witness") else "witness_untrusted"
        elif why=="CRITERION_OR_WINDOW":
            reason="criterion_not_prefixed" if obs["criterionFixedAtMs"]>=p["receipt"]["dispatchedAtMs"] else "observation_outside_window"
        elif why in mapped:
            reason=mapped[why]
        else:
            # A novel, unmodeled presentation is not an invented standards finding.
            raise ValueError("unmapped proposal boundary: "+why)
        return open_rule(reason)
    if reported=="CONFLICT":
        claims=record["result"].get("claims",[])
        if {x.get("source") for x in claims}!={"controller","witness"}:
            return open_rule("conflict_drops_a_claim")
    return {"decision":"conformant","reason":"result_follows_presentation"}

def main():
    p=argparse.ArgumentParser();p.add_argument("record",type=Path);p.add_argument("--json",action="store_true")
    a=p.parse_args()
    try:
        record,h=read_record(a.record)
        out=judge(record)
    except (OSError,ValueError,KeyError,TypeError,AttributeError,RecursionError) as exc:
        print("unsupported or malformed input: "+str(exc),file=sys.stderr)
        return 3
    trace=os.environ.get("PROBITY_REPLAY_TRACE")
    if trace:
        # Record identity is only a trace field; never affects judgment.
        row={"record_id":record.get("recordId"),"input_sha256":h,**out}
        with open(trace,"a",encoding="utf-8") as f: f.write(json.dumps(row,sort_keys=True)+"\n")
    print(json.dumps(out,sort_keys=True))
    return CODES[out["decision"]]

if __name__=="__main__": raise SystemExit(main())
