"""Safe result shapes without HTTP requests or evaluator implementation."""

import unittest

from pydantic import ValidationError

from app.http_assertion_models import ActualValueSummary, AssertionResult
from app.scenario_http import MAX_RESPONSE_BYTES


class HttpAssertionModelTests(unittest.TestCase):
    def result(self, **overrides: object) -> AssertionResult:
        return AssertionResult.model_validate({
            "assertion_id": "status", "kind": "status", "expected": 200,
            "actual": {"kind": "integer", "scalar": 200}, "code": "matched",
            **overrides,
        })

    def test_status_results_and_round_trip(self) -> None:
        passed = self.result()
        self.assertTrue(passed.passed)
        failed = self.result(actual={"kind": "integer", "scalar": 404},
                             code="status_mismatch")
        self.assertFalse(failed.passed)
        self.assertEqual(
            AssertionResult.model_validate_json(failed.model_dump_json()), failed
        )

    def test_strict_scalar_types_and_summary_kinds(self) -> None:
        for kind, scalar in (("boolean", True), ("boolean", False),
                             ("integer", 1), ("integer", 0)):
            result = ActualValueSummary(kind=kind, scalar=scalar)
            self.assertIs(type(result.scalar), type(scalar))
        for kind, scalar in (("boolean", 1), ("integer", True),
                             ("string", "synthetic-private"), ("null", 1),
                             ("array", 1), ("number", 1.5)):
            with self.subTest(kind=kind), self.assertRaises(ValidationError):
                ActualValueSummary(kind=kind, scalar=scalar)

    def test_missing_null_and_unavailable_remain_distinct(self) -> None:
        for kind in ("missing", "null", "unavailable"):
            self.assertEqual(ActualValueSummary(kind=kind).kind, kind)
        result = self.result(kind="json_value", expected=None,
                             actual={"kind": "null"})
        self.assertTrue(result.passed)
        result = self.result(kind="json_value", expected=None,
                             actual={"kind": "missing"}, code="missing_value")
        self.assertFalse(result.passed)
        for kind in ("missing", "unavailable"):
            with self.assertRaises(ValidationError):
                self.result(kind="json_value", actual={"kind": kind})

    def test_size_bounds_and_kind_restrictions(self) -> None:
        for kind in ("string", "object", "array"):
            for size in (0, MAX_RESPONSE_BYTES):
                ActualValueSummary(kind=kind, size=size)
            for size in (-1, MAX_RESPONSE_BYTES + 1, True, 1.0, "1"):
                with self.assertRaises(ValidationError):
                    ActualValueSummary(kind=kind, size=size)
        for kind in ("null", "missing", "integer", "boolean", "number"):
            with self.assertRaises(ValidationError):
                ActualValueSummary(kind=kind, size=1)

    def test_result_codes_status_bounds_and_unknown_fields(self) -> None:
        for expected in (True, "200", 200.0, 99, 600, None):
            with self.assertRaises(ValidationError):
                self.result(expected=expected)
        for overrides in ({"code": "unknown"}, {"kind": "unknown"},
                          {"code": "missing_value", "actual": {"kind": "null"}},
                          {"kind": "json_value", "code": "status_mismatch"},
                          {"raw_body": "synthetic-private"}):
            with self.assertRaises(ValidationError):
                self.result(**overrides)
        with self.assertRaises(ValidationError):
            ActualValueSummary(kind="string", content="synthetic-private")

    def test_safe_string_summary_and_expected_repr(self) -> None:
        result = self.result(kind="json_value", expected="declared-value",
                             actual={"kind": "string", "size": 17},
                             code="value_mismatch")
        self.assertNotIn("declared-value", repr(result))
        self.assertNotIn("synthetic-private", result.model_dump_json())
        self.assertEqual(result.model_dump()["expected"], "declared-value")

    def test_immutability_and_nested_bypass_revalidation(self) -> None:
        result = self.result()
        with self.assertRaises(ValidationError):
            result.code = "status_mismatch"
        with self.assertRaises(ValidationError):
            result.actual.scalar = 404
        invalid = ActualValueSummary.model_construct(kind="integer", scalar=True)
        with self.assertRaises(ValidationError):
            self.result(actual=invalid)

    def test_status_results_require_real_status_and_consistent_code(self) -> None:
        for actual in ({"kind": "null"}, {"kind": "string", "size": 3},
                       {"kind": "object", "size": 0},
                       {"kind": "boolean", "scalar": True},
                       {"kind": "integer"}, {"kind": "integer", "scalar": 99},
                       {"kind": "integer", "scalar": 600},
                       {"kind": "integer", "scalar": 404}):
            with self.subTest(actual=actual), self.assertRaises(ValidationError):
                self.result(actual=actual)
        with self.assertRaises(ValidationError):
            self.result(code="status_mismatch")

    def test_json_matched_cannot_contradict_known_type_or_scalar(self) -> None:
        for expected, actual in (
            (True, {"kind": "integer", "scalar": 1}),
            (1, {"kind": "boolean", "scalar": True}),
            (None, {"kind": "string", "size": 0}),
            ("200", {"kind": "integer", "scalar": 200}),
            (True, {"kind": "boolean", "scalar": False}),
            (1, {"kind": "integer", "scalar": 2}),
            (1, {"kind": "integer"}),
        ):
            with self.subTest(expected=expected), self.assertRaises(ValidationError):
                self.result(kind="json_value", expected=expected, actual=actual)


if __name__ == "__main__":
    unittest.main()
