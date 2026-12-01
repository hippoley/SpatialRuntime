# ARIB-05: independent persisted-row observation

Status: partial; local SQLite fixture tests passed (9 tests). Live SDK replay
has not yet been verified in this change. Do not count this as adoption.

## Reproduce fixture tests (Python 3.10+, standard library only)

```sh
cd interop/arib-observed-trace
python -m unittest -v test_storage_observer
```

The hidden-duplicate case creates two real SQLite rows but supplies a report
count of one. Expected: FAIL and MISMATCH. A matching single row yields PASS;
missing database, unsupported schema or malformed data yields UNRESOLVED.

## Real SDK acceptance (initial scope: SQLiteSession)

Use a clean checkout of ARIB at c7b9ba15c3cde310a25b9d4249fcc8e3ff0d63d9.
In an isolated environment install the same SDK version used by the existing
ARIB replay workflow (start with openai-agents==0.23.1).

```sh
python interop/arib-observed-trace/probe_live_storage.py \
  --arib-root /path/to/pinned/arib \
  --sdk-version 0.23.1 --out storage-receipt.json
```

The upstream harness performs both deliveries and reads through its SDK
adapter. The new observer reads the closed database directly via SQLite
read-only mode. It never imports SDK judgment code. Keep the raw receipt,
exact environment and run provenance. A measured FAIL with MATCH is a valid
measurement, not a failed experiment. UNRESOLVED or MISMATCH requires review.

The observer assumes a known session_messages schema and the controlled S2
fixture; it is not a general database inspector. It observes surviving rows,
not transient writes, ordering, actor identity, production behavior, or a
contractual exactly-once guarantee. A reported count is not authenticated.
No dependency on private research code is introduced.

## Closure gates

- ARIB-05a: fixture tests and hidden duplicate counterexample.
- ARIB-05b: live SDK on a pinned clean upstream source, observed count and
  report alignment recorded; test both SDK versions before generalizing.
- ARIB-05c: unrelated operator reruns and retains evidence; do not label
  author-owned CI as independent organization execution.
- ARIB-06: independent producer identity remains open.
- ARIB-07: platforms outside verified runs remain open.
- ARIB-08: actual unrelated consumer remains open.
- ARIB-09: stable versioning remains on hold until demand exists.

Do not extend to arbitrary backends or create another standard before a
consumer needs it. Preserve negative results and request counterexamples
rather than endorsement. No meetup participation or disclosure of private
research is implied by this package.
