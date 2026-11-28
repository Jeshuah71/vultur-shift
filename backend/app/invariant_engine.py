"""Evaluate scenario invariants from previously captured HTTP evidence."""

from app.bank_idempotency_checks import IDEMPOTENCY_CHECK_IDS
from app.bank_invariant_evaluator import (
    evaluate_bank_consistency,
    evaluate_bank_idempotency,
)
from app.invariant_checks import combine_checks, unevaluable_check
from app.invariant_evidence import (
    InvariantOperationEvidence,
    require_evidence_document,
)
from app.invariant_primitives import InvariantInputError
from app.invariant_results import (
    InvariantCode,
    InvariantEvaluationResult,
)
from app.scenario_http import HttpOperation
from app.scenario_identities import IdentityEvaluation
from app.scenario_invariant_validation import validate_invariant_references
from app.scenario_invariants import (
    BankConsistencyInvariant,
    InvariantModel,
)
from app.scenario_models import ScenarioDefinition
from app.scenario_steps import MAX_HTTP_OPERATIONS


def baseline_observation_operation(
    scenario: ScenarioDefinition,
) -> HttpOperation:
    """Build the canonical environment-level baseline observation."""

    # This creates a declaration only. The future runner must execute it
    # after establishing the baseline and capture its evidence at slot 0.
    return HttpOperation(
        operation_id="baseline-observe",
        method="GET",
        purpose="verification",
        path=scenario.target.registration.observation.path,
        expectations=scenario.baseline.observation_expectations,
    )


def _unavailable(
    rule: InvariantModel,
    check_ids: tuple[str, ...],
    code: InvariantCode,
) -> InvariantEvaluationResult:
    """Fail closed: unavailable evidence cannot establish a passing rule."""

    return combine_checks(
        rule.invariant_id,
        rule.evaluation,
        tuple(unevaluable_check(name, code) for name in check_ids),
    )


def evaluate_scenario_invariants(
    declaration: ScenarioDefinition,
    *,
    evidence: dict[str, InvariantOperationEvidence],
    baseline_evidence: InvariantOperationEvidence | None = None,
) -> tuple[InvariantEvaluationResult, ...]:
    """Resolve declared references and evaluate bounded, private evidence."""

    scenario = ScenarioDefinition.model_validate(declaration)
    validate_invariant_references(scenario)

    # This is an internal evaluation boundary, not an execution endpoint.
    # F13 target/continuity validation and F29-F32 authorization remain
    # mandatory before any future runner sends requests or changes flags.
    if type(evidence) is not dict:
        raise ValueError("Evidence must be an operation mapping")
    if len(evidence) > MAX_HTTP_OPERATIONS:
        raise ValueError("Evidence operation budget exceeded")
    if any(type(identifier) is not str for identifier in evidence):
        raise ValueError("Evidence identifiers must be strings")

    operations: dict[str, tuple[int, HttpOperation]] = {}
    for index, step in enumerate(scenario.program.steps):
        if isinstance(step, HttpOperation):
            # Configuration steps also occupy sequence slots.
            operations[step.operation_id] = (index + 1, step)

    if any(identifier not in operations for identifier in evidence):
        raise ValueError("Evidence references an undeclared operation")

    cohorts = {
        identity.cohort_id
        for identity in scenario.identities.identities
    }
    contexts = [
        rule.evaluation for rule in scenario.invariants
    ]
    contexts.extend(
        operation.evaluation
        for _, operation in operations.values()
    )
    for context in contexts:
        if (
            isinstance(context, IdentityEvaluation)
            and context.cohort_id not in cohorts
        ):
            raise ValueError("Evaluation references an undeclared cohort")

    def document_for(identifier: str) -> object:
        """Bind a response to its exact declaration, target and slot."""

        sequence, operation = operations[identifier]
        return require_evidence_document(
            operation,
            target_id=scenario.target.target_id,
            sequence=sequence,
            evidence=evidence.get(identifier),
        )

    results: list[InvariantEvaluationResult] = []

    # Deterministic evaluation preserves declaration order. There are no
    # clocks, retries, random choices or requests in this algorithm.
    for rule in scenario.invariants:
        if isinstance(rule, BankConsistencyInvariant):
            try:
                current_document = document_for(
                    rule.observation_operation_id
                )
            except InvariantInputError as error:
                results.append(
                    _unavailable(rule, rule.checks, error.code)
                )
                continue

            baseline_document: object = None
            baseline_problem: InvariantCode | None = None

            if "account_ledger_agreement" in rule.checks:
                try:
                    # The F13 baseline is environment-level. It cannot
                    # silently serve as a cohort-specific baseline.
                    if isinstance(rule.evaluation, IdentityEvaluation):
                        raise InvariantInputError("context_mismatch")

                    baseline_document = require_evidence_document(
                        baseline_observation_operation(scenario),
                        target_id=scenario.target.target_id,
                        sequence=0,
                        evidence=baseline_evidence,
                        require_passed=True,
                    )
                except InvariantInputError as error:
                    baseline_problem = error.code

            results.append(
                evaluate_bank_consistency(
                    rule,
                    current_document,
                    baseline_document=baseline_document,
                    baseline_problem=baseline_problem,
                )
            )
            continue

        try:
            first_document = document_for(rule.first_operation_id)
            before_document = document_for(
                rule.before_retry_observation_id
            )
            retry_document = document_for(rule.retry_operation_id)
            after_document = document_for(
                rule.after_retry_observation_id
            )
        except InvariantInputError as error:
            results.append(
                _unavailable(rule, IDEMPOTENCY_CHECK_IDS, error.code)
            )
            continue

        results.append(
            evaluate_bank_idempotency(
                rule,
                first_operation=operations[
                    rule.first_operation_id
                ][1],
                retry_operation=operations[
                    rule.retry_operation_id
                ][1],
                first_document=first_document,
                retry_document=retry_document,
                before_document=before_document,
                after_document=after_document,
            )
        )

    return tuple(results)


# Separation of concerns:
# - F13 declares the experiment.
# - F14 captures bounded HTTP responses.
# - F15 independently evaluates business facts.
# - Future F10 owns execution order and evidence capture.
#
# Trust boundary:
# These internal records come from a trusted capture layer. Matching metadata
# detects mistakes but does not authenticate fabricated evidence or prove
# that reset, configuration changes or chronology actually occurred.
#
# Failed HTTP assertions can still provide usable business evidence.
# Missing or mismatched evidence instead produces an unevaluable result.
# Raw response documents are never included in the returned results.
