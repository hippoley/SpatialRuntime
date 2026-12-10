# Independent SPP 0.1 Evaluator

**Status:** research prototype; initial fixture parity tested locally. Not a certification implementation.

This is an independently authored SPP 0.1 evaluator maintained in the SpatialRuntime. It supports PlaceAuth's open research in Issue #3. The implementation is derived from the pinned normative SPP specification and does not import, wrap, translate, or copy the PlaceAuth reference evaluator.

## Pinned inputs

| Asset | Revision |
|---|---|
| Spatial Policy Protocol | 4eb3aa9687211ba59921940d4a2ea097b6ff92b6 |
| SPP Conformance Toolkit | 7003a19e67d3e8398382ee6f2c6e570aa1124fa5 |
| Fixture suite | 0.1.0; 18 cases |
| JSON Schemas | protocol commit above |

The fixture JSON files are retained unchanged from the pinned toolkit. The three JSON Schemas are retained unchanged from the pinned protocol repository. See PROVENANCE.json for source paths and Git blob identifiers.

## Run

Python 3.11 or newer:

    python -m pip install -r interop/spp-independent-evaluator/requirements.txt
    python -m unittest discover -s interop/spp-independent-evaluator/tests -v

Run from the repository root. The evaluator validates policy, request and decision objects against the pinned Draft 2020-12 schemas, then performs additional semantic checks for root uniqueness, parent references, acyclic hierarchy and root connectivity.

## Evaluation behavior

- Resolve hierarchy only through explicit parent links; space IDs are opaque strings.
- Walk from the requested space toward the root.
- At each space, discard rules whose action, actor or context selectors do not match.
- Prefer exact action names over same-family wildcard rules at the same space.
- Preserve document order for equally specific matching rules.
- Stop at the first matching space.
- Return deny when no rule matches.
- A conditional rule remains non-permitting until all required grants are supplied through the separate trusted verified_authorizations argument.
- Preserve obligations in the decision. This evaluator does not execute or enforce them.

The evaluator never trusts strings in request context as verified authorization evidence. A deployment adapter must verify credentials or grants before supplying them.

## Important profile boundary: decision TTL

SPP 0.1 requires a decision expiry, but the pinned normative text does not define a default TTL when a matching policy rule omits expires_in. The existing toolkit reference baseline emits 30 seconds in those cases. This prototype uses a configurable 30-second compatibility default so the fixture profile can be compared. This is an implementation/profile choice, not a claim that SPP normatively mandates 30 seconds.

Likewise, matched_space, empty requires, and empty obligations are emitted for stable fixture comparison even where the decision schema makes some of those fields optional.

## Initial verification

The initial test run covers all 18 pinned cases plus additional checks for caller-supplied authorization strings, selector fallback, nearest-scope and document-order behavior, opaque space IDs, obligation preservation, configurable TTL, invalid parent graphs and a generated 40-level hierarchy. A separate differential test compares every output field against the pinned reference-results artifact, normalizing only generated decision_id and evaluated_at values.

The branch workflow runs compilation, unit tests and the full-field differential report. It uploads the machine-readable report as a 30-day GitHub Actions artifact. The report records pinned revisions, SHA-256 inputs, exact normalization and per-case differences.

## Non-goals and limitations

This prototype does not implement identity proofing, credential verification, signatures, authorization issuer trust, revocation distribution, transport authentication, policy discovery, geometry, robot control, audit storage or enforcement-point obligation execution. It is not a safety certification, complete conformance claim or production deployment component.

Cross-implementation agreement is evidence of interoperability for the tested profile; it does not independently prove normative correctness. Disagreements must be reviewed against the specification, not automatically resolved in favor of either implementation.
