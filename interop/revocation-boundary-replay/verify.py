#!/usr/bin/env python3
"""Offline, source-neutral replay of the revocation evidence monotonicity gate."""

from __future__ import annotations
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "fixture.json"

def digest(value: object) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()

def evaluate(evidence: dict) -> dict:
    """Missing witness can never establish the no-effect claim."""
    claim = {"claim": "no_effect_after_revocation", "verdict": "NOT_ESTABLISHED",
             "reason": "missing_live_sink_witness"}
    witness = evidence.get("sink_witness")
    if not isinstance(witness, dict):
        return claim
    if witness.get("live_across_revocation") is not True:
        return claim
    if witness.get("observed_effects_after_revocation") != 0:
        return {**claim, "reason": "effect_observed_after_revocation"}
    return {"claim": claim["claim"], "verdict": "ESTABLISHED",
            "reason": "live_sink_witness_and_zero_effects"}

def main() -> int:
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    full = evaluate(fixture["with_live_witness"])
    reduced = evaluate(fixture["without_witness"])
    full_established = full["verdict"] == "ESTABLISHED"
    reduced_established = reduced["verdict"] == "ESTABLISHED"
    checks = {
        "full_evidence_established": full_established,
        "reduced_evidence_not_established": not reduced_established,
        "removing_evidence_never_strengthens_claim": not reduced_established or full_established,
        "distinct_input_digests": digest(fixture["with_live_witness"]) != digest(fixture["without_witness"]),
    }
    result = {
        "profile": "revocation-evidence-monotonicity.v0.1",
        "result": "PASS" if all(checks.values()) else "FAIL",
        "checks": checks, "full": full, "reduced": reduced,
        "fixture_sha256": hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
        "scope": "synthetic offline consumer probe; not production or independent adoption",
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["result"] == "PASS" else 1

if __name__ == "__main__":
    raise SystemExit(main())

