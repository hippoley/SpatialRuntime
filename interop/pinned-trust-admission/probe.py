"""Run original AEE counterexamples and real crypto/SQLite admission controls."""
import argparse, base64, copy, hashlib, importlib.util, json, pathlib, sqlite3, subprocess, sys, tempfile, time
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, PublicFormat, NoEncryption
from admission import admit, sha, pae, TYPE

OLD_PIN="d82d3b492a23cbac34a28a78da167d9acb8f7d3f"

def j(o): return json.dumps(o,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def b64(b): return base64.b64encode(b).decode()
def key_entry(k,name,now):
    raw=k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
    return dict(keyid=sha(raw),public_key=b64(raw),verifier_id=name,valid_from_ms=now-10000,valid_until_ms=now+10000,
                revoked=False,grants=[dict(effect_domain="local-db",source_id="Witness-A",observation_kind="durable_state")])

def envelope(a,key,keyid,raw=None,sign_type=TYPE,signature=None):
    body=j(a) if raw is None else raw
    sig=key.sign(pae(sign_type,body)) if signature is None else signature
    return dict(payloadType=sign_type,payload=b64(body),signatures=[dict(keyid=keyid,sig=b64(sig))])

def main():
    p=argparse.ArgumentParser();p.add_argument("old",type=pathlib.Path);p.add_argument("out",type=pathlib.Path)
    args=p.parse_args()
    b=args.old.read_bytes()
    assert hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==OLD_PIN
    spec=importlib.util.spec_from_file_location("aee",args.old);old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    key=Ed25519PrivateKey.generate();other=Ed25519PrivateKey.generate()
    now=time.time_ns()//1_000_000
    k=key_entry(key,"local-witness",now);other_k=key_entry(other,"unknown-witness",now)
    policy=dict(profile="aee-pinned-trust.v0.1",valid_from_ms=now-10000,valid_until_ms=now+10000,max_age_ms=5000,keys=[k])
    ctx=dict(profile="aee-relying-context.v0.1",logical_effect_id="Effect-A",attempt_id="Attempt-A",evidence_id="Evidence-A",
             effect_domain="local-db",source_id="Witness-A",observation_kind="durable_state",nonce="nonce-test-attempt-A",
             criterion_digest=sha(b"SQLite row id=1 has state=committed"),
             criterion_fixed_at_ms=now-4000,dispatch_at_ms=now-3000,window_end_ms=now+3000)
    with tempfile.TemporaryDirectory() as td:
        root=pathlib.Path(td);db=root/"effect.sqlite"
        with sqlite3.connect(db) as con:
            con.execute("create table effect(id integer primary key,state text not null)")
            con.execute("insert into effect values(1,'committed')")
        # Separate process and read-only connection: actual persisted readback, not a model assertion.
        witness=subprocess.run([sys.executable,"-c",
          "import sqlite3,sys,json; c=sqlite3.connect('file:'+sys.argv[1]+'?mode=ro',uri=True); print(json.dumps({'row':c.execute('select id,state from effect where id=1').fetchone()},sort_keys=True,separators=(',',':')))",str(db)],capture_output=True,check=True)
        evidence=witness.stdout; assert json.loads(evidence)=={"row":[1,"committed"]}
        # Use timestamps from caller's local clock, positive fixture criterion declared before dispatch.
        obs=time.time_ns()//1_000_000
        at=dict(profile="aee-signed-witness.v0.1",policy_digest=sha(j(policy)),context_digest=sha(j(ctx)),
                **{x:ctx[x] for x in ("logical_effect_id","attempt_id","evidence_id","effect_domain","source_id","observation_kind","nonce","criterion_digest")},
                evidence_digest=sha(evidence),observed_at_ms=obs,attested_at_ms=obs,verdict="CONFIRMED")
        clock=obs+1
        # Actual independent crypto implementation invocation. OpenSSL produces the DSSE signature.
        priv=root/"ephemeral.pem";priv.write_bytes(key.private_bytes(Encoding.PEM,PrivateFormat.PKCS8,NoEncryption()));priv.chmod(0o600)
        msg=root/"pae.bin";msg.write_bytes(pae(TYPE,j(at)));sigpath=root/"sig.bin"
        subprocess.run(["openssl","pkeyutl","-sign","-rawin","-inkey",str(priv),"-in",str(msg),"-out",str(sigpath)],check=True,capture_output=True)
        openssl_env=envelope(at,key,k["keyid"],signature=sigpath.read_bytes())
        cases={}
        def run(label,expected,reason,*,a=None,env=None,ev=evidence,p=None,c=None,pp=None,cp=None,n=clock):
            a=at if a is None else a;p=policy if p is None else p;c=ctx if c is None else c
            pb=j(p);cb=j(c)
            if env is None: env=envelope(a,key,k["keyid"])
            r=admit(env if isinstance(env,bytes) else j(env),ev,pb,cb,policy_pin=sha(pb) if pp is None else pp,
                    context_pin=sha(cb) if cp is None else cp,now_ms=n)
            assert (r["admission"],r["reason"])==(expected,reason),(label,r)
            assert r["production_authorized"] is False
            if expected!="ADMITTED": assert r["effect_status"]=="UNRESOLVED"
            cases[label]={x:r[x] for x in ("admission","reason","effect_status","production_authorized")}
            return r
        ok=run("sqlite_readback_openssl_signature","ADMITTED","PINNED_SIGNATURE_AND_BINDING_VALID",env=openssl_env)
        assert ok["effect_status"]=="CONFIRMED"
        run("signed_negative","ADMITTED","PINNED_SIGNATURE_AND_BINDING_VALID",a={**at,"verdict":"CONTRADICTED"})
        run("signed_unknown","ADMITTED","PINNED_SIGNATURE_AND_BINDING_VALID",a={**at,"verdict":"UNRESOLVED"})
        run("self_signed_unknown_key","UNRESOLVED","UNKNOWN_KEY",env=envelope(at,other,other_k["keyid"]))
        run("forged_key_hint","REJECTED","SIGNATURE_INVALID",env=envelope(at,other,k["keyid"]))
        run("payload_tamper","REJECTED","SIGNATURE_INVALID",env={**openssl_env,"payload":b64(j({**at,"verdict":"CONTRADICTED"}))})
        run("raw_evidence_tamper","REJECTED","EVIDENCE_DIGEST_MISMATCH",ev=evidence+b" ")
        run("wrong_type","REJECTED","UNSUPPORTED_PAYLOAD_TYPE",env=envelope(at,key,k["keyid"],sign_type="application/vnd.other+json"))
        run("unsigned_registry_payload","REJECTED","UNEXPECTED_OR_MISSING_FIELDS",env={"verified_evidence":[at]})
        run("duplicate_json_key_envelope","REJECTED","DUPLICATE_JSON_KEY",env=j(openssl_env)[:-1]+b',"payload":"x"}')
        run("duplicate_json_key_signed","REJECTED","DUPLICATE_JSON_KEY",env=envelope(at,key,k["keyid"],raw=j(at)[:-1]+b',"verdict":"CONFIRMED"}'))
        run("unsigned_extra_key","REJECTED","UNEXPECTED_OR_MISSING_FIELDS",env={**openssl_env,"public_key":k["public_key"]})
        run("empty_signatures","REJECTED","SINGLE_SIGNATURE_REQUIRED",env={**openssl_env,"signatures":[]})
        run("noncanonical_signature","REJECTED","INVALID_BASE64",env={**openssl_env,"signatures":[{"keyid":k["keyid"],"sig":"!"}]})
        for name,field,val in [("casefold-effect","logical_effect_id","effect-a"),("casefold-source","source_id","witness-a"),
                              ("wrong-attempt","attempt_id","Attempt-B"),("wrong-evidence-id","evidence_id","Evidence-B"),
                              ("wrong-nonce","nonce","nonce-other"),("wrong-criterion","criterion_digest",sha(b"new criterion"))]:
            run(name,"REJECTED","EXACT_BINDING_MISMATCH",a={**at,field:val})
        run("policy_self_replacement","REJECTED","POLICY_PIN_MISMATCH",p={**policy,"keys":[other_k]},pp=sha(j(policy)))
        run("context_self_replacement","REJECTED","CONTEXT_PIN_MISMATCH",c={**ctx,"attempt_id":"Attempt-B"},cp=sha(j(ctx)))
        run("replay_different_context","REJECTED","SIGNED_CONTEXT_OR_POLICY_MISMATCH",c={**ctx,"attempt_id":"Attempt-B"})
        revoked={**k,"revoked":True}
        run("revoked-key","UNRESOLVED","KEY_REVOKED",p={**policy,"keys":[revoked]})
        run("duplicate-key-valid-first","REJECTED","DUPLICATE_KEY",p={**policy,"keys":[k,revoked]})
        run("duplicate-key-revoked-first","REJECTED","DUPLICATE_KEY",p={**policy,"keys":[revoked,k]})
        run("expired-policy","UNRESOLVED","POLICY_NOT_CURRENT",n=policy["valid_until_ms"]+1)
        run("expired-key","UNRESOLVED","KEY_NOT_CURRENT",p={**policy,"keys":[{**k,"valid_until_ms":clock-1}]})
        restricted={**policy,"keys":[{**k,"grants":[dict(effect_domain="other",source_id="Witness-A",observation_kind="durable_state")]}]}
        run("unauthorized-scope","UNRESOLVED","SIGNER_SCOPE_NOT_ALLOWED",p=restricted,a={**at,"policy_digest":sha(j(restricted))})
        c_bad={**ctx,"criterion_fixed_at_ms":ctx["dispatch_at_ms"]}
        run("criterion-fixed-after-dispatch","UNRESOLVED","INVALID_CRITERION_WINDOW",c=c_bad)
        run("stale","UNRESOLVED","STALE_EVIDENCE",n=obs+policy["max_age_ms"]+1)
        run("pre-dispatch-observation","UNRESOLVED","OBSERVATION_TIME_INVALID",a={**at,"observed_at_ms":ctx["dispatch_at_ms"]-1})
        run("future-attested","UNRESOLVED","OBSERVATION_TIME_INVALID",a={**at,"attested_at_ms":clock+1})
        run("invalid-boolean-time","REJECTED","INVALID_SIGNED_TIME",a={**at,"observed_at_ms":True})
        run("unsupported-verdict","REJECTED","INVALID_VERDICT",a={**at,"verdict":"EXECUTED"})
        run("untrusted-kind","UNRESOLVED","NON_AUTHORITATIVE_KIND",c={**ctx,"observation_kind":"transport_ack"})
        # CLI test uses wall clock of this actual run and protected caller-supplied pins.
        paths={}
        for name,raw in [("envelope",j(openssl_env)),("evidence",evidence),("policy",j(policy)),("context",j(ctx))]:
            path=root/name;path.write_bytes(raw);paths[name]=path
        cli=[sys.executable,str(pathlib.Path(__file__).with_name("admission.py"))]
        for name,path in paths.items(): cli.extend(["--"+name,str(path)])
        cli.extend(["--policy-pin",sha(j(policy)),"--context-pin",sha(j(ctx))])
        proc=subprocess.run(cli,capture_output=True,text=True,check=False)
        assert proc.returncode==0 and json.loads(proc.stdout)["admission"]=="ADMITTED",(proc.returncode,proc.stdout,proc.stderr)
        # Legacy comparison, expected given trust assumptions; not a claim of unauthenticated access to deployed registries.
        claim={x:at[x] for x in ("logical_effect_id","attempt_id","evidence_id","evidence_digest","effect_domain","source_id","observation_kind","verdict")}
        row={**claim,"verifier_id":"self-asserted","trust":"verified","invalidation":"valid","observed_after_attempt":True,"fresh":True}
        bad={**row,"invalidation":"revoked"}
        legacy={}
        for label,cl,records,expected in [
            ("self_asserted_registry",claim,[row],"CONFIRMED"),
            ("casefold_effect",{**claim,"logical_effect_id":"effect-a"},[row],"CONFIRMED"),
            ("casefold_source",{**claim,"source_id":"witness-a"},[row],"CONFIRMED"),
            ("valid_then_revoked",claim,[row,bad],"CONFIRMED"),
            ("revoked_then_valid",claim,[bad,row],"UNRESOLVED")]:
            outcome=old.evaluate_observation(cl,{"verified_evidence":records})
            assert outcome["status"]==expected
            legacy[label]=outcome["status"]
        out={"scope":"local SQLite readback and bounded single-witness attestation; all keys ephemeral, no independent organization or physical effect",
             "old_source_git_blob":OLD_PIN,"sqlite_observed_row":[1,"committed"],"openssl_signature_verified":True,
             "wall_clock_cli_exit":proc.returncode,"legacy_cases":legacy,"candidate_cases":cases,
             "candidate_counts":{status:sum(v["admission"]==status for v in cases.values()) for status in ("ADMITTED","REJECTED","UNRESOLVED")},
             "production_authorized":False}
        args.out.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n")
        print(json.dumps({"cases":len(cases),"counts":out["candidate_counts"],"legacy":legacy,"CLI":proc.returncode},indent=2))
if __name__=="__main__":main()
