# Conformance Release Lifecycle

SpatialRuntime conformance is consumed by CI and evidence workflows, so release semantics must be stricter than package marketing versions.

## Tag namespace

Stable conformance releases use:

```text
conformance-vMAJOR.MINOR.PATCH
```

Examples:

- `conformance-v0.1.0`
- `conformance-v0.1.1`
- `conformance-v1.0.0`

The Python package version is a separate product lane and does not define the conformance contract version.

## Compatibility rules

- **PATCH**: bug fix or verifier hardening that does not intentionally change a previously valid evidence envelope into a different semantic class except to fix an explicitly documented correctness defect.
- **MINOR**: additive mode/profile/input/output capability; existing pinned modes remain usable.
- **MAJOR**: intentional breaking change to a public mode, result semantics, required evidence, or Action input/output contract.

Profiles keep their own version identifiers. A release tag is a distribution snapshot that pins a compatible set of profiles and the neutral Action.

## Stable-release requirements

A conformance release may be tagged only when:

1. `interop/conformance/verify_catalog.py` passes;
2. the external-results registry validator passes;
3. repository CI is green on supported Python versions;
4. every included public mode appears in the machine-readable catalog;
5. PASS / UNRESOLVED / FAIL semantics are unchanged or migration notes are provided;
6. compatibility aliases retained by the release are listed;
7. the release manifest records the exact Git commit;
8. any semantic maturity claim is supported by `interop/conformance-maturity.v0.1.json`.

A profile may remain `experimental` inside a release. Release packaging does not promote semantic maturity.

## Deprecation

A public mode is never silently removed.

For a deprecated mode:

1. mark it `deprecated` in maturity metadata;
2. add migration guidance to `CHANGELOG.md`;
3. keep the compatibility path for at least one MINOR release after the deprecation notice;
4. remove only in the next MAJOR release or later.

Security/correctness exceptions may fail closed immediately, but the changelog must identify the previous unsafe behavior and the replacement path.

## Pinning

Consumers SHOULD pin an immutable conformance tag for released snapshots. Use an exact commit SHA only for evidence that predates a release or intentionally targets another historical revision. Pinning `main` is not reproducible evidence.

## Current state

The first release is published:

- tag: `conformance-v0.1.0`
- commit: `6d8e0d4a5c9c665e10dad853ab6aadc280db6b55`
- release page: `SpatialRuntime Conformance v0.1.0`
- release asset: `conformance-release.json`
- release workflow run: `37878503867`

The annotated tag contains the exact release manifest. The public Release page carries the same manifest as an asset. This closes AD-03 at the distribution/pinning layer; it does not promote profile semantic maturity or prove unrelated adoption.

## Current published v0.2.0 distribution

`conformance-v0.2.0` is now an [actual public Release](https://github.com/hippoley/SpatialRuntime/releases/tag/conformance-v0.2.0) with immutable annotated tag pointing to `8668ba93ad689fea5957de46d98cd138d8ac7865`. The released manifest has SHA-256 `25ed96cb44c66d2d62f3372ac663ffd3e6d3f41fb21a4024e31f169eac047e13`. The explicit issue-comment publication run [45967018782](https://github.com/hippoley/SpatialRuntime/actions/runs/45967018782) and published-tag three-state Action consumer run [45967304233](https://github.com/hippoley/SpatialRuntime/actions/runs/45967304233) succeeded. Existing `conformance-v0.1.0` remains an immutable historical distribution. New consumers should pin `conformance-v0.2.0`, not floating `main`. No release result establishes physical effects or unrelated adoption.

## Retired historical v0.2.0 candidate evidence (no longer triggers)

The source of the former one-version, read-only candidate workflow is permanently
available at [validated release source commit `8668ba93`](https://github.com/hippoley/SpatialRuntime/blob/8668ba93ad689fea5957de46d98cd138d8ac7865/.github/workflows/conformance-v02-candidate.yml). [Real successful candidate run 45965585857](https://github.com/hippoley/SpatialRuntime/actions/runs/45965585857) produced the manifest for the exact SHA, and [public v0.2.0 Release](https://github.com/hippoley/SpatialRuntime/releases/tag/conformance-v0.2.0) was published after independent owner authorization.

**Lifecycle correction (2026-11-30):** the old candidate workflow intentionally **failed** if `conformance-v0.2.0` already existed, but was still wired to every subsequent successful main CI via `workflow_run`. A genuine post-release failure was recorded in [run 46126840353](https://github.com/hippoley/SpatialRuntime/actions/runs/46126840353). This was wasteful, noisy, and a misleading red signal for a successful immutable release. The workflow and its workflow-specific static regression test are **removed from current main** after publication. The historical workflow source, actual green candidate run, immutable release manifest and failed-run counterexample remain fully inspectable.

A **future release must use a fresh version-scoped candidate workflow** with a finite lifecycle and an already-published version guard. Never automatically rerun a spent candidate after a tag is final. Any new version must revalidate the current exact SHA and real CI before a separately authorized publication. A historical self-owned workflow or Release is still not unrelated third-party consumption.

## Explicit owner authorization for the validated v0.2.0 candidate

The separate [publication workflow](../../.github/workflows/publish-conformance-v02.yml) is a **one-version**, issue-comment-activated operation. It requires the owner `hippoley` to write the exact command `/publish-conformance-v0.2.0` in [Release Issue #104](https://github.com/hippoley/SpatialRuntime/issues/104). The check rejects PR comments, other actors and non-owner associations; normal CI completion cannot authorize publication.

It is deliberately pinned to the real successful candidate at `8668ba93ad689fea5957de46d98cd138d8ac7865`, the manifest SHA-256 `25ed96cb44c66d2d62f3372ac663ffd3e6d3f41fb21a4024e31f169eac047e13`, candidate run `45965585857`, artifact `15181404876`, and same SHA main CI `45965514662`. It rechecks the GitHub API evidence and reproducible manifest before attempting non-force tag creation. An already existing tag is accepted only if it points to the exact approved SHA. Any preexisting Release must contain identical manifest bytes. This mechanism **is not automatically activated by merging the code**.

The owner issued the explicit command in [Issue #104](https://github.com/hippoley/SpatialRuntime/issues/104#issuecomment-7213724002). The [publish run](https://github.com/hippoley/SpatialRuntime/actions/runs/45967018782) succeeded and the public tag points to the fixed candidate SHA, while the release asset's SHA-256 matches the candidate manifest. A future invocation must not move the immutable tag, and any future version must have its own separately authorized source and evidence. This public release has been verified, but must not be recorded as unrelated Action adoption.
