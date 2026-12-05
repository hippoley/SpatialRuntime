"""Separate pinned-evidence admission for PlaceAuth toolkit PR #2."""
import json
from datetime import datetime
from pathlib import Path
from uuid import UUID

PINS = {"toolkit": "6bf6a3b2126e9796a7848fb4d22dd3e9d3e2acfc",
        "upstream": "4eb3aa9687211ba59921940d4a2ea097b6ff92b6"}
RUNS = ("baseline", "M01", "M02", "M03")


def admit(root, expected_cases):
    """Expected case identities must come from the pinned toolkit, not either report."""
    errors = []
    expected = set(expected_cases)
    if len(expected) != 18:
        raise ValueError("expected exactly 18 pinned case identities")
    def read(name):
        return json.loads((Path(root) / name).read_text(encoding="utf-8-sig"))
    try:
        summary = read("summary.json")
        for key, value in PINS.items():
            if summary.get(key) != value:
                errors.append(f"revision mismatch: {key}")
        if summary.get("status") != "complete":
            errors.append("incomplete experiment")
        for run in RUNS:
            results = read(f"{run}.results.json")
            if set(results) != expected:
                errors.append(f"{run}: case identity mismatch")
            seen = set()
            for case, value in results.items():
                if not isinstance(value, dict):
                    errors.append(f"{run}/{case}: malformed result")
                    continue
                if value.get("rejected") is True:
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


def compare_admission(external, independent, expected_cases):
    expected_cases = tuple(expected_cases)
    left = admit(external, expected_cases)
    right = admit(independent, expected_cases)
    return {"external": left, "independent": right,
            "admitted": left["admitted"] and right["admitted"]}
