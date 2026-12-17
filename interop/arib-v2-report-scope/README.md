# ARIB report schema 2 / status scope probe

2026-12-17. Companion to SpatialRuntime's existing bounded replay-trace consumer, not a replacement for it or a production policy engine.

The ARIB harness added versioned report metadata and async per-check timeout handling. We ran the upstream self-test and native emitter at [c1eb592](https://github.com/tonydzi/agent-runtime-integrity-bench/tree/c1eb592c175ad3adb2289319159ff096d64afabc). Relevant upstream changes: [PR #8](https://github.com/tonydzi/agent-runtime-integrity-bench/pull/8) and [PR #9](https://github.com/tonydzi/agent-runtime-integrity-bench/pull/9).

## Reproduce

Use Python 3.12, standard library only. Obtain the pinned upstream tree (or its seven files listed in probe.py). No external services or SDK credentials needed.

```sh
git clone https://github.com/tonydzi/agent-runtime-integrity-bench.git arib
git -C arib checkout c1eb592c175ad3adb2289319159ff096d64afabc
python3 probe.py arib rerun.json
cmp results.json rerun.json
sha256sum -c SHA256SUMS
```

The seven input blobs are checked before executing upstream code. The probe ran the upstream self-test (4 held checks on GoodStore, 16 reported defects/errors across 8 mutants), then used the actual upstream S2 scenario, GoodStore/RacyBadStore/HangStore and native schema-2 emitter. Inputs use **fake in-process stores**, not real SDK sessions.

## Consumer finding

An exit 0 can coexist with skipped adapters, or a mixture of held and not-applicable checks. ARIB explicitly records this information; this is not an upstream defect. A consumer must not reinterpret exit 0 as every intended check passed. The new probe makes the caller's required check scope explicit.

| Native emitter/control | Exit | Bounded receipt |
|---|---:|---|
| GoodStore replay | 0 | REPORTED_HELD |
| RacyBadStore replay | 1 | REPORTED_VIOLATED |
| HangStore timeout | 4 | UNRESOLVED |
| Held plus timeout | 4 | UNRESOLVED |
| Held plus skipped adapter | 0 | UNRESOLVED |
| Empty run | 4 | UNRESOLVED |
| Held plus constructed required N/A | 0 | UNRESOLVED |

Six additional local mutations cover unknown schema, duplicate and missing required checks, exit mismatch, unknown verdict, missing harness version. All 13 assertions passed on two local runs with byte-identical result summaries. The existing replay consumer checks internal trace consistency; the new helper checks report-level status and scope. Neither authenticates the producer. A real consumer should compose the two checks, bind the report to an expected producer and execution context, and verify the actual effects before making a decision. The status helper deliberately does not implement signature, raw byte parsing, full schema validation, trust policy, or independent runtime re-execution; a nonempty harness commit could still be "unknown". Its positive status is **REPORTED_HELD**, never a production authorization.

Upstream's async deadline covers awaitable hangs; its own docs explicitly exclude non-cancellable synchronous worker-thread calls. No claim about those threads is made here. This experiment establishes neither a new SDK defect nor external adoption of SpatialRuntime. It is separate from the cross-version SDK experiments previously cited upstream.
