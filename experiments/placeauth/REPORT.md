# SPP 0.1 mutation discrimination — measured report

2026-12-04. Scope: offline reference evaluator, not certification or physical enforcement.

- Toolkit: `6bf6a3b2126e9796a7848fb4d22dd3e9d3e2acfc`
- Reference: `4eb3aa9687211ba59921940d4a2ea097b6ff92b6`
- Experiment revision: `5b43f8d234945e8d102df8e248877fa46c0584b8`
- [Run](https://github.com/hippoley/SpatialRuntime/actions/runs/47311070933) / [job](https://github.com/hippoley/SpatialRuntime/actions/runs/47311070933/job/144966256032)
- [Raw artifact](https://github.com/hippoley/SpatialRuntime/actions/runs/47311070933/artifacts/15829111722), expires 2027-03-04. Archive SHA256 reported by GitHub: `f8917e5265461ae72f2f3389c5b625c4e473a2a46969bb441333f908cdb8b345`. Archive bytes not independently verified.

| Variant | Pass | Fail | Detecting fixtures |
|---|---:|---:|---|
| Baseline | 18 | 0 | none |
| M01 reverse space chain | 12 | 6 | nearest-deny, conditional-missing, conditional-partial, conditional-satisfied, document-order, actor-attributes |
| M02 drop obligations | 17 | 1 | obligation-preserved |
| M03 permit unmatched action | 17 | 1 | default-deny |

All three selected mutants detected; zero survivors among these three. 72 case executions. No inference about general mutation coverage. M02 and M03 each have a single detecting fixture; removing that fixture would leave no observed detection for that mutant in this matrix. This is a redundancy observation, not a protocol defect or a recommendation to duplicate fixtures.

## Reproduce

Use clean checkouts and Python 3.11 (measured 3.11.18).
```sh
git clone https://github.com/placeauth/spp-conformance-toolkit.git toolkit
git -C toolkit checkout --detach 6bf6a3b2126e9796a7848fb4d22dd3e9d3e2acfc
git clone https://github.com/placeauth/spatial-policy-protocol.git upstream
git -C upstream checkout --detach 4eb3aa9687211ba59921940d4a2ea097b6ff92b6
git clone https://github.com/hippoley/SpatialRuntime.git spatialruntime
git -C spatialruntime checkout --detach 5b43f8d234945e8d102df8e248877fa46c0584b8
python -m pip install PyYAML==6.0.2 jsonschema==4.23.0 referencing==0.35.1 attrs==24.2.0 jsonschema-specifications==2024.10.1 rpds-py==0.20.1
python spatialruntime/experiments/placeauth/run_mutations.py toolkit upstream results
```

The runner isolates mutations in a temporary copy and uses the official comparator. Baseline failure or subprocess error aborts. The measured summary is transcribed from the job log, not a second independent run. No credential verification, transport, execution binding or physical effect verification is claimed. Independent upstream reproduction pending.
