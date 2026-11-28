"""Bind private response evidence to declared operations without execution."""

from dataclasses import dataclass, field
from uuid import UUID

from pydantic import ValidationError

from app.http_assertion_engine import HttpAssertionExecution
from app.http_assertion_evaluator import evaluate_assertions
from app.http_operation_results import HttpOperationResult
from app.invariant_primitives import InvariantInputError
from app.scenario_http import HttpOperation
from app.scenario_steps import MAX_SCENARIO_STEPS


@dataclass(frozen=True, slots=True)
class InvariantOperationEvidence:
    """Internal executor-supplied metadata and bounded decoded evidence."""

    operation: HttpOperation = field(repr=False)
    execution: HttpAssertionExecution = field(repr=False)
    sequence: int

    # Sequence 0 is reserved for baseline observation.
    # Program step index i uses sequence i + 1, including configuration slots.
    # This records a trusted caller's chronology assertion, not proof that
    # an untrusted caller actually executed operations in that order.


def require_evidence_document(
    expected_operation: HttpOperation,
    *,
    target_id: UUID,
    sequence: int,
    evidence: InvariantOperationEvidence | None,
    require_passed: bool = False,
) -> object:
    """Require matching metadata, response evidence and assertion consistency."""

    if evidence is None:
        raise InvariantInputError("missing_observation")
    if type(evidence) is not InvariantOperationEvidence:
        raise InvariantInputError("invalid_structure")
    if type(evidence.execution) is not HttpAssertionExecution:
        raise InvariantInputError("invalid_structure")

    if (
        type(target_id) is not UUID
        or target_id.int == 0
        or type(sequence) is not int
        or not 0 <= sequence <= MAX_SCENARIO_STEPS
        or type(require_passed) is not bool
    ):
        raise InvariantInputError("invalid_structure")

    try:
        expected = HttpOperation.model_validate(expected_operation)
        recorded = HttpOperation.model_validate(evidence.operation)
        result = HttpOperationResult.model_validate(evidence.execution.result)
    except (ValidationError, ValueError, TypeError):
        raise InvariantInputError("invalid_structure") from None

    if (
        result.request_outcome != "response_received"
        or result.status not in {"completed", "assertion_failed"}
        or result.status_code is None
        or not evidence.execution.document_available
    ):
        raise InvariantInputError("unavailable_response")

    if (
        result.target_id != target_id
        or result.operation_id != expected.operation_id
        or type(evidence.sequence) is not int
        or evidence.sequence != sequence
    ):
        raise InvariantInputError("context_mismatch")

    try:
        # Canonical typed JSON distinguishes Boolean true from integer 1.
        # Model equality alone can consider those values equal.
        if recorded.model_dump_json() != expected.model_dump_json():
            raise InvariantInputError("context_mismatch")

        recomputed = evaluate_assertions(
            expected.expectations,
            status_code=result.status_code,
            document=evidence.execution.document,
        )
        recorded_results = tuple(
            assertion.model_dump_json() for assertion in result.assertions
        )
        recomputed_results = tuple(
            assertion.model_dump_json() for assertion in recomputed
        )
    except (ValidationError, ValueError, TypeError):
        raise InvariantInputError("invalid_structure") from None

    if recorded_results != recomputed_results:
        raise InvariantInputError("invalid_structure")

    if require_passed and result.status != "completed":
        raise InvariantInputError("insufficient_evidence")

    return evidence.execution.document


# A failed response assertion does not automatically prevent independent
# business evaluation: HTTP 200 can accompany a broken ledger.
# Baseline verification can instead require_passed=True.
#
# A decoded JSON null remains available evidence. Its business projection
# will classify it as null rather than confuse it with a missing response.
#
# Inputs are internal bounded F14 records, not a public deserialization API.
# Metadata checks detect mismatches; they do not authenticate fabricated
# evidence or prove real execution chronology. Future F10 owns capture/order.
#
# This module performs no requests, mutations or invariant calculations.
# Returned documents remain private and are projected into immutable facts.
