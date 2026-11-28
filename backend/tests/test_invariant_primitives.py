"""Exact, bounded arithmetic without application or infrastructure state."""

import unittest
from itertools import permutations

from app.invariant_primitives import (
    MAX_AGGREGATE_ITEMS,
    InvariantInputError,
    bounded_difference,
    bounded_sum,
    require_collection,
    require_field,
    require_integer,
)
from app.scenario_assertions import MAX_EXPECTED_INTEGER, MIN_EXPECTED_INTEGER


class InvariantPrimitiveTests(unittest.TestCase):
    def error(self, code, function, *args, **kwargs) -> None:
        with self.assertRaises(InvariantInputError) as caught:
            function(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)
        self.assertEqual(str(caught.exception), code)

    def test_integer_boundaries_and_precision(self) -> None:
        for value in (MIN_EXPECTED_INTEGER, MAX_EXPECTED_INTEGER, 0, (1 << 53) + 1):
            self.assertEqual(require_integer(value), value)
        self.assertEqual(bounded_sum([(1 << 53) + 1, 1]), (1 << 53) + 2)
        for value in (MIN_EXPECTED_INTEGER - 1, MAX_EXPECTED_INTEGER + 1):
            self.error("arithmetic_limit", require_integer, value)

    def test_null_boolean_float_and_string_rejected(self) -> None:
        self.error("null_value", require_integer, None)
        for value in (True, False, 1.0, "1", [], {}, object()):
            self.error("invalid_type", require_integer, value)

    def test_collection_shape_bounds_and_snapshot(self) -> None:
        self.assertEqual(require_collection([], max_items=0), ())
        values = [1, 2]
        snapshot = require_collection(values)
        values.clear()
        self.assertEqual(snapshot, (1, 2))
        self.error("null_value", require_collection, None)
        self.error("insufficient_evidence", require_collection, [], min_items=1)
        self.error(
            "resource_limit", require_collection, [0] * (MAX_AGGREGATE_ITEMS + 1)
        )
        self.assertEqual(
            len(require_collection([0] * MAX_AGGREGATE_ITEMS)), MAX_AGGREGATE_ITEMS
        )
        for value in ({}, "[]", set()):
            self.error("invalid_type", require_collection, value)

    def test_iterators_are_not_consumed(self) -> None:
        def forbidden():
            raise AssertionError("Do not consume arbitrary iterators")
            yield  # pragma: no cover

        self.error("invalid_type", require_collection, forbidden())
        self.error("invalid_type", bounded_sum, forbidden())

    def test_invalid_collection_budgets_are_programmer_errors(self) -> None:
        for kwargs in (
            {"min_items": True},
            {"max_items": True},
            {"min_items": -1},
            {"max_items": MAX_AGGREGATE_ITEMS + 1},
            {"min_items": 2, "max_items": 1},
        ):
            with self.assertRaises(ValueError):
                require_collection([], **kwargs)

    def test_fields_preserve_missing_and_null(self) -> None:
        self.assertIsNone(require_field({"a": None}, "a"))
        self.assertEqual(require_field({"a": 0}, "a"), 0)
        self.error("missing_field", require_field, {}, "a")
        self.error("null_value", require_field, None, "a")
        self.error("invalid_type", require_field, [], "a")
        with self.assertRaises(ValueError):
            require_field({}, 1)

    def test_sum_empty_cancellation_and_order_independence(self) -> None:
        self.assertEqual(bounded_sum([]), 0)
        for values in permutations((MAX_EXPECTED_INTEGER, 1, -1)):
            self.assertEqual(bounded_sum(values), MAX_EXPECTED_INTEGER)
        for values in permutations((MIN_EXPECTED_INTEGER, -1, 1)):
            self.assertEqual(bounded_sum(values), MIN_EXPECTED_INTEGER)
        self.assertEqual(bounded_sum([-1000, 1000]), 0)

    def test_sum_limits_and_invalid_operands(self) -> None:
        self.error("arithmetic_limit", bounded_sum, [MAX_EXPECTED_INTEGER, 1])
        self.error("arithmetic_limit", bounded_sum, [MIN_EXPECTED_INTEGER, -1])
        self.error("invalid_type", bounded_sum, [True])
        self.error("null_value", bounded_sum, [None])
        self.error("resource_limit", bounded_sum, [1, 2], max_items=1)

    def test_difference_boundaries_and_strict_operands(self) -> None:
        self.assertEqual(bounded_difference(1000, 500), 500)
        self.assertEqual(
            bounded_difference(MAX_EXPECTED_INTEGER, MAX_EXPECTED_INTEGER), 0
        )
        self.error("arithmetic_limit", bounded_difference, MAX_EXPECTED_INTEGER, -1)
        self.error("arithmetic_limit", bounded_difference, MIN_EXPECTED_INTEGER, 1)
        self.error("invalid_type", bounded_difference, True, 1)

    def test_errors_cannot_claim_success_or_leak_unknown_codes(self) -> None:
        for code in ("satisfied", "condition_violated", "synthetic-private"):
            with self.assertRaises(ValueError) as caught:
                InvariantInputError(code)
            self.assertNotIn("synthetic-private", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
