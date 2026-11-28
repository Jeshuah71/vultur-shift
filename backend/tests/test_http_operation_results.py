"""Operation outcome classification without transport execution."""

import unittest
from uuid import UUID

from pydantic import ValidationError

from app.http_assertion_models import AssertionResult
from app.http_operation_results import (
    RESPONSE_CODES,
    SAFETY_CODES,
    HttpOperationResult,
)


class HttpOperationResultTests(unittest.TestCase):
    def result(self, **overrides: object) -> HttpOperationResult:
        return HttpOperationResult.model_validate({
            "operation_id": "observe",
            "target_id": UUID("00000000-0000-4000-8000-000000000001"),
            "status": "completed", "code": "completed",
            "request_outcome": "response_received", "duration_seconds": 0.25,
            "status_code": 200, **overrides,
        })

    def assertion(self, matched: bool = True) -> dict:
        return {"assertion_id": "status", "kind": "status", "expected": 200,
                "actual": {"kind": "integer", "scalar": 200 if matched else 404},
                "code": "matched" if matched else "status_mismatch"}

    def test_completed_setup_and_assertions_round_trip(self) -> None:
        self.result()
        result = self.result(assertions=[self.assertion()])
        self.assertEqual(
            HttpOperationResult.model_validate_json(result.model_dump_json()), result
        )

    def test_failure_requires_failed_assertions(self) -> None:
        self.result(status="assertion_failed", code="assertions_failed",
                    status_code=404, assertions=[self.assertion(False)])
        for assertions in ([], [self.assertion()]):
            with self.assertRaises(ValidationError):
                self.result(status="assertion_failed", code="assertions_failed",
                            assertions=assertions)
        with self.assertRaises(ValidationError):
            self.result(assertions=[self.assertion(False)])

    def test_safety_and_response_codes_have_fixed_classification(self) -> None:
        for code in SAFETY_CODES:
            self.result(status="safety_rejected", code=code,
                        request_outcome="not_sent", status_code=None)
            with self.assertRaises(ValidationError):
                self.result(code=code)
        for code in RESPONSE_CODES:
            self.result(status="invalid_response", code=code)
            with self.assertRaises(ValidationError):
                self.result(code=code)

    def test_timeout_transport_outcomes_are_unknown_not_unsent(self) -> None:
        for status, code in (("timeout", "request_timeout"),
                             ("transport_error", "transport_error")):
            self.result(status=status, code=code, request_outcome="unknown",
                        status_code=None)
            # A timeout while reading may occur after response headers arrive.
            self.result(status=status, code=code, request_outcome="unknown")
            for outcome in ("not_sent", "response_received"):
                with self.assertRaises(ValidationError):
                    self.result(status=status, code=code, request_outcome=outcome,
                                status_code=None)

    def test_identifiers_status_and_evidence_cannot_conflict(self) -> None:
        for overrides in ({"operation_id": None}, {"target_id": None},
                          {"target_id": UUID(int=0)}, {"status_code": None},
                          {"status_code": True}, {"status_code": 600},
                          {"request_outcome": "not_sent"}):
            with self.subTest(overrides=overrides), self.assertRaises(ValidationError):
                self.result(**overrides)
        with self.assertRaises(ValidationError):
            self.result(status="safety_rejected", code="invalid_operation")

    def test_status_assertions_agree_with_enclosing_response(self) -> None:
        contradictory = self.assertion()
        contradictory["expected"] = 201
        contradictory["actual"]["scalar"] = 201
        with self.subTest(status="completed"), self.assertRaises(ValidationError):
            self.result(status_code=200, assertions=[contradictory])
        with self.subTest(status="assertion_failed"), self.assertRaises(
            ValidationError
        ):
            self.result(status="assertion_failed", code="assertions_failed",
                        status_code=200, assertions=[self.assertion(False)])

    def test_durations_are_finite_nonnegative(self) -> None:
        self.result(duration_seconds=0.0)
        for duration in (-1.0, float("nan"), float("inf"), "1", True):
            with self.assertRaises(ValidationError):
                self.result(duration_seconds=duration)

    def test_duplicates_limits_and_unevaluated_assertions_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            self.result(assertions=[self.assertion(), self.assertion()])
        with self.assertRaises(ValidationError):
            self.result(assertions=[self.assertion()] * 33)
        with self.assertRaises(ValidationError):
            self.result(status="invalid_response", code="invalid_json",
                        assertions=[self.assertion()])

    def test_unknown_fields_immutability_and_nested_revalidation(self) -> None:
        for field in ("headers", "raw_body", "exception", "credentials"):
            with self.assertRaises(ValidationError):
                self.result(**{field: "synthetic-private"})
        result = self.result()
        with self.assertRaises(ValidationError):
            result.status_code = 404
        invalid = AssertionResult.model_construct(**{
            **self.assertion(), "expected": True,
        })
        with self.assertRaises(ValidationError):
            self.result(assertions=(invalid,))


if __name__ == "__main__":
    unittest.main()
