# Revocation boundary replay

A small, model-independent consumer probe for a community revocation-evidence
failure mode: removing a live witness must not turn an unestablished no-effect
claim into an established claim.

The fixture is synthetic and intentionally does not reproduce a private
implementation. It records a live post-revocation sink witness and the same
record with the witness removed.

The verifier accepts the first only when the sink is live across the stated
revocation time. The second is NOT_ESTABLISHED. This is a consumer-side replay
of a boundary case discussed in probityai/agent-evidence-vectors issues
#1050/#1051. It is not independent adoption and not a production revocation
system.

Run: python3 interop/revocation-boundary-replay/verify.py

