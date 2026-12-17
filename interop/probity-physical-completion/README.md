# Physical-completion × AEE v0.2: proposal-level differential

2026-12-17. Scope: a synthetic corpus interoperability experiment, not a production
verifier or independent physical observation.

## Work package

User story: a relying party importing a presentation must not turn controller
success, an absent observation, a criterion fixed after dispatch, or contradictory
witness claims into an unjustified physical completion assertion.

Source: [probityai/agent-evidence-vectors physical-completion/v1](https://github.com/probityai/agent-evidence-vectors/tree/8cf24fc2a49475eab0d296538d3c6b1950cffec7/corpora/vectors-physical-completion).
The corpus cites hippoley's [Issue #80](https://github.com/probityai/agent-evidence-vectors/issues/80)
as its starting point, but the cases and reader are maintained upstream. All
48 cases are synthetic; they do not demonstrate an external consumer of SpatialRuntime.
The 14 ambiguous records concern proposed artifact-field rules, not established
violations of the IETF individual Internet-Draft. The seven result values are the
corpus vocabulary, not all tokens standardized by that draft.

Baseline: [SpatialRuntime AEE v0.2](https://github.com/hippoley/SpatialRuntime/blob/3f1ad351bb4b12f2cff6a3943e2e7f61e0e78650/interop/agent-effect-authority/verify_effect_observation_v02.py).
AEE expects a trusted registry from the relying party; our fixture translator
constructs registry rows **only from the assumed facts inside synthetic test
presentations**. No caller-supplied observation may bootstrap a real trust registry.

## Reproduce

Python 3.12, standard library. Obtain the two pinned checkouts; no network is
needed during the test itself. This repository does not redistribute the upstream
corpus or its implementation.

```sh
git clone https://github.com/probityai/agent-evidence-vectors.git probity
git -C probity checkout 8cf24fc2a49475eab0d296538d3c6b1950cffec7
git clone https://github.com/hippoley/SpatialRuntime.git spatial
git -C spatial checkout 3f1ad351bb4b12f2cff6a3943e2e7f61e0e78650
python3 probe.py probity spatial/interop/agent-effect-authority/verify_effect_observation_v02.py rerun.json
cmp results.json rerun.json
sha256sum -c SHA256SUMS
```

`inputs.lock.json` records 55 exact Git blob IDs checked before the code runs,
including all 48 case records, manifest, original upstream reader dependencies,
and the original AEE implementation. The native corpus runner additionally checks
its own manifest and expected answers. The adapter does not read the case's
`result` or ID to produce its answer. The probe removes both before invoking it.

## Results

- Upstream reader: 48/48, original labels 17 conformant / 17 nonconformant /
  14 ambiguous. These are judgments about supplied *verifier results*, not
  physical outcome ground truth.
- Candidate presentation producer: 46 valid-envelope records produce a result
  matching the corpus proposal's owed value and judged conformant by the original
  reader. Two missing/incorrect contract identifiers abstain. These are
  19 distinct valid presentations, not 46 independent physical experiments.
- Eight additional local negative/type-boundary controls pass.
- Two runs produce byte-identical summaries.

A direct but incomplete AEE translation disagrees with a conservative three-state
projection of the proposal on 3/19 distinct presentations:

| Presentation | Direct projection of AEE | Candidate corpus result |
|---|---|---|
| Criterion fixed after dispatch | CONFIRMED | INDETERMINATE |
| Controller success / witness says unmet | CONTRADICTED | CONFLICT |
| Controller failure / witness says met | CONFIRMED | CONFLICT |

This is a **translation deficiency**, not a claim that the original AEE verifier
is defective. The direct translation does not represent pre-fixed criteria or
controller/witness disagreement. The candidate validates criterion timing,
observation window, strict boolean facts, purpose trust and digest shape, and
retains both conflicting claims. The existing three-state decision should receive
UNRESOLVED for conflicts or absence, while diagnostic detail should keep
CONFLICT, NOT_PROVIDED and INDETERMINATE separate.

## RSI and closure

Closed: repeatable reproduction and synthetic semantic mapping work package.
Open: actual signature/key validation, independently configured trust, authenticated
action/attempt binding, canonical byte-object identity, witness independence,
appropriate physical criterion, real consumer approval/release policy, and
GitHub Actions evidence from an unaffiliated consuming repository. The adapter is
deliberately bounded to the fixture dialect; it does not implement the upstream
judge, full schema checking or a production verifier. Do not deploy it as a
release gate; all production decisions in the experiment remain UNRESOLVED.
