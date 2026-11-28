"""Reusable deterministic checks independent of any Bank schema."""

import unittest
from itertools import product

from pydantic import ValidationError

from app.invariant_checks import (
    check_integer_equal,
    check_nonnegative,
    check_sum_equal,
    combine_checks,
    evaluated_check,
    unevaluable_check,
)
from app.invariant_primitives import InvariantInputError
from app.scenario_identities import EnvironmentEvaluation


class InvariantCheckTests(unittest.TestCase):
    def test_integer_equality_and_strict_types(self) -> None:
        self.assertEqual(check_integer_equal("a", 10, 10).outcome, "passed")
        failed = check_integer_equal("a", 9, 10)
        self.assertEqual(
            (failed.outcome, failed.checked_items, failed.violations),
            ("violated", 1, 1),
        )
        for value, code in (
            (True, "invalid_type"),
            ("1", "invalid_type"),
            (1.0, "invalid_type"),
            (None, "null_value"),
            (1 << 63, "arithmetic_limit"),
        ):
            for actual, expected in ((value, 1), (1, value)):
                result = check_integer_equal("a", actual, expected)
                self.assertEqual(result.outcome, "unevaluable")
                self.assertEqual(result.code, code)
                self.assertIsNone(result.violations)

    def test_sum_conservation_precision_and_empty_identity(self) -> None:
        self.assertEqual(check_sum_equal("a", [-1000, 1000], 0).outcome, "passed")
        self.assertEqual(check_sum_equal("a", [1000], 0).outcome, "violated")
        self.assertEqual(check_sum_equal("a", [], 0).outcome, "passed")
        result = check_sum_equal("a", [(1 << 53) + 1, 1], (1 << 53) + 2)
        self.assertEqual(result.outcome, "passed")

    def test_sum_invalid_overflow_and_resource_cases(self) -> None:
        for values, code in (
            (None, "null_value"),
            ([True], "invalid_type"),
            ([None], "null_value"),
            ([0] * 4097, "resource_limit"),
            ([(1 << 63) - 1, 1], "arithmetic_limit"),
        ):
            result = check_sum_equal("a", values, 0)
            self.assertEqual(result.code, code)
            self.assertEqual(result.checked_items, 0)
            self.assertEqual(result.outcome, "unevaluable")

    def test_nonnegative_counts_and_vacuous_empty_domain(self) -> None:
        result = check_nonnegative("a", [1, -1, 0, -2])
        self.assertEqual((result.checked_items, result.violations), (4, 2))
        self.assertEqual(result.outcome, "violated")
        self.assertEqual(check_nonnegative("a", [0, 1]).outcome, "passed")
        result = check_nonnegative("a", [])
        self.assertEqual((result.outcome, result.checked_items), ("passed", 0))

    def test_nonnegative_invalid_values_never_report_partial_pass(self) -> None:
        for values, code in (
            ([0, True], "invalid_type"),
            ([0, None], "null_value"),
            (None, "null_value"),
            ([1 << 63], "arithmetic_limit"),
        ):
            result = check_nonnegative("a", values)
            self.assertEqual(result.code, code)
            self.assertEqual(result.outcome, "unevaluable")
            self.assertEqual(result.checked_items, 0)

    def test_aggregate_precedence_is_deterministic(self) -> None:
        for outcomes in product(("passed", "violated", "unevaluable"), repeat=3):
            checks = [
                unevaluable_check(str(i), "missing_field")
                if outcome == "unevaluable"
                else evaluated_check(
                    str(i), checked_items=1, violations=int(outcome == "violated")
                )
                for i, outcome in enumerate(outcomes)
            ]
            result = combine_checks("rule", EnvironmentEvaluation(), checks)
            expected = (
                "unevaluable"
                if "unevaluable" in outcomes
                else "violated"
                if "violated" in outcomes
                else "passed"
            )
            self.assertEqual(result.outcome, expected)
            self.assertEqual(
                result, combine_checks("rule", EnvironmentEvaluation(), checks)
            )

    def test_result_factories_and_aggregate_revalidate(self) -> None:
        with self.assertRaises(ValidationError):
            evaluated_check("a", checked_items=1, violations=True)
        with self.assertRaises(ValidationError):
            unevaluable_check("a", "satisfied")
        invalid = check_integer_equal("a", 1, 1).model_copy(update={"violations": True})
        with self.assertRaises(ValidationError):
            combine_checks("rule", EnvironmentEvaluation(), [invalid])
        with self.assertRaises(InvariantInputError):
            combine_checks("rule", EnvironmentEvaluation(), [])
        with self.assertRaises(InvariantInputError):
            combine_checks(
                "rule", EnvironmentEvaluation(), [check_integer_equal("a", 1, 1)] * 33
            )

    def test_inputs_not_mutated(self) -> None:
        values = [1, -1]
        check_sum_equal("a", values, 0)
        check_nonnegative("b", values)
        self.assertEqual(values, [1, -1])


if __name__ == "__main__":
    unittest.main()
