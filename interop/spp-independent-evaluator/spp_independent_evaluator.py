"""Independent SPP 0.1 evaluator.

Authored from the pinned normative specification. This module does not import,
wrap, translate, or copy the PlaceAuth reference evaluator.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable
import json
import re
import uuid

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parent
ACTION_FAMILIES = {
    "movement", "sensing", "data", "manipulation",
    "infrastructure", "human_interaction",
}
ACTION_NAME = re.compile(r"^[a-z][a-z0-9_.-]*$")
_SCHEMA_VALIDATORS = None


class EvaluationError(ValueError):
    """An input cannot be evaluated safely under SPP 0.1."""


def _schema_validators():
    global _SCHEMA_VALIDATORS
    if _SCHEMA_VALIDATORS is None:
        documents = {
            name: json.loads((ROOT / "schema" / f"{name}.schema.json").read_text(encoding="utf-8"))
            for name in ("policy", "request", "decision")
        }
        registry = Registry().with_resources(
            (document["$id"], Resource.from_contents(document))
            for document in documents.values()
        )
        _SCHEMA_VALIDATORS = {
            name: Draft202012Validator(
                document, registry=registry, format_checker=FormatChecker()
            )
            for name, document in documents.items()
        }
    return _SCHEMA_VALIDATORS


def _validate_schema(name: str, document: Any) -> None:
    errors = sorted(
        _schema_validators()[name].iter_errors(document),
        key=lambda error: (tuple(str(part) for part in error.absolute_path), error.message),
    )
    if errors:
        first = errors[0]
        location = ".".join(str(part) for part in first.absolute_path) or "<root>"
        raise EvaluationError(f"{name} schema violation at {location}: {first.message}")


def _object(value: Any, field: str) -> dict:
    if not isinstance(value, dict):
        raise EvaluationError(f"{field} must be an object")
    return value


def _string(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value:
        raise EvaluationError(f"{field} must be a non-empty string")
    return value


def _flat_attributes(value: Any, field: str) -> dict:
    result = _object(value, field)
    if any(not isinstance(key, str) or isinstance(item, (dict, list))
           for key, item in result.items()):
        raise EvaluationError(f"{field} must contain flat attribute values")
    return result


def _validate_selectors(rule: dict, space_id: str) -> None:
    actor = rule.get("actor", {})
    if actor is not None:
        actor = _object(actor, f"{space_id}.actor")
        for key in ("ids", "types"):
            if key in actor:
                values = actor[key]
                if (not isinstance(values, list)
                        or any(not isinstance(item, str) for item in values)
                        or len(values) != len(set(values))):
                    raise EvaluationError(f"{space_id}.actor.{key} must be unique strings")
        if "attributes" in actor:
            _flat_attributes(actor["attributes"], f"{space_id}.actor.attributes")

    when = rule.get("when", {})
    if when is not None:
        when = _object(when, f"{space_id}.when")
        if "purpose" in when:
            purpose = when["purpose"]
            if isinstance(purpose, list):
                if (any(not isinstance(item, str) for item in purpose)
                        or len(purpose) != len(set(purpose))):
                    raise EvaluationError(f"{space_id}.when.purpose must be unique strings")
            elif not isinstance(purpose, str):
                raise EvaluationError(f"{space_id}.when.purpose must be a string or string list")
        if "emergency" in when and not isinstance(when["emergency"], bool):
            raise EvaluationError(f"{space_id}.when.emergency must be boolean")
        if "attributes" in when:
            _flat_attributes(when["attributes"], f"{space_id}.when.attributes")


def validate_policy(policy: Any) -> dict[str, dict]:
    policy = _object(policy, "policy")
    _validate_schema("policy", policy)
    if policy["spp_version"] != "0.1":
        raise EvaluationError("unsupported policy version")
    if not isinstance(policy["policy_version"], int) or isinstance(policy["policy_version"], bool):
        raise EvaluationError("policy_version must be an integer")
    if policy["policy_version"] < 1:
        raise EvaluationError("policy_version must be positive")
    _string(policy["root_space"], "root_space")
    if "default_decision" in policy and policy["default_decision"] != "deny":
        raise EvaluationError("SPP 0.1 default decision must be deny")

    by_id: dict[str, dict] = {}
    roots: list[str] = []
    for raw_space in policy["spaces"]:
        space = _object(raw_space, "space")
        sid = _string(space["id"], "space.id")
        if sid in by_id:
            raise EvaluationError(f"duplicate space id: {sid}")
        parent = space.get("parent")
        if parent is not None and not isinstance(parent, str):
            raise EvaluationError(f"{sid}.parent must be a string or null")
        if parent is None:
            roots.append(sid)
        by_id[sid] = space

    if len(roots) != 1 or roots[0] != policy["root_space"]:
        raise EvaluationError("policy must declare exactly one root matching root_space")

    for sid, space in by_id.items():
        parent = space.get("parent")
        if parent is not None and parent not in by_id:
            raise EvaluationError(f"unknown parent {parent!r} for {sid}")
        for raw_rule in space["rules"]:
            rule = _object(raw_rule, f"{sid}.rule")
            action = _object(rule["action"], f"{sid}.rule.action")
            if action["family"] not in ACTION_FAMILIES:
                raise EvaluationError(f"unsupported action family in {sid}")
            name = action["name"]
            if not isinstance(name, str) or not (name == "*" or ACTION_NAME.fullmatch(name)):
                raise EvaluationError(f"invalid rule action name in {sid}")
            if rule["decision"] == "conditional":
                required = rule.get("requires")
                if not isinstance(required, list) or not required:
                    raise EvaluationError(f"conditional rule in {sid} requires authorizations")
            if "expires_in" in rule:
                ttl = rule["expires_in"]
                if not isinstance(ttl, int) or isinstance(ttl, bool) or not 1 <= ttl <= 86400:
                    raise EvaluationError(f"invalid expires_in in {sid}")
            if "obligations" in rule:
                for obligation in rule["obligations"]:
                    _string(_object(obligation, f"{sid}.obligation").get("type"),
                            f"{sid}.obligation.type")
            _validate_selectors(rule, sid)

    # Parent edges are authoritative. Slash-separated IDs have no hierarchy meaning.
    for sid in by_id:
        visited: set[str] = set()
        current: str | None = sid
        while current is not None:
            if current in visited:
                raise EvaluationError(f"cyclic parent graph at {current}")
            visited.add(current)
            if current not in by_id:
                raise EvaluationError(f"unknown space {current}")
            current = by_id[current].get("parent")
        if policy["root_space"] not in visited:
            raise EvaluationError(f"space {sid} is disconnected from root")
    return by_id


def validate_request(request: Any, spaces: dict[str, dict]) -> None:
    request = _object(request, "request")
    _validate_schema("request", request)
    if request["spp_version"] != "0.1":
        raise EvaluationError("unsupported request version")
    if request["space"] not in spaces:
        raise EvaluationError("unknown space")
    action_name = request["action"]["name"]
    if action_name == "*" or not ACTION_NAME.fullmatch(action_name):
        raise EvaluationError("request action must be concrete")
    actor = request["actor"]
    if "attributes" in actor:
        _flat_attributes(actor["attributes"], "actor.attributes")
    context = request["context"]
    if "attributes" in context:
        _flat_attributes(context["attributes"], "context.attributes")
    if "time" in context:
        value = context["time"]
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except (TypeError, ValueError) as exc:
            raise EvaluationError("context.time must be RFC 3339") from exc
        if parsed.tzinfo is None:
            raise EvaluationError("context.time must include a timezone")


def _json_scalar_equal(expected: Any, actual: Any) -> bool:
    # Python considers True == 1; JSON booleans and numbers are distinct types.
    if isinstance(expected, bool) or isinstance(actual, bool):
        return isinstance(expected, bool) and isinstance(actual, bool) and expected is actual
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        return expected == actual
    return type(expected) is type(actual) and expected == actual


def _attributes_match(selector: dict, actual: Any) -> bool:
    if not isinstance(actual, dict):
        return False
    return all(
        key in actual and _json_scalar_equal(value, actual[key])
        for key, value in selector.items()
    )


def _rule_matches(rule: dict, request: dict) -> bool:
    wanted = request["action"]
    candidate = rule["action"]
    if candidate["family"] != wanted["family"]:
        return False
    if candidate["name"] not in ("*", wanted["name"]):
        return False

    actor = request["actor"]
    actor_selector = rule.get("actor", {})
    if "ids" in actor_selector and actor["id"] not in actor_selector["ids"]:
        return False
    if "types" in actor_selector and actor["type"] not in actor_selector["types"]:
        return False
    if "attributes" in actor_selector and not _attributes_match(
        actor_selector["attributes"], actor.get("attributes", {})
    ):
        return False

    context = request["context"]
    when = rule.get("when", {})
    if "purpose" in when:
        purpose = when["purpose"]
        if isinstance(purpose, list):
            if context.get("purpose") not in purpose:
                return False
        elif context.get("purpose") != purpose:
            return False
    if "emergency" in when and context.get("emergency") != when["emergency"]:
        return False
    if "attributes" in when and not _attributes_match(
        when["attributes"], context.get("attributes", {})
    ):
        return False
    return True


def evaluate(
    policy: Any,
    request: Any,
    verified_authorizations: Iterable[str] = (),
    *,
    evaluated_at: str | None = None,
    default_ttl_seconds: int = 30,
) -> dict:
    """Evaluate one SPP 0.1 request.

    verified_authorizations must be supplied by a trusted deployment adapter.
    Strings in request.context.authorizations are never trusted by this function.

    The 30-second fallback TTL is a fixture-compatibility profile choice, not a
    normative default specified by SPP 0.1.
    """
    if not isinstance(default_ttl_seconds, int) or isinstance(default_ttl_seconds, bool):
        raise EvaluationError("default_ttl_seconds must be an integer")
    if not 1 <= default_ttl_seconds <= 86400:
        raise EvaluationError("default_ttl_seconds must be between 1 and 86400")
    if isinstance(verified_authorizations, (str, bytes)):
        raise EvaluationError("verified_authorizations must be a collection, not a string")
    try:
        grants = tuple(verified_authorizations)
    except TypeError as exc:
        raise EvaluationError("verified_authorizations must be iterable") from exc
    if any(not isinstance(item, str) or not item for item in grants):
        raise EvaluationError("verified authorizations must be non-empty strings")
    if len(grants) != len(set(grants)):
        raise EvaluationError("verified authorizations must be unique")

    spaces = validate_policy(policy)
    validate_request(request, spaces)

    chain: list[str] = []
    current: str | None = request["space"]
    while current is not None:
        chain.append(current)
        current = spaces[current].get("parent")

    selected = None
    matched_space = None
    for sid in chain:
        candidates = []
        for index, rule in enumerate(spaces[sid]["rules"]):
            if _rule_matches(rule, request):
                exact = rule["action"]["name"] == request["action"]["name"]
                candidates.append((0 if exact else 1, index, rule))
        if candidates:
            # Exact action wins; document order breaks equal-specificity ties.
            candidates.sort(key=lambda item: (item[0], item[1]))
            selected = candidates[0][2]
            matched_space = sid
            break

    requires: list[str] = []
    obligations: list[dict] = []
    if selected is None:
        decision = "deny"
        reason = "No applicable rule; SPP 0.1 is deny by default."
        ttl = default_ttl_seconds
    else:
        decision = selected["decision"]
        reason = selected.get("reason") or f"Matched policy rule at {matched_space}."
        ttl = selected.get("expires_in", default_ttl_seconds)
        obligations = deepcopy(selected.get("obligations", []))
        if decision == "conditional":
            verified = set(grants)
            requires = [item for item in selected["requires"] if item not in verified]
            if not requires:
                decision = "permit"
                reason = f"Matched policy rule at {matched_space}. Required authorizations are present."

    if evaluated_at is None:
        evaluated_at = datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
    result = {
        "spp_version": "0.1",
        "request_id": request["request_id"],
        "decision_id": f"urn:uuid:{uuid.uuid4()}",
        "decision": decision,
        "policy_id": policy["policy_id"],
        "policy_version": policy["policy_version"],
        "matched_space": matched_space,
        "reason": reason,
        "requires": requires,
        "obligations": obligations,
        "expires_in": ttl,
        "evaluated_at": evaluated_at,
    }
    _validate_schema("decision", result)
    return result
