"""Bounded single-witness DSSE/Ed25519 admission, not physical truth or release authorization."""
import argparse
import base64
import binascii
import hashlib
import json
import re
import time
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

TYPE = "application/vnd.spatialruntime.aee-attestation.v0.1+json"
MAX_JSON = 1_048_576
MAX_EVIDENCE = 16 * 1024 * 1024
ID = re.compile(r"[A-Za-z0-9._:/@-]{1,200}")
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
SCOPE = ("logical_effect_id","attempt_id","evidence_id","effect_domain","source_id","observation_kind")
GRANT = ("effect_domain","source_id","observation_kind")
ALLOWED_KINDS = {"durable_state","measured_state","state_readback"}
VERDICTS = {"CONFIRMED","CONTRADICTED","UNRESOLVED"}

class Denied(ValueError):
    def __init__(self, reason, status="REJECTED"):
        super().__init__(reason);self.reason=reason;self.status=status

def require(ok, reason, status="REJECTED"):
    if not ok: raise Denied(reason,status)

def sha(raw):
    return "sha256:"+hashlib.sha256(raw).hexdigest()

def parse(raw):
    require(isinstance(raw, bytes) and len(raw)<=MAX_JSON,"INPUT_SIZE_OR_TYPE")
    def unique(items):
        obj={}
        for key,val in items:
            require(key not in obj,"DUPLICATE_JSON_KEY")
            obj[key]=val
        return obj
    def reject_number(_):
        raise Denied("NONFINITE_OR_FLOAT_JSON")
    try:
        obj=json.loads(raw.decode("utf-8"),object_pairs_hook=unique,parse_constant=reject_number,parse_float=reject_number)
    except (UnicodeError,json.JSONDecodeError,RecursionError,ValueError) as exc:
        if isinstance(exc,Denied): raise
        raise Denied("INVALID_JSON") from exc
    require(isinstance(obj,dict),"OBJECT_REQUIRED")
    return obj

def fields(o,names):
    require(isinstance(o,dict) and set(o)==set(names),"UNEXPECTED_OR_MISSING_FIELDS")

def ident(value):
    return isinstance(value,str) and ID.fullmatch(value) is not None

def digest(value):
    return isinstance(value,str) and DIGEST.fullmatch(value) is not None

def timestamp(value):
    return type(value) is int and 0<=value<=2**53-1

def b64(value,length=None):
    require(isinstance(value,str) and len(value)<=MAX_JSON,"INVALID_BASE64")
    try: raw=base64.b64decode(value,validate=True)
    except (binascii.Error,ValueError) as exc: raise Denied("INVALID_BASE64") from exc
    require(base64.b64encode(raw).decode("ascii")==value,"NON_CANONICAL_BASE64")
    if length is not None: require(len(raw)==length,"INVALID_CRYPTO_LENGTH")
    return raw

def pae(payload_type,payload):
    t=payload_type.encode("utf-8")
    return b"DSSEv1 "+str(len(t)).encode()+b" "+t+b" "+str(len(payload)).encode()+b" "+payload

def validate_policy(p):
    fields(p,("profile","valid_from_ms","valid_until_ms","max_age_ms","keys"))
    require(p["profile"]=="aee-pinned-trust.v0.1","UNSUPPORTED_POLICY")
    require(all(timestamp(p[k]) for k in ("valid_from_ms","valid_until_ms","max_age_ms"))
            and p["valid_from_ms"]<p["valid_until_ms"] and p["max_age_ms"]>0,"INVALID_POLICY_TIME")
    require(isinstance(p["keys"],list) and 1<=len(p["keys"])<=128,"INVALID_KEY_LIST")
    keys={}
    for k in p["keys"]:
        fields(k,("keyid","public_key","verifier_id","valid_from_ms","valid_until_ms","revoked","grants"))
        raw=b64(k["public_key"],32)
        require(k["keyid"]==sha(raw) and ident(k["verifier_id"]),"INVALID_KEY_IDENTITY")
        require(k["keyid"] not in keys,"DUPLICATE_KEY")
        require(type(k["revoked"]) is bool and timestamp(k["valid_from_ms"]) and
                timestamp(k["valid_until_ms"]) and k["valid_from_ms"]<k["valid_until_ms"],"INVALID_KEY_POLICY")
        require(isinstance(k["grants"],list) and 1<=len(k["grants"])<=128,"INVALID_GRANTS")
        grants=set()
        for g in k["grants"]:
            fields(g,GRANT)
            require(all(ident(g[x]) for x in GRANT),"INVALID_GRANT")
            grant=tuple(g[x] for x in GRANT)
            require(grant not in grants,"DUPLICATE_GRANT")
            grants.add(grant)
        keys[k["keyid"]]=(k,raw,grants)
    return keys

def validate_context(c):
    fields(c,("profile",*SCOPE,"nonce","criterion_digest","criterion_fixed_at_ms","dispatch_at_ms","window_end_ms"))
    require(c["profile"]=="aee-relying-context.v0.1","UNSUPPORTED_CONTEXT")
    require(all(ident(c[k]) for k in (*SCOPE,"nonce")) and digest(c["criterion_digest"]),"INVALID_CONTEXT_BINDING")
    require(c["observation_kind"] in ALLOWED_KINDS,"NON_AUTHORITATIVE_KIND","UNRESOLVED")
    times=[c[k] for k in ("criterion_fixed_at_ms","dispatch_at_ms","window_end_ms")]
    require(all(map(timestamp,times)) and times[0]<times[1]<=times[2],"INVALID_CRITERION_WINDOW","UNRESOLVED")

def admit(envelope_bytes, evidence_bytes, policy_bytes, context_bytes, *, policy_pin, context_pin, now_ms):
    """Pins/time MUST be supplied by the relying party, not by the evidence submitter."""
    receipt={"profile":"aee-attestation-admission.v0.1","admission":"UNRESOLVED",
             "effect_status":"UNRESOLVED","claim_ceiling":"signed_witness_statement_only",
             "production_authorized":False}
    try:
        for raw in (envelope_bytes,policy_bytes,context_bytes):
            require(isinstance(raw,bytes) and len(raw)<=MAX_JSON,"INPUT_SIZE_OR_TYPE")
        require(isinstance(evidence_bytes,bytes) and len(evidence_bytes)<=MAX_EVIDENCE,"EVIDENCE_SIZE_OR_TYPE")
        require(timestamp(now_ms),"INVALID_RELYING_CLOCK")
        require(digest(policy_pin) and sha(policy_bytes)==policy_pin,"POLICY_PIN_MISMATCH")
        require(digest(context_pin) and sha(context_bytes)==context_pin,"CONTEXT_PIN_MISMATCH")
        p,c,e=map(parse,(policy_bytes,context_bytes,envelope_bytes))
        keys=validate_policy(p);validate_context(c)
        require(p["valid_from_ms"]<=now_ms<=p["valid_until_ms"],"POLICY_NOT_CURRENT","UNRESOLVED")
        fields(e,("payloadType","payload","signatures"))
        require(e["payloadType"]==TYPE,"UNSUPPORTED_PAYLOAD_TYPE")
        require(isinstance(e["signatures"],list) and len(e["signatures"])==1,"SINGLE_SIGNATURE_REQUIRED")
        s=e["signatures"][0];fields(s,("keyid","sig"))
        require(digest(s["keyid"]),"INVALID_KEY_HINT")
        require(s["keyid"] in keys,"UNKNOWN_KEY","UNRESOLVED")
        key,raw_key,grants=keys[s["keyid"]]
        require(not key["revoked"],"KEY_REVOKED","UNRESOLVED")
        require(key["valid_from_ms"]<=now_ms<=key["valid_until_ms"],"KEY_NOT_CURRENT","UNRESOLVED")
        body=b64(e["payload"]);sig=b64(s["sig"],64)
        try: Ed25519PublicKey.from_public_bytes(raw_key).verify(sig,pae(TYPE,body))
        except (InvalidSignature,ValueError) as exc: raise Denied("SIGNATURE_INVALID") from exc
        a=parse(body)
        fields(a,("profile","policy_digest","context_digest",*SCOPE,"nonce","criterion_digest",
                  "evidence_digest","observed_at_ms","attested_at_ms","verdict"))
        require(a["profile"]=="aee-signed-witness.v0.1","UNSUPPORTED_ATTESTATION")
        require(a["policy_digest"]==policy_pin and a["context_digest"]==context_pin,"SIGNED_CONTEXT_OR_POLICY_MISMATCH")
        require(all(ident(a[k]) and a[k]==c[k] for k in (*SCOPE,"nonce")) and a["criterion_digest"]==c["criterion_digest"],
                "EXACT_BINDING_MISMATCH")
        require(tuple(a[x] for x in GRANT) in grants,"SIGNER_SCOPE_NOT_ALLOWED","UNRESOLVED")
        require(digest(a["evidence_digest"]) and a["evidence_digest"]==sha(evidence_bytes),"EVIDENCE_DIGEST_MISMATCH")
        obs,att=a["observed_at_ms"],a["attested_at_ms"]
        require(timestamp(obs) and timestamp(att),"INVALID_SIGNED_TIME")
        require(c["dispatch_at_ms"]<=obs<=c["window_end_ms"] and obs<=att<=now_ms,"OBSERVATION_TIME_INVALID","UNRESOLVED")
        require(p["valid_from_ms"]<=att<=p["valid_until_ms"] and key["valid_from_ms"]<=att<=key["valid_until_ms"],"ATTESTATION_OUTSIDE_VALIDITY","UNRESOLVED")
        require(now_ms-obs<=p["max_age_ms"],"STALE_EVIDENCE","UNRESOLVED")
        require(isinstance(a["verdict"],str) and a["verdict"] in VERDICTS,"INVALID_VERDICT")
        return {**receipt,"admission":"ADMITTED","reason":"PINNED_SIGNATURE_AND_BINDING_VALID","effect_status":a["verdict"],
                "verifier_id":key["verifier_id"],"keyid":s["keyid"],"policy_digest":policy_pin,"context_digest":context_pin,
                "evidence_digest":a["evidence_digest"],"attestation_digest":sha(body),"evaluated_at_ms":now_ms}
    except Denied as exc:
        return {**receipt,"admission":exc.status,"reason":exc.reason}

def read_bounded(path,limit):
    with Path(path).open("rb") as f: raw=f.read(limit+1)
    require(len(raw)<=limit,"INPUT_SIZE_OR_TYPE")
    return raw

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--envelope",required=True);p.add_argument("--evidence",required=True)
    p.add_argument("--policy",required=True);p.add_argument("--context",required=True)
    p.add_argument("--policy-pin",required=True);p.add_argument("--context-pin",required=True)
    a=p.parse_args()
    try:
        r=admit(read_bounded(a.envelope,MAX_JSON),read_bounded(a.evidence,MAX_EVIDENCE),read_bounded(a.policy,MAX_JSON),
            read_bounded(a.context,MAX_JSON),policy_pin=a.policy_pin,context_pin=a.context_pin,now_ms=time.time_ns()//1_000_000)
    except (Denied,OSError):
        r={"profile":"aee-attestation-admission.v0.1","admission":"REJECTED","effect_status":"UNRESOLVED",
           "production_authorized":False,"reason":"INPUT_READ_FAILED"}
    print(json.dumps(r,sort_keys=True))
    return {"ADMITTED":0,"REJECTED":1,"UNRESOLVED":2}[r["admission"]]
if __name__=="__main__": raise SystemExit(main())
