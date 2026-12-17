"""Synthetic presentation translator; never a verifier of real observations."""

import hashlib
import json
import re

CONTRACT = "https://probityai.github.io/agent-evidence-vectors/predicate/v1/physical-completion"
HEX = re.compile(r"sha256:[0-9a-f]{64}")

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()

def digest(value):
    return "sha256:" + hashlib.sha256(canonical(value)).hexdigest()

def _digest_valid(value):
    return isinstance(value, str) and HEX.fullmatch(value) is not None

def _text(value):
    return isinstance(value, str) and bool(value.strip()) and value == value.strip()

def _integer(value):
    return type(value) is int

def native_projection(presentation, evaluator):
    """Naive-but-type-safe translation of the *given fixture facts* into AEE.
    
    Intentionally does not invent production trust. Registry row and IDs are
    synthetic lab inputs only; AEE itself expects a separate trusted registry.
    """
    obs = presentation.get("observation")
    if not isinstance(obs, dict):
        return {"status":"UNRESOLVED", "reason":"NO_OBSERVATION"}
    trust = presentation.get("trust", {})
    receipt = presentation.get("receipt", {})
    when, observed, cutoff = (receipt.get("dispatchedAtMs"), obs.get("observedAtMs"), obs.get("windowEndMs"))
    sequence = all(map(_integer, (when, observed, cutoff)))
    outcome = obs.get("criterionMet")
    witness = obs.get("witness")
    known = outcome is True or outcome is False
    claim = {
        "logical_effect_id": "synthetic-effect:"+digest(presentation),
        "attempt_id":"synthetic-attempt:"+digest(presentation),
        "evidence_id":"synthetic-witness:"+digest(obs),
        "evidence_digest":digest(obs),
        "effect_domain":"physical",
        "source_id":witness if _text(witness) else "",
        "observation_kind":"state_readback",
        "verdict":"CONFIRMED" if outcome is True else "CONTRADICTED" if outcome is False else "UNRESOLVED",
    }
    acceptable = trust.get("witnessesTrustedForPurpose", [])
    eligible = (obs.get("authenticated") is True and obs.get("boundToAction") is True
                and _text(witness) and isinstance(acceptable, list) and witness in acceptable and known)
    registry = {"verified_evidence": [{
        **claim, "verifier_id":"synthetic-corpus-assumption", "trust":"verified", "invalidation":"valid",
        "observed_after_attempt": sequence and observed >= when,
        "fresh": sequence and observed <= cutoff,
    }] if eligible else []}
    return evaluator(claim, registry)

def derive(record, evaluator):
    """Generate a proposal-level result without consulting the supplied result."""
    def answer(status, reason, **extra):
        return {"physicalCompletion":status, "reason":reason, **extra}
    if not isinstance(record, dict) or record.get("contractId") != CONTRACT or record.get("intent") != "PHYSICAL_COMPLETION":
        return {"admission":"UNRESOLVED", "reason":"UNSUPPORTED_ENVELOPE"}
    p = record.get("presented")
    if not isinstance(p, dict):
        return {"admission":"UNRESOLVED", "reason":"MALFORMED_PRESENTATION"}
    receipt, trust = p.get("receipt"), p.get("trust")
    if not isinstance(receipt, dict) or not isinstance(trust, dict) or receipt.get("valid") is not True:
        return {"admission":"UNRESOLVED", "reason":"MALFORMED_RECEIPT_OR_TRUST"}
    obs = p.get("observation")
    if obs is None:
        return answer("NOT_PROVIDED", "NO_OBSERVATION")
    if not isinstance(obs, dict):
        return answer("INDETERMINATE", "MALFORMED_OBSERVATION")
    if obs.get("authenticated") is not True or obs.get("boundToAction") is not True:
        return answer("NOT_PROVIDED", "NO_ADMISSIBLE_OBSERVATION")
    # These are fixture declarations, not cryptographic verification.
    witness = obs.get("witness")
    acceptable = trust.get("witnessesTrustedForPurpose")
    if not _text(witness) or not isinstance(acceptable, list) or witness not in acceptable:
        return answer("INDETERMINATE", "WITNESS_NOT_TRUSTED")
    config = trust.get("configuration")
    if not _digest_valid(config) or not _digest_valid(obs.get("criterionDigest")):
        return answer("INDETERMINATE", "MISSING_DIGEST_BINDING")
    when, fixed, observed, cutoff = (receipt.get("dispatchedAtMs"), obs.get("criterionFixedAtMs"), obs.get("observedAtMs"), obs.get("windowEndMs"))
    if not all(map(_integer, (when, fixed, observed, cutoff))) or not (fixed < when <= observed <= cutoff):
        return answer("INDETERMINATE", "CRITERION_OR_WINDOW")
    if obs.get("criterionMet") is not True and obs.get("criterionMet") is not False:
        return answer("INDETERMINATE", "CRITERION_UNKNOWN")
    if obs.get("method") != "state-readback":
        return answer("INDETERMINATE", "UNSUPPORTED_METHOD")
    outcome = native_projection(p, evaluator)
    status = outcome["status"]
    if status not in ("CONFIRMED", "CONTRADICTED"):
        return answer("INDETERMINATE", "AEE_UNRESOLVED")
    # Preserve conflicting claims, rather than letting the witness erase the
    # controller, or controller success erase a witnessed unmet criterion.
    ctrl = p.get("controllerOutcome")
    met = status == "CONFIRMED"
    if ctrl is not None:
        if not isinstance(ctrl, dict) or ctrl.get("authenticated") is not True or ctrl.get("status") not in ("succeeded","failed"):
            return answer("INDETERMINATE", "CONTROLLER_NOT_ADMISSIBLE")
        if (ctrl["status"] == "succeeded") != met:
            return answer("CONFLICT","CONTROLLER_WITNESS_DISAGREE",
                vocabulary="physical-completion/v1",
                claims=[{"source":"controller","says":ctrl["status"]},
                        {"source":"witness","says":met,"witness":witness}])
    if met:
        return answer("PROVEN_TO_POLICY","WITNESS_FIXTURE_MEETS_CRITERION",trustConfiguration=config)
    return answer("NOT_SATISFIED","WITNESS_FIXTURE_REPORTS_UNMET")
