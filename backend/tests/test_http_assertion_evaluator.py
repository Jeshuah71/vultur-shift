"""Pure status/JSON comparisons with safe reporting and no transport."""

import unittest

from pydantic import ValidationError

from app.http_assertion_evaluator import evaluate_assertions
from app.scenario_assertions import ResponseExpectations, StatusAssertion


class HttpAssertionEvaluatorTests(unittest.TestCase):
    def json_result(self, document: object, expected: object, path=()):
        expectations = ResponseExpectations(
            assertions=[
                {
                    "kind": "json_value",
                    "assertion_id": "value",
                    "path": path,
                    "expected": expected,
                }
            ]
        )
        return evaluate_assertions(expectations, status_code=200, document=document)[0]

    def test_status_success_and_failure(self) -> None:
        expectations = ResponseExpectations(
            assertions=[
                {
                    "kind": "status",
                    "assertion_id": "status",
                    "expected": 200,
                }
            ]
        )
        for status, code in ((200, "matched"), (404, "status_mismatch")):
            result = evaluate_assertions(expectations, status_code=status)[0]
            self.assertEqual(result.code, code)
            self.assertEqual(result.actual.scalar, status)

    def test_http_200_can_fail_json_assertion(self) -> None:
        result = self.json_result({"balance": 98000}, 99000, ("balance",))
        self.assertEqual(result.code, "value_mismatch")
        self.assertFalse(result.passed)

    def test_nested_objects_arrays_and_literal_numeric_keys(self) -> None:
        document = {"accounts": [{"balance": 99000}], "0": "object-key"}
        self.assertTrue(
            self.json_result(document, 99000, ("accounts", 0, "balance")).passed
        )
        self.assertTrue(self.json_result(document, "object-key", ("0",)).passed)
        self.assertEqual(self.json_result(document, None, (0,)).code, "missing_value")
        self.assertEqual(self.json_result(["x"], "x", ("0",)).code, "missing_value")

    def test_missing_null_wrong_container_and_out_of_range(self) -> None:
        self.assertTrue(self.json_result({"a": None}, None, ("a",)).passed)
        for document, path in (
            ({}, ("a",)),
            ({"a": None}, ("a", "b")),
            ({"a": []}, ("a", 0)),
            ([1], (1,)),
        ):
            result = self.json_result(document, None, path)
            self.assertEqual(result.code, "missing_value")
            self.assertEqual(result.actual.kind, "missing")
        self.assertTrue(self.json_result(None, None).passed)

    def test_exact_scalar_comparison_oracle(self) -> None:
        values = (None, True, False, 0, 1, "0", "1", "")
        for actual in values:
            for expected in values:
                result = self.json_result(actual, expected)
                code = (
                    "type_mismatch"
                    if type(actual) is not type(expected)
                    else "matched"
                    if actual == expected
                    else "value_mismatch"
                )
                self.assertEqual(result.code, code)

    def test_redaction_container_summaries_and_numeric_limits(self) -> None:
        result = self.json_result("synthetic-private-response", "expected")
        self.assertEqual(result.actual.kind, "string")
        self.assertEqual(result.actual.size, 26)
        self.assertNotIn("synthetic-private-response", result.model_dump_json())
        for actual, kind, size in (({}, "object", 0), ([1, 2], "array", 2)):
            result = self.json_result(actual, None)
            self.assertEqual(result.actual.kind, kind)
            self.assertEqual(result.actual.size, size)
        self.assertEqual(self.json_result(1.0, 1).code, "type_mismatch")
        large = self.json_result(1 << 64, 1)
        self.assertIsNone(large.actual.scalar)
        self.assertEqual(large.code, "value_mismatch")

    def test_invalid_status_missing_document_and_non_json_values(self) -> None:
        for status in (True, "200", 99, 600):
            with self.assertRaises(ValueError):
                evaluate_assertions(ResponseExpectations(), status_code=status)
        expectations = ResponseExpectations(
            assertions=[
                {
                    "kind": "json_value",
                    "assertion_id": "a",
                    "path": [],
                    "expected": None,
                }
            ]
        )
        with self.assertRaises(ValueError):
            evaluate_assertions(expectations, status_code=200)
        for document in (float("nan"), float("inf"), object()):
            with self.assertRaises(ValueError):
                evaluate_assertions(expectations, status_code=200, document=document)

    def test_order_empty_setup_and_bypass_revalidation(self) -> None:
        self.assertEqual(
            evaluate_assertions(ResponseExpectations(), status_code=200), ()
        )
        expectations = ResponseExpectations(
            assertions=[
                {"kind": "status", "assertion_id": "second", "expected": 201},
                {"kind": "status", "assertion_id": "first", "expected": 200},
            ]
        )
        results = evaluate_assertions(expectations, status_code=200)
        self.assertEqual(tuple(r.assertion_id for r in results), ("second", "first"))
        invalid = StatusAssertion.model_construct(assertion_id="a", expected=True)
        invalid_outer = ResponseExpectations.model_construct(assertions=(invalid,))
        with self.assertRaises(ValidationError):
            evaluate_assertions(invalid_outer, status_code=200)


if __name__ == "__main__":
    unittest.main()
