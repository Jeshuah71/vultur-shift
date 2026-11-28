"""Evaluate declared Bank invariants from already-bound private documents."""

from app.bank_balance_checks import evaluate_bank_balance_checks
from app.bank_idempotency_checks import (
    IDEMPOTENCY_CHECK_IDS,
    evaluate_bank_idempotency_checks,
)
from app.bank_observation_projection import project_bank_observation
from app.bank_posting_checks import evaluate_bank_posting_check
from app.bank_receipt_facts import BankReceiptFact, project_bank_receipt
from app.invariant_checks import combine_checks, unevaluable_check
from app.invariant_primitives import InvariantInputError
from app.invariant_results import InvariantCode, InvariantEvaluationResult
from app.scenario_http import HttpOperation
from app.scenario_invariants import (
    BankConsistencyInvariant,
    IdempotencyInvariant,
    InvariantModel,
)

_NO_BASELINE = object()


def _failure(
    rule: InvariantModel,
    check_ids: tuple[str, ...],
    code: InvariantCode,
) -> InvariantEvaluationResult:
    return combine_checks(
        rule.invariant_id,
        rule.evaluation,
        tuple(unevaluable_check(identifier, code) for identifier in check_ids),
    )


def evaluate_bank_consistency(
    declaration: BankConsistencyInvariant,
    current_document: object,
    *,
    baseline_document: object = _NO_BASELINE,
    baseline_problem: InvariantCode | None = None,
) -> InvariantEvaluationResult:
    """Evaluate only the consistency checks requested by the declaration."""

    rule = BankConsistencyInvariant.model_validate(declaration)

    try:
        current = project_bank_observation(current_document)
    except InvariantInputError as error:
        return _failure(rule, rule.checks, error.code)

    baseline = None
    problem = baseline_problem

    if problem is None:
        if baseline_document is _NO_BASELINE:
            problem = "missing_observation"
        else:
            try:
                baseline = project_bank_observation(baseline_document)
            except InvariantInputError as error:
                problem = error.code

    results = evaluate_bank_balance_checks(
        current,
        expected_total_cents=rule.expected_total_cents,
        baseline=baseline,
    )
    results["transaction_postings"] = evaluate_bank_posting_check(current)

    if problem is not None:
        results["account_ledger_agreement"] = unevaluable_check(
            "account_ledger_agreement",
            problem,
        )

    return combine_checks(
        rule.invariant_id,
        rule.evaluation,
        tuple(results[identifier] for identifier in rule.checks),
    )


def _require_request_match(
    operation: HttpOperation,
    receipt: BankReceiptFact,
) -> None:
    """Require receipt details to describe the actual declared Bank request."""

    if operation.method != "POST" or operation.path != "/transactions":
        raise InvariantInputError("insufficient_evidence")

    expected = operation.body_object()
    actual = {
        "source": receipt.source,
        "destination": receipt.destination,
        "amount_cents": receipt.amount_cents,
        "idempotency_key": receipt.idempotency_key,
    }
    if set(expected) != set(actual):
        raise InvariantInputError("insufficient_evidence")

    for name, value in actual.items():
        # Exact types matter: declared True must not match amount 1.
        if type(expected[name]) is not type(value) or expected[name] != value:
            raise InvariantInputError("context_mismatch")


def evaluate_bank_idempotency(
    declaration: IdempotencyInvariant,
    *,
    first_operation: HttpOperation,
    retry_operation: HttpOperation,
    first_document: object,
    retry_document: object,
    before_document: object,
    after_document: object,
) -> InvariantEvaluationResult:
    """Evaluate retry effects after matching requests, receipts and facts."""

    rule = IdempotencyInvariant.model_validate(declaration)
    first = HttpOperation.model_validate(first_operation)
    retry = HttpOperation.model_validate(retry_operation)

    try:
        if (
            first.evaluation != rule.evaluation
            or retry.evaluation != rule.evaluation
        ):
            raise InvariantInputError("context_mismatch")

        request_fields = {"method", "path", "body_fields", "evaluation"}
        if first.model_dump_json(include=request_fields) != retry.model_dump_json(
            include=request_fields
        ):
            raise InvariantInputError("context_mismatch")

        first_receipt = project_bank_receipt(first_document)
        retry_receipt = project_bank_receipt(retry_document)
        _require_request_match(first, first_receipt)
        _require_request_match(retry, retry_receipt)

        before = project_bank_observation(before_document)
        after = project_bank_observation(after_document)

    except InvariantInputError as error:
        return _failure(rule, IDEMPOTENCY_CHECK_IDS, error.code)

    results = evaluate_bank_idempotency_checks(
        first_receipt=first_receipt,
        retry_receipt=retry_receipt,
        before=before,
        after=after,
    )
    return combine_checks(
        rule.invariant_id,
        rule.evaluation,
        tuple(results[identifier] for identifier in IDEMPOTENCY_CHECK_IDS),
    )


# Declarations select known algorithms, not executable expressions.
# A malformed declaration is a validation error; malformed business evidence
# becomes an unevaluable result with a fixed code.
#
# Missing baseline evidence affects reconciliation, not unrelated checks.
# Only requested checks contribute to the combined consistency outcome.
#
# These functions assume operation/document provenance was already bound.
# The final F15 service will resolve references and enforce that boundary.
# No requests, retries, flag changes or scenario orchestration occur here.

