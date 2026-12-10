# Semantic Decisions and Open Questions

This file separates normative requirements from implementation/profile choices.

## Implemented from pinned SPP 0.1 text

1. Policy hierarchy is resolved only through explicit parent references.
2. Exactly one declared root must match root_space; all spaces must reach it; cycles and unknown parents fail closed.
3. A request must name a concrete action; wildcard is permitted only in policy rules.
4. Rule matching includes family/name, actor selectors and context selectors. Flat attribute equality is JSON-type-aware; a boolean is not treated as the number 0 or 1.
5. Only selector-matching rules participate in precedence.
6. Exact action name outranks same-family wildcard at the same space.
7. Document order breaks ties of equal specificity at a space.
8. The nearest space with a matching rule wins; parent rules are considered only if no rule matches locally.
9. No match returns deny.
10. Conditional authorization is satisfied only by grants supplied separately by a trusted adapter. Caller-supplied context strings are not treated as verified.
11. Obligations are copied into the decision. This evaluator does not claim to enforce them.

## Explicit profile choices

### Decision TTL

The decision schema requires expires_in. The normative SPP 0.1 text does not specify a default when the selected rule has no expires_in. The toolkit reference baseline emits 30 seconds. This implementation uses a configurable 30-second fallback for fixture-profile compatibility. It is not a normative SPP default.

### Optional decision fields

The implementation always emits matched_space, requires and obligations to stabilize comparison output. The decision schema permits some of these fields to be absent. Their presence or absence must not be mistaken for a universal normative requirement.

### Decision IDs and reason text

A UUID URN is generated for decision_id. Reason text is descriptive and is not used to determine the decision. Exact prose is not a semantic comparison target.

## Open questions for maintainer review

- Should SPP 0.1 normatively define a default decision TTL, or must deployments always configure one?
- Is matched_space intended to be a required conformance-profile field or an optional diagnostic?
- Should a satisfied conditional rule return an empty requires array, omit requires, or preserve the original requirement list with a separate satisfaction field?
- What is the intended behavior if a deployment cannot understand an obligation? The specification says the enforcement point must deny; the evaluator itself cannot prove enforcement.
- How should a profile distinguish malformed policy rejection from an ordinary deny decision in non-HTTP adapters?
- Are empty purpose selector arrays valid-but-never-matching or invalid policy authoring? The schema permits them; this implementation treats them as never matching.

No open question is silently resolved by copying reference evaluator behavior.

## Reference differential boundary

The pinned toolkit reference-results artifact is used only as a post-implementation differential comparator. The differential test normalizes exactly two generated fields: decision_id and evaluated_at. It does not treat reference output as normative truth; any disagreement must be reviewed against the pinned SPP text. Full field parity is a tested interoperability result for this fixture set, not certification.
