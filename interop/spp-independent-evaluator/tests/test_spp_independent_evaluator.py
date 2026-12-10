"""Tests for the independent SPP evaluator; no reference evaluator is imported."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))

from spp_independent_evaluator import EvaluationError, evaluate

FIXTURES = ROOT.parent / "fixtures"


def fixture_cases():
    base_policy = json.loads((FIXTURES / "policy.json").read_text(encoding="utf-8"))
    suite = json.loads((FIXTURES / "cases.json").read_text(encoding="utf-8"))
    for case in suite["cases"]:
        policy = copy.deepcopy(base_policy)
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
        yield case, policy, request, case.get("verified_authorizations", [])


class FixtureConformanceTests(unittest.TestCase):
    def test_all_18_pinned_cases(self):
        count = 0
        for case, policy, request, grants in fixture_cases():
            count += 1
            expected = case["expected"]
            with self.subTest(case=case["id"]):
                if expected.get("rejected"):
                    with self.assertRaises(EvaluationError):
                        evaluate(policy, request, grants, evaluated_at="2026-01-01T00:00:00Z")
                    continue
                actual = evaluate(policy, request, grants, evaluated_at="2026-01-01T00:00:00Z")
                for key, value in expected.items():
                    self.assertEqual(actual.get(key), value, key)
        self.assertEqual(count, 18)

    def test_decision_ids_are_unique(self):
        ids = []
        for case, policy, request, grants in fixture_cases():
            if not case["expected"].get("rejected"):
                ids.append(evaluate(policy, request, grants)["decision_id"])
        self.assertEqual(len(ids), len(set(ids)))

    def test_request_authorization_strings_are_not_trusted(self):
        _, policy, request, _ = next(
            item for item in fixture_cases() if item[0]["id"] == "conditional-missing"
        )
        request["context"]["authorizations"] = ["escort", "appointment"]
        result = evaluate(policy, request, [])
        self.assertEqual(result["decision"], "conditional")
        self.assertEqual(result["requires"], ["escort", "appointment"])

    def test_exact_selector_mismatch_does_not_mask_wildcard(self):
        policy = {
            "spp_version": "0.1", "policy_id": "urn:test", "policy_version": 1,
            "authority": {"id": "urn:test:authority"}, "root_space": "root",
            "spaces": [{"id": "root", "parent": None, "rules": [
                {"action": {"family": "movement", "name": "*"}, "decision": "deny"},
                {"action": {"family": "movement", "name": "enter"}, "decision": "permit",
                 "actor": {"types": ["trusted"]}},
            ]}],
        }
        request = {
            "spp_version": "0.1", "request_id": "test:selector-fallback",
            "actor": {"id": "robot:1", "type": "visitor"}, "space": "root",
            "action": {"family": "movement", "name": "enter"}, "context": {},
        }
        self.assertEqual(evaluate(policy, request)["decision"], "deny")

    def test_nearest_scope_and_document_order(self):
        for case_id, expected_decision, expected_space in (
            ("nearest-deny", "deny", "staff-room"),
            ("document-order", "deny", "reading-room"),
        ):
            _, policy, request, grants = next(
                item for item in fixture_cases() if item[0]["id"] == case_id
            )
            result = evaluate(policy, request, grants)
            self.assertEqual(result["decision"], expected_decision)
            self.assertEqual(result["matched_space"], expected_space)

    def test_opaque_space_id_uses_explicit_parent_only(self):
        _, policy, request, grants = next(
            item for item in fixture_cases() if item[0]["id"] == "opaque-space-id"
        )
        result = evaluate(policy, request, grants)
        self.assertEqual(result["matched_space"], "library")
        self.assertEqual(result["decision"], "permit")

    def test_obligations_are_preserved_not_executed(self):
        _, policy, request, grants = next(
            item for item in fixture_cases() if item[0]["id"] == "obligation-preserved"
        )
        result = evaluate(policy, request, grants)
        self.assertEqual(result["decision"], "permit")
        self.assertEqual(result["obligations"], [{"type": "data.no_retention", "value": True}])

    def test_profile_ttl_is_configurable_not_normative(self):
        policy = {
            "spp_version": "0.1", "policy_id": "urn:test", "policy_version": 1,
            "authority": {"id": "urn:test:authority"}, "root_space": "root",
            "spaces": [{"id": "root", "parent": None, "rules": [
                {"action": {"family": "movement", "name": "enter"}, "decision": "permit"}
            ]}],
        }
        request = {
            "spp_version": "0.1", "request_id": "test:ttl",
            "actor": {"id": "robot:1", "type": "robot"}, "space": "root",
            "action": {"family": "movement", "name": "enter"}, "context": {},
        }
        self.assertEqual(evaluate(policy, request)["expires_in"], 30)
        self.assertEqual(evaluate(policy, request, default_ttl_seconds=45)["expires_in"], 45)

    def test_cycles_and_disconnected_roots_fail_closed(self):
        _, cyclic, request, grants = next(
            item for item in fixture_cases() if item[0]["id"] == "cyclic-policy"
        )
        with self.assertRaises(EvaluationError):
            evaluate(cyclic, request, grants)
        disconnected = {
            "spp_version": "0.1", "policy_id": "urn:test", "policy_version": 1,
            "authority": {"id": "urn:test:authority"}, "root_space": "root",
            "spaces": [
                {"id": "root", "parent": None, "rules": []},
                {"id": "orphan", "parent": None, "rules": []},
            ],
        }
        with self.assertRaises(EvaluationError):
            evaluate(disconnected, request)

    def test_generated_deep_hierarchy(self):
        spaces = [{"id": "root", "parent": None, "rules": [
            {"action": {"family": "movement", "name": "enter"}, "decision": "permit"}
        ]}]
        parent = "root"
        for index in range(40):
            sid = f"opaque/{index}"
            spaces.append({"id": sid, "parent": parent, "rules": []})
            parent = sid
        policy = {
            "spp_version": "0.1", "policy_id": "urn:test:deep", "policy_version": 1,
            "authority": {"id": "urn:test:authority"}, "root_space": "root", "spaces": spaces,
        }
        request = {
            "spp_version": "0.1", "request_id": "test:deep",
            "actor": {"id": "robot:1", "type": "robot"}, "space": parent,
            "action": {"family": "movement", "name": "enter"}, "context": {},
        }
        result = evaluate(policy, request)
        self.assertEqual(result["decision"], "permit")
        self.assertEqual(result["matched_space"], "root")


    def test_full_output_differential_against_pinned_reference_baseline(self):
        baseline = json.loads((FIXTURES / "reference-results.json").read_text(encoding="utf-8"))
        cases = list(fixture_cases())
        self.assertEqual(set(baseline), {case["id"] for case, _, _, _ in cases})

        def normalize(result):
            # Only generated identity and evaluation time are nondeterministic.
            return {
                key: value for key, value in result.items()
                if key not in {"decision_id", "evaluated_at"}
            }

        for case, policy, request, grants in cases:
            with self.subTest(case=case["id"]):
                if case["expected"].get("rejected"):
                    actual = {"rejected": True}
                else:
                    actual = evaluate(
                        policy, request, grants,
                        evaluated_at="2026-01-01T00:00:00Z",
                    )
                self.assertEqual(normalize(actual), normalize(baseline[case["id"]]))


    def test_actor_id_and_context_selector_combinations(self):
        policy = {
            "spp_version": "0.1", "policy_id": "urn:test:selectors", "policy_version": 1,
            "authority": {"id": "urn:test:authority"}, "root_space": "root",
            "spaces": [{"id": "root", "parent": None, "rules": [
                {
                    "action": {"family": "movement", "name": "enter"},
                    "decision": "permit",
                    "actor": {"ids": ["robot:1"]},
                    "when": {
                        "purpose": ["delivery", "maintenance"],
                        "emergency": True,
                        "attributes": {"zone": "red"},
                    },
                }
            ]}],
        }
        request = {
            "spp_version": "0.1", "request_id": "test:selector-combination",
            "actor": {"id": "robot:1", "type": "delivery_robot"},
            "space": "root", "action": {"family": "movement", "name": "enter"},
            "context": {"purpose": "delivery", "emergency": True, "attributes": {"zone": "red"}},
        }
        self.assertEqual(evaluate(policy, request)["decision"], "permit")
        request["context"]["purpose"] = "inspection"
        self.assertEqual(evaluate(policy, request)["decision"], "deny")

    def test_unknown_parent_and_duplicate_space_ids_fail_closed(self):
        base = {
            "spp_version": "0.1", "policy_id": "urn:test:graph", "policy_version": 1,
            "authority": {"id": "urn:test:authority"}, "root_space": "root",
            "spaces": [{"id": "root", "parent": None, "rules": []}],
        }
        request = {
            "spp_version": "0.1", "request_id": "test:graph",
            "actor": {"id": "robot:1", "type": "robot"}, "space": "root",
            "action": {"family": "movement", "name": "enter"}, "context": {},
        }
        unknown_parent = copy.deepcopy(base)
        unknown_parent["spaces"].append({"id": "child", "parent": "missing", "rules": []})
        with self.assertRaises(EvaluationError):
            evaluate(unknown_parent, request)
        duplicate = copy.deepcopy(base)
        duplicate["spaces"].append({"id": "root", "parent": None, "rules": []})
        with self.assertRaises(EvaluationError):
            evaluate(duplicate, request)

    def test_nearest_scope_and_obligation_mutations_are_detectable(self):
        _, policy, request, grants = next(
            item for item in fixture_cases() if item[0]["id"] == "nearest-deny"
        )
        original = evaluate(policy, request, grants)
        mutated = copy.deepcopy(policy)
        next(space for space in mutated["spaces"] if space["id"] == "staff-room")["rules"] = []
        changed = evaluate(mutated, request, grants)
        self.assertEqual(original["decision"], "deny")
        self.assertEqual(changed["decision"], "permit")

        _, obligation_policy, obligation_request, obligation_grants = next(
            item for item in fixture_cases() if item[0]["id"] == "obligation-preserved"
        )
        original_obligation = evaluate(obligation_policy, obligation_request, obligation_grants)
        mutated_obligation = copy.deepcopy(obligation_policy)
        service_desk = next(space for space in mutated_obligation["spaces"] if space["id"] == "service-desk")
        service_desk["rules"][1]["obligations"] = []
        changed_obligation = evaluate(mutated_obligation, obligation_request, obligation_grants)
        self.assertEqual(len(original_obligation["obligations"]), 1)
        self.assertEqual(changed_obligation["obligations"], [])


    def test_boolean_attributes_do_not_match_numeric_values(self):
        policy = {
            "spp_version": "0.1", "policy_id": "urn:test:typed-attributes", "policy_version": 1,
            "authority": {"id": "urn:test:authority"}, "root_space": "root",
            "spaces": [{"id": "root", "parent": None, "rules": [
                {"action": {"family": "movement", "name": "enter"}, "decision": "permit",
                 "actor": {"attributes": {"enabled": 1}}}
            ]}],
        }
        request = {
            "spp_version": "0.1", "request_id": "test:typed-attributes",
            "actor": {"id": "robot:1", "type": "robot", "attributes": {"enabled": True}},
            "space": "root", "action": {"family": "movement", "name": "enter"}, "context": {},
        }
        self.assertEqual(evaluate(policy, request)["decision"], "deny")
        request["actor"]["attributes"]["enabled"] = 1
        self.assertEqual(evaluate(policy, request)["decision"], "permit")


if __name__ == "__main__":
    unittest.main(verbosity=2)
