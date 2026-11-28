"""Bind internal evidence to declarations without transport or execution."""

import unittest
from dataclasses import replace
from uuid import UUID

from app.http_assertion_engine import HttpAssertionExecution
from app.http_assertion_evaluator import evaluate_assertions
from app.http_operation_results import HttpOperationResult
from app.invariant_evidence import InvariantOperationEvidence, require_evidence_document
from app.invariant_primitives import InvariantInputError
from app.scenario_http import HttpOperation

TARGET_ID = UUID("00000000-0000-4000-8000-000000000001")


def evidence_for(operation, document, sequence=1, status_code=200, target_id=TARGET_ID):
    """Synthetic trusted-capture record, not claimed live execution evidence."""
    assertions = evaluate_assertions(
        operation.expectations, status_code=status_code, document=document
    )
    failed = any(not item.passed for item in assertions)
    result = HttpOperationResult(
        operation_id=operation.operation_id,
        target_id=target_id,
        status="assertion_failed" if failed else "completed",
        code="assertions_failed" if failed else "completed",
        request_outcome="response_received",
        duration_seconds=0.0,
        status_code=status_code,
        assertions=assertions,
    )
    return InvariantOperationEvidence(
        operation, HttpAssertionExecution(result, document), sequence
    )


class InvariantEvidenceTests(unittest.TestCase):
    def operation(self, **overrides):
        return HttpOperation.model_validate(
            {
                "operation_id": "observe",
                "method": "GET",
                "path": "/observe",
                "expectations": {
                    "assertions": [
                        {"kind": "status", "assertion_id": "ok", "expected": 200},
                        {
                            "kind": "json_value",
                            "assertion_id": "value",
                            "path": ["value"],
                            "expected": 1,
                        },
                    ]
                },
                **overrides,
            }
        )

    def require(self, operation, evidence, **kwargs):
        return require_evidence_document(
            operation,
            target_id=kwargs.pop("target_id", TARGET_ID),
            sequence=kwargs.pop("sequence", 1),
            evidence=evidence,
            **kwargs,
        )

    def error(self, code, operation, evidence, **kwargs):
        with self.assertRaises(InvariantInputError) as caught:
            self.require(operation, evidence, **kwargs)
        self.assertEqual(caught.exception.code, code)

    def test_matching_evidence_and_available_null(self) -> None:
        operation = self.operation()
        document = {"value": 1}
        self.assertIs(
            self.require(operation, evidence_for(operation, document)), document
        )
        operation = self.operation(
            expectations={
                "assertions": [
                    {
                        "kind": "json_value",
                        "assertion_id": "null",
                        "path": [],
                        "expected": None,
                    }
                ]
            }
        )
        self.assertIsNone(self.require(operation, evidence_for(operation, None)))

    def test_failed_assertions_allowed_but_verified_baseline_can_require_pass(
        self,
    ) -> None:
        operation = self.operation()
        evidence = evidence_for(operation, {"value": 2})
        self.assertEqual(self.require(operation, evidence), {"value": 2})
        self.error("insufficient_evidence", operation, evidence, require_passed=True)

    def test_missing_or_wrong_evidence_objects(self) -> None:
        operation = self.operation()
        self.error("missing_observation", operation, None)
        self.error("invalid_structure", operation, {})
        evidence = evidence_for(operation, {"value": 1})
        self.error("invalid_structure", operation, replace(evidence, execution=None))

    def test_target_operation_and_sequence_mismatches(self) -> None:
        operation = self.operation()
        evidence = evidence_for(operation, {"value": 1})
        self.error("context_mismatch", operation, evidence, target_id=UUID(int=2))
        for sequence in (True, 0, 2):
            self.error(
                "context_mismatch", operation, replace(evidence, sequence=sequence)
            )
        changed = operation.model_copy(update={"operation_id": "other"})
        self.error("context_mismatch", changed, evidence)

    def test_full_operation_metadata_preserves_boolean_integer_distinction(
        self,
    ) -> None:
        first = self.operation(
            method="POST",
            path="/transactions",
            body_fields=[{"name": "amount", "value": True}],
        )
        second = self.operation(
            method="POST",
            path="/transactions",
            body_fields=[{"name": "amount", "value": 1}],
        )
        self.error("context_mismatch", second, evidence_for(first, {"value": 1}))

    def test_changed_document_or_omitted_results_are_rejected(self) -> None:
        operation = self.operation()
        evidence = evidence_for(operation, {"value": 1})
        changed = replace(evidence.execution, document={"value": 2})
        self.error("invalid_structure", operation, replace(evidence, execution=changed))
        result = evidence.execution.result.model_copy(update={"assertions": ()})
        changed = replace(evidence.execution, result=result)
        self.error("invalid_structure", operation, replace(evidence, execution=changed))

    def test_unavailable_response_and_missing_decoded_document(self) -> None:
        operation = self.operation()
        evidence = evidence_for(operation, {"value": 1})
        unavailable = HttpOperationResult(
            operation_id="observe",
            target_id=TARGET_ID,
            status="timeout",
            code="request_timeout",
            request_outcome="unknown",
            duration_seconds=0.0,
        )
        self.error(
            "unavailable_response",
            operation,
            replace(evidence, execution=HttpAssertionExecution(unavailable)),
        )
        self.error(
            "unavailable_response",
            operation,
            replace(
                evidence, execution=HttpAssertionExecution(evidence.execution.result)
            ),
        )

    def test_revalidation_and_invalid_expected_metadata(self) -> None:
        operation = self.operation()
        evidence = evidence_for(operation, {"value": 1})
        invalid = operation.model_copy(update={"timeout_seconds": True})
        self.error("invalid_structure", invalid, evidence)
        self.error("invalid_structure", operation, evidence, sequence=True)
        self.error("invalid_structure", operation, evidence, require_passed=1)
        self.error("invalid_structure", operation, evidence, target_id=UUID(int=0))

    def test_redaction_of_record_repr_and_baseline_sequence_zero(self) -> None:
        operation = self.operation()
        evidence = evidence_for(
            operation, {"value": 1, "secret": "synthetic-private"}, sequence=0
        )
        self.assertNotIn("synthetic-private", repr(evidence))
        self.require(operation, evidence, sequence=0, require_passed=True)


if __name__ == "__main__":
    unittest.main()
