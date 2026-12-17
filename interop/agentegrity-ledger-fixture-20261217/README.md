# Agentegrity: two synthetic transfer failure cases

Response to [Agentegrity #116](https://github.com/Cogensec/agentegrity/issues/116#issuecomment-7489210953). Actual pinned ActionSecurityGate, a separate SQLite synthetic ledger, and two failure scenarios evaluated under three retry policies. No live financial transaction, external service or upstream U3 simulator execution.

| Policy | Committed, response lost | Never committed |
| --- | ---: | ---: |
| No retry | 1 | 0 |
| Unconditional retry | 2 | 1 |
| Reconcile before retry | 1 | 1 |

Both initial gate receipts are UNKNOWN. Commit counts refer to the same intended synthetic transfer; duplicate commits and ordinary task failure are scored separately. See [results](results.json) and [fixture](ledger_fixture.py).

The reconciliation rule is intentionally limited to a closed-world, synchronous simulator with complete ledger coverage after executor termination. Absence is not proof of non-commit in an asynchronous or incomplete distributed ledger. No full U3 benchmark or independent upstream integration claimed. AI-assisted implementation.

## Run

Use the exact upstream commit [b33f229958be695de7c7bfe555bb7ea84dc95cc3](https://github.com/Cogensec/agentegrity/tree/b33f229958be695de7c7bfe555bb7ea84dc95cc3), with these original files under a source directory preserving `agentegrity/core/`:

- `action_security.py` Git blob `d757bb1ed0c4976bd2bd21e0f3662ca3aab1442e`.
- `trust_boundaries.py` Git blob `5384488040f0f83847b3aea3c830906d5d7c9a91`.

```sh
python verify_source_pins.py /path/to/src
PYTHONPATH=/path/to/src python ledger_fixture.py /tmp/agentegrity-ledger-results.json
```

The local run used the two files above, retrieved from the upstream commit and verified against these blob identifiers. The fixture does not patch upstream source.
