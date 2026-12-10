"""Generate a machine-readable differential report against the pinned SPP baseline."""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from spp_independent_evaluator import EvaluationError, evaluate

PROTOCOL_COMMIT = "4eb3aa9687211ba59921940d4a2ea097b6ff92b6"
TOOLKIT_COMMIT = "7003a19e67d3e8398382ee6f2c6e570aa1124fa5"
NORMALIZED_FIELDS = {"decision_id", "evaluated_at"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_cases():
    fixtures = ROOT / "fixtures"
    policy_base = json.loads((fixtures / "policy.json").read_text(encoding="utf-8"))
    suite = json.loads((fixtures / "cases.json").read_text(encoding="utf-8"))
    baseline = json.loads((fixtures / "reference-results.json").read_text(encoding="utf-8"))
    for case in suite["cases"]:
        policy = copy.deepcopy(policy_base)
        if case.get("policy_variant") == "cycle":
            next(space for space in policy["spaces"] if space["id"] == "lobby")["parent"] = "annex/opaque"
        request = {
            "spp_version": case.get("version", "0.1"),
            "request_id": "spp-fixture:" + case["id"],
            "actor": case.get("actor", {"id": "fixture:robot", "type": "delivery_robot"}),
            "space": case["space"],
            "action": {"family": case["family"], "name": case["name"]},
            "context": case.get("context", {}),
        }
        yield case, policy, request, case.get("verified_authorizations", []), baseline[case["id"]]


def normalize(value):
    return {key: item for key, item in value.items() if key not in NORMALIZED_FIELDS}


def compare_case(case, policy, request, grants, expected):
    rejection_reason = None
    try:
        actual = evaluate(
            policy, request, grants,
            evaluated_at="2026-01-01T00:00:00Z",
        )
    except EvaluationError as exc:
        rejection_reason = str(exc)
        actual = {"rejected": True}

    actual_normalized = normalize(actual)
    expected_normalized = normalize(expected)
    differences = []
    for key in sorted(set(actual_normalized) | set(expected_normalized)):
        if actual_normalized.get(key) != expected_normalized.get(key):
            differences.append({
                "field": key,
                "expected": expected_normalized.get(key),
                "actual": actual_normalized.get(key),
            })
    return {
        "case_id": case["id"],
        "status": "pass" if not differences else "fail",
        "rejection_reason": rejection_reason,
        "differences": differences,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=str(ROOT / "reports" / "differential-report.json"))
    args = parser.parse_args()

    results = [
        compare_case(case, policy, request, grants, expected)
        for case, policy, request, grants, expected in load_cases()
    ]
    passed = sum(item["status"] == "pass" for item in results)
    failed = len(results) - passed
    files = [
        ROOT / "fixtures" / "cases.json",
        ROOT / "fixtures" / "policy.json",
        ROOT / "fixtures" / "reference-results.json",
        ROOT / "schema" / "policy.schema.json",
        ROOT / "schema" / "request.schema.json",
        ROOT / "schema" / "decision.schema.json",
        ROOT / "spp_independent_evaluator.py",
    ]
    report = {
        "report_version": "0.1",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "status": "pass" if failed == 0 else "fail",
        "scope": "bounded SPP 0.1 fixture differential; not certification",
        "implementation": {
            "repository": "hippoley/SpatialRuntime",
            "branch": os.getenv("GITHUB_REF_NAME", "local"),
            "commit": os.getenv("GITHUB_SHA", "working-tree"),
            "workflow_run_id": os.getenv("GITHUB_RUN_ID"),
        },
        "protocol_commit": PROTOCOL_COMMIT,
        "toolkit_commit": TOOLKIT_COMMIT,
        "normalization": {
            "removed_fields": sorted(NORMALIZED_FIELDS),
            "rule": "Only generated decision_id and evaluated_at are excluded. All other output fields are compared exactly."
        },
        "source_sha256": {
            str(path.relative_to(ROOT)): sha256(path)
            for path in files
        },
        "summary": {"total": len(results), "passed": passed, "failed": failed},
        "cases": results,
        "claim_ceiling": [
            "Fixture-profile output parity only.",
            "Reference output is a comparator, not normative authority.",
            "No identity, credential, signature, revocation, transport, enforcement or physical-world assurance is established."
        ],
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Differential result: {passed}/{len(results)} passed; report={output}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
