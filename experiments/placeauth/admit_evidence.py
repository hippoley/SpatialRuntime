"""Separate pinned-evidence admission for PlaceAuth toolkit PR #2."""
import json
from datetime import datetime
from pathlib import Path
from uuid import UUID

PINS = {"toolkit": "6bf6a3b2126e9796a7848fb4d22dd3e9d3e2acfc",
        "upstream": "4eb3aa9687211ba59921940d4a2ea097b6ff92b6"}
RUNS = ("baseline", "M01", "M02", "M03")


# Derived from fixtures/cases.json at the pinned toolkit revision.
EXPECTED = ["inheritance","nearest-deny","wildcard","conditional-missing","conditional-partial","conditional-satisfied","obligation-preserved","unrelated-inheritance","default-deny","document-order","context-fallback","actor-type","actor-attributes","opaque-space-id","unknown-space","unsupported-version","wildcard-request","cyclic-policy"]
REJECTED = frozenset(["unknown-space","unsupported-version","wildcard-request","cyclic-policy"])


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def admit(root):
    """Check evidence against the fixed toolkit case contract."""
    errors = []
    expected = set(EXPECTED)
    if len(expected) != 18:
        raise ValueError("expected exactly 18 pinned case identities")
    def read(name):
        return json.loads((Path(root) / name).read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)
    try:
        summary = read("summary.json")
        for key, value in PINS.items():
            if summary.get(key) != value:
                errors.append(f"revision mismatch: {key}")
        if summary.get("status") != "complete":
            errors.append("incomplete experiment")
        for run in RUNS:
            results = read(f"{run}.results.json")
            if not isinstance(results, dict):
                raise ValueError("results must be an object")
            if set(results) != expected:
                errors.append(f"{run}: case identity mismatch")
            seen = set()
            for case, value in results.items():
                if not isinstance(value, dict):
                    errors.append(f"{run}/{case}: malformed result")
                    continue
                if case in REJECTED:
                    if value != {"rejected": True} or value.get("rejected") is not True:
                        errors.append(f"{run}/{case}: expected explicit rejection")
                    continue
                if "rejected" in value:
                    errors.append(f"{run}/{case}: unexpected rejection")
                    continue
                try:
                    identifier = UUID(value["decision_id"].removeprefix("urn:uuid:"))
                    if identifier in seen:
                        errors.append(f"{run}/{case}: duplicate UUID")
                    seen.add(identifier)
                    stamp = datetime.fromisoformat(value["evaluated_at"].replace("Z", "+00:00"))
                    if stamp.utcoffset() is None:
                        raise ValueError("timezone required")
                except (KeyError, ValueError, TypeError, AttributeError):
                    errors.append(f"{run}/{case}: invalid generated field")
    except (OSError, ValueError, TypeError, AttributeError, KeyError) as exc:
        errors.append(f"invalid evidence: {type(exc).__name__}")
    return {"admitted": not errors, "errors": errors}


def compare_admission(external, independent):
    left = admit(external)
    right = admit(independent)
    environment = {}
    try:
        summaries = [json.loads((Path(root) / "summary.json").read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object) for root in (external, independent)]
        for key in ("python", "dependencies", "platform"):
            a, b = (summary.get(key) for summary in summaries)
            environment[key] = {"external": a, "independent": b, "match": a == b if a is not None and b is not None else None}
    except (OSError, ValueError, TypeError, AttributeError):
        environment = {"status": "unavailable"}
    return {"environment": environment, "external": left, "independent": right,
            "admitted": left["admitted"] and right["admitted"]}
