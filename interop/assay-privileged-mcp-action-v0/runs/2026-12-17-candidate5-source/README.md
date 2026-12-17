# Candidate.5: source-anchored reproduction (2026-12-17)

Responding to [Assay #1840](https://github.com/Rul1an/assay/issues/1840#issuecomment-7408490640). This is a local reproduction with prior material disclosed, **not** a blind reproduction, an independent implementation, an official scorer result or an external SpatialRuntime consumer.

- Candidate: [privileged-mcp-action-v0-candidate.5](https://github.com/Rul1an/assay/releases/tag/privileged-mcp-action-v0-candidate.5).
- Source commit: [bf83f96eaf57acecd150b5e2d27b3f6ba4e37af4](https://github.com/Rul1an/assay/tree/bf83f96eaf57acecd150b5e2d27b3f6ba4e37af4/conformance/privileged-mcp-action-v0).
- Source corpus digest: `sha256:37f6b8689799543de97e89449090492e7f068a75ebcf8bb7c341b25403895ba5`.
- Verifier: [SpatialRuntime 3f1ad351bb4b12f2cff6a3943e2e7f61e0e78650](https://github.com/hippoley/SpatialRuntime/blob/3f1ad351bb4b12f2cff6a3943e2e7f61e0e78650/interop/assay-privileged-mcp-action-v0/verifier.py), Git blob `25ddf9d2c5f0d9adccdcca8c3dbb7ca8aa09913d`.
- Manifest blob: `935c29d6e48edb31134d13284e474d9fa3aca5e0`.

All 16 canonical source bundle bytes were fetched by fixed source revision and checked against their Git object IDs. Raw verifier stdout was written before scripted comparison, then the per-file SHA-256 and manifest corpus digest were checked. The normative comparison (`bundle_integrity`, `verdict`, `claims`) matched 16/16; no execution errors. Results are distinct from Candidate.4.

Both [wrong-origin](reports/ok-006-deny-observation-wrong-origin-inert.json) and [wrong-code](reports/ok-007-deny-observation-wrong-code-inert.json) report valid bundle/verdict, confirmed policy decision and incomplete caller-visible denial. See [frozen raw-output ledger](reports/frozen.json) and [comparison](reports/comparison.json). Freeze SHA-256: `859cc57c971b7ba9abbc0a742fc787578b86b0d28488b0147d82ea30b30ba107`.

**Disclosure:** previously consulted the generator and canonical expectations; used source-control bundles, not the inputs-only release archive. The archive's SHA-256 was not independently checked here. No claims about official archive capture/scoring, blind independence, mutation adequacy beyond these vectors, or third-party adoption. AI-assisted execution.

## Reproduce

Obtain the verifier and source manifest/vectors from the exact revisions above (do not use moving main). Use Python 3.12 and `python -m pip install rfc8785==0.1.4`.

```sh
python run_cases.py /path/to/verifier.py /path/to/vectors /tmp/assay-c5-check
python compare.py /path/to/MANIFEST.json /tmp/assay-c5-check
```

Expect 16/16; inspect the output and pin the bytes rather than comparing timestamps. The checked-in raw results and their hashes remain the original local run record.
