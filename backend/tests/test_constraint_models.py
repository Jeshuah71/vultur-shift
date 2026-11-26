"""Declarative constraint structure, immutability and parser resource guards."""

import unittest

from pydantic import ValidationError

from app.constraint_models import MAX_CONSTRAINTS, ConstraintSet, FlagCondition
from app.state_generator import MAX_FLAG_ID, MAX_FLAGS


class ConstraintModelTests(unittest.TestCase):
    def rule(self, identifier="dependency") -> dict:
        return {
            "rule_id": identifier,
            "conditions": [
                {"flag_id": 1, "value": True}, {"flag_id": 2, "value": False},
            ],
        }

    def test_json_lists_normalized_and_input_aliases_not_retained(self) -> None:
        payload = {"rules": [self.rule()]}
        constraints = ConstraintSet.model_validate(payload)
        self.assertIsInstance(constraints.rules, tuple)
        self.assertIsInstance(constraints.rules[0].conditions, tuple)
        self.assertEqual(constraints.rules[0].kind, "forbid")
        payload["rules"][0]["conditions"][0]["value"] = False
        self.assertTrue(constraints.rules[0].conditions[0].value)
        with self.assertRaises(ValidationError):
            constraints.rules = ()
        with self.assertRaises(ValidationError):
            constraints.rules[0].conditions[0].value = False

    def test_strict_boolean_and_identifier_values(self) -> None:
        for value in ("true", 1, 0, None, 1.0):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                FlagCondition(flag_id=1, value=value)
        for identifier in (True, 0, -1, "1", MAX_FLAG_ID + 1):
            with self.subTest(identifier=identifier), self.assertRaises(
                ValidationError
            ):
                FlagCondition(flag_id=identifier, value=True)

    def test_unknown_operators_and_expression_fields_rejected(self) -> None:
        for overrides in (
            {"kind": "expression"}, {"expression": "flag1 and not flag2"},
            {"callback": "synthetic_function"}, {"rule_id": "invalid rule id"},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ValidationError):
                ConstraintSet.model_validate({"rules": [{**self.rule(), **overrides}]})

    def test_repeated_flag_references_rejected(self) -> None:
        for value in (True, False):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                ConstraintSet.model_validate({"rules": [{
                    "rule_id": "duplicate_flag", "conditions": [
                        {"flag_id": 1, "value": True}, {"flag_id": 1, "value": value},
                    ],
                }]})

    def test_duplicate_names_and_order_independent_definitions_rejected(self) -> None:
        first = self.rule()
        duplicate_name = {
            "rule_id": first["rule_id"],
            "conditions": [{"flag_id": 3, "value": True}],
        }
        duplicate_definition = {
            **self.rule("other_name"),
            "conditions": list(reversed(first["conditions"])),
        }
        for other in (duplicate_name, duplicate_definition):
            with self.subTest(other=other), self.assertRaises(ValidationError):
                ConstraintSet.model_validate({"rules": [first, other]})

    def test_rule_and_condition_limits(self) -> None:
        rules = [{
            "rule_id": f"rule_{number}",
            "conditions": [
                {"flag_id": index + 1, "value": bool(number & (1 << index))}
                for index in range(5)
            ],
        } for number in range(MAX_CONSTRAINTS)]
        self.assertEqual(len(ConstraintSet.model_validate({"rules": rules}).rules), 32)
        with self.assertRaises(ValidationError):
            ConstraintSet.model_validate({"rules": [{}] * (MAX_CONSTRAINTS + 1)})
        for count in (0, MAX_FLAGS + 1):
            with self.subTest(count=count), self.assertRaises(ValidationError):
                ConstraintSet.model_validate({"rules": [{
                    "rule_id": "bounded", "conditions": [
                        {"flag_id": index + 1, "value": True} for index in range(count)
                    ],
                }]})

    def test_empty_rules_and_nonfinite_input_containers(self) -> None:
        self.assertEqual(ConstraintSet().rules, ())
        self.assertEqual(ConstraintSet.model_validate({"rules": []}).rules, ())

        def forbidden_iterator():
            raise AssertionError("Parser must not consume arbitrary iterators")
            yield self.rule()

        for rules in (None, {}, "rules", forbidden_iterator()):
            with self.subTest(rules_type=type(rules)), self.assertRaises(
                ValidationError
            ):
                ConstraintSet.model_validate({"rules": rules})
