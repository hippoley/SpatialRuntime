# Pinned-trust AEE attestation admission (research v0.1)

2026-12-17. Work package: admit an effect witness statement only when a relying
party's separately pinned policy and execution context permit the exact signed
evidence. This is a local, bounded admission rail, not a replacement for the
released Conformance Action or a claim of physical effect truth.

## Baseline and gap

[AEE v0.2 profile](https://github.com/hippoley/SpatialRuntime/blob/3f1ad351bb4b12f2cff6a3943e2e7f61e0e78650/interop/agent-effect-authority/evidence-profile.v0.2.json)
already requires a protected external trust registry. This work does not change
that contract. The [current evaluator](https://github.com/hippoley/SpatialRuntime/blob/3f1ad351bb4b12f2cff6a3943e2e7f61e0e78650/interop/agent-effect-authority/verify_effect_observation_v02.py)
was run at Git blob d82d3b492a23cbac34a28a78da167d9acb8f7d3f.

Observed behavior: a supplied registry row marked verified is accepted (consistent
with the assumed protected-registry boundary). In addition, despite the profile
requiring exact matches, lowercased matching lets case-distinct effect/source
identities resolve; duplicate matching valid/revoked rows change the outcome when
reordered. Nothing here establishes exploitability in an actual downstream
deployment.

## Admission contract

- Caller protects the SHA-256 pins of the **exact raw bytes** of both policy
  and execution context, and supplies a trusted evaluation clock. The policy
  explicitly grants one Ed25519 verifier key domain/source/observation-kind scope.
- A witness signs the raw statement bytes using the
  [DSSE pre-authentication encoding](https://github.com/dsse-lf/dsse/blob/master/protocol.md)
  and a dedicated payload type. The Python cryptography library performs Ed25519
  verification; no cryptographic primitive is reimplemented. Only a strict
  single-signature subset is supported. The key hint never supplies a key.
- The signed statement binds the pinned policy/context digests, exact case-sensitive
  effect/attempt/evidence/source identity, nonce, criterion digest, actual raw
  evidence SHA-256, observation and attestation times, and reported verdict.
- The relying party's context includes criterion-fix, dispatch and observation
  deadline. The policy supplies key validity, revocation and freshness. Malformed,
  contradictory duplicate policy key entries, unsupported types, out-of-scope
  signers and stale/mismatched evidence cannot resolve the effect.
- Exit codes: 0 ADMITTED (a signed witness claim, including CONTRADICTED or
  UNRESOLVED), 1 REJECTED (invalid input/signature/binding), 2 UNRESOLVED
  (insufficient trust, timing, or scope). **No exit code authorizes production.**
  All receipts say production_authorized=false.

Run as a CLI (no generated demo policies accepted by default):

```sh
python3 admission.py --envelope statement.dsse.json --evidence readback.json \
  --policy protected-policy.json --context protected-context.json \
  --policy-pin "$TRUSTED_POLICY_SHA256" --context-pin "$TRUSTED_CONTEXT_SHA256"
```

Pins have form sha256: followed by 64 lowercase hex digits. Inject them from a
protected control plane, never compute them from untrusted PR/sender-supplied
files at admission time. Policy and context JSON structures are exercised in
probe.py; this research version is deliberately strict about fields and types.

## Reproduction and actual evidence

Python 3.12, cryptography 50.0.0 (tested dependency), OpenSSL 3.5.10, SQLite.
Obtain the pinned SpatialRuntime checkout; tests are offline after installation.

```sh
python3 -m pip install -r requirements.txt
git clone https://github.com/hippoley/SpatialRuntime.git spatial
git -C spatial checkout 3f1ad351bb4b12f2cff6a3943e2e7f61e0e78650
python3 probe.py spatial/interop/agent-effect-authority/verify_effect_observation_v02.py rerun.json
cmp results.json rerun.json
sha256sum -c SHA256SUMS
```

The probe checks the original evaluator blob, writes a SQLite record, closes the
writer, reads actual persisted state via a separate read-only process, signs the
exact DSSE bytes with OpenSSL using an ephemeral Ed25519 key and verifies them
using Python cryptography. Test timestamps for the pre-fixed criterion, dispatch
and window are controlled relative to the local clock; the actual readback and
signature are real. The CLI also runs using its wall clock. The ephemeral private
keys stay inside temporary local test directories; no deployed keys are used.

- 5 baseline observations reproduced.
- 36 candidate controls matched their expected status: 3 ADMITTED, 23 REJECTED,
  10 UNRESOLVED. The 3 admitted statements deliberately include validly signed
  CONFIRMED, CONTRADICTED and UNRESOLVED verdicts, some using the same evidence,
  to show that authenticity is not semantic truth.
- Two runs produced identical result summaries, no raw private keys or unstable
  timestamps persisted. A passing CLI only verifies the selected admission
  contract; it does not authorize release or prove the reported claim true.

## RSI / remaining boundaries

Closed: reproducible local single-witness admission, exact identity binding,
crypto verification and fail-closed policy constraints. The new code is separate
and does not alter the published v0.2 behavior.

Open: managing policy pin distribution and monotonic policy revocation/rollback
in a real control plane; signer/producer organizational independence; evidence
semantic validation; multi-signer conflict aggregation; prevention of repeated
consumption within the same attempt (a nonce binds context but is not a durable
replay ledger); trusted external timestamps and physical outcome measurement;
dependency supply-chain hardening and production threat assessment. Policy/key
validity and observation timing are checked against caller time and signed witness
claims; they are not trusted timestamps. A malicious actor who controls both
caller pins or the witness key can issue misleading statements. Local subprocess
separation is not a hostile-tenant isolation boundary.

This prototype has no Action wiring, release authorization or independent
third-party consumer evidence. Do not use it as a physical-completion or
production gate. Integrate only after the relying-party control plane and
conflict/coverage semantics are independently verified.
