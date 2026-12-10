# SPP 0.1 Fixture-to-Specification Traceability

**Purpose:** map each unchanged toolkit fixture to the pinned normative text and state exactly what the case does and does not establish.

**Pinned specification:** PlaceAuth Spatial Policy Protocol, commit 4eb3aa9687211ba59921940d4a2ea097b6ff92b6, file spec/SPP-0.1.md.

The section labels in cases.json are fixture annotations. The normative references below are the actual SPP 0.1 sections and algorithm steps.

| Case | Normative reference | Expected behavior | Evidence boundary / caveat |
|---|---|---|---|
| inheritance | §3.2, §3.3, §4 steps 3–7 | Empty lobby inherits library rule; exact enter beats same-family wildcard deny. | Tests parent traversal and exact-over-wildcard at one scope. |
| nearest-deny | §4 steps 6–7 | Staff-room deny wins before parent permit. | Tests nearest matching space, not global deny precedence. |
| wildcard | §3.3, §4 steps 4–7 | dock matches movement wildcard deny. | Wildcard is limited to the same action family. |
| conditional-missing | §3.5–3.6, §4 step 8 | Missing escort and appointment returns conditional. | Conditional must block; it is not a weak permit. |
| conditional-partial | §3.4, §3.6, §4 step 8 | Preverified escort leaves appointment missing. | Synthetic grants are injected out-of-band; no credential verification is tested. |
| conditional-satisfied | §3.4, §3.6, §4 step 8 | All required grants convert conditional to permit. | Does not establish issuer trust or grant authenticity. |
| obligation-preserved | §3.5–3.6, §4 step 7, §6 | Permit output retains data.no_retention obligation. | Evaluator preserves the obligation; enforcement-point compliance is not tested. |
| unrelated-inheritance | §3.2, §4 steps 3–7 | No local sensing rule; inherits library lidar permit. | Demonstrates child override is action-specific. |
| default-deny | §4 step 9 | No matching rule returns deny. | The fixture also expects matched_space null as a comparison-profile field. |
| document-order | §4 step 6 | First of two equally specific matching rules wins (deny). | Tests order after selector and specificity filtering. |
| context-fallback | §3.4, §4 steps 4–7 | Maintenance-only child rules do not match delivery; parent permit applies. | Time is not evaluated; only the purpose selector is exercised. |
| actor-type | §3.1, §4 step 4 | Exact enter rule for delivery_robot is inapplicable; matching wildcard deny applies. | Exact specificity is considered only among rules whose selectors match. |
| actor-attributes | §3.1, §4 steps 4–7 | Quiet-mode actor matches local lidar deny. | Exercises flat attribute equality. |
| opaque-space-id | §3.2, §4 step 3 | annex/opaque follows explicit parent links to library. | Slash characters do not imply hierarchy. |
| unknown-space | §4 step 2, §6 | Unknown requested space is rejected/fails closed. | Toolkit's rejected marker is adapter-level, not an SPP wire response. |
| unsupported-version | §7 | Request version 0.9 is rejected. | Tests version rejection, not version negotiation. |
| wildcard-request | §3.3 | Request action name * is rejected; requests must be concrete. | Wildcards are policy-rule syntax only. |
| cyclic-policy | §3.2, §4 step 1 | Parent cycle is rejected before evaluation. | JSON Schema alone cannot establish graph acyclicity; semantic graph validation is required. |

## Coverage gaps

The 18 cases are a bounded fixture set, not complete SPP 0.1 coverage. They do not exhaustively test multiple roots, orphan nodes, duplicate IDs, longer cycles, all selector combinations, emergency/context attributes, purpose arrays, all action families, malformed obligations, boundary TTL values, policy/request binding, decision expiry enforcement, credential verification, signatures, revocation, transport or physical execution.

Initial generated/adversarial checks now cover actor ID, purpose arrays, emergency/context attributes, unknown parents, duplicate space IDs, and sensitivity to nearest-scope and obligation mutations. Broader generated cases should still be added in a separate research layer. The existing 18 fixtures must remain unchanged unless a separately reviewed proposal explicitly changes them.
