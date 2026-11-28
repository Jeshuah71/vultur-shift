"""Conservative matched-history comparison, independent of execution."""

from collections import Counter
from typing import Literal
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import Field

from app.experiment_models import ExperimentRecord
from app.scenario_assertions import AssertionId
from app.scenario_configuration import ScenarioModel

ComparisonReason = Literal[
    "same_experiment",
    "context_mismatch",
    "selection_mismatch",
    "baseline_unverified",
    "baseline_mismatch",
    "workload_mismatch",
    "assertion_spec_mismatch",
    "invariant_spec_mismatch",
    "incomplete_execution",
    "final_configuration_unverified",
    "final_configuration_mismatch",
    "transition_set_mismatch",
    "same_transition_order",
    "incomplete_business_evidence",
    "invariant_context_mismatch",
]


class ComparisonResult(ScenarioModel):
    comparison_id: UUID
    left_id: UUID
    right_id: UUID
    comparable: bool
    status: Literal["observed_divergence", "no_observed_divergence", "incomparable"]
    reasons: tuple[ComparisonReason, ...] = Field(default=(), max_length=18)
    different_invariant_ids: tuple[AssertionId, ...] = Field(default=(), max_length=16)
    business_diverged: bool | None = None
    different_http_operation_ids: tuple[AssertionId, ...] = Field(
        default=(), max_length=32
    )
    http_diverged: bool | None = None
    interpretation: Literal["matched_observation_not_general_causation"] = (
        "matched_observation_not_general_causation"
    )


def _invariant_signature(record: ExperimentRecord) -> dict[str, tuple]:
    return {
        result.invariant_id: (
            result.outcome,
            tuple(
                sorted(
                    (check.check_id, check.outcome, check.code, check.violations)
                    for check in result.checks
                )
            ),
        )
        for result in record.invariants
    }


def compare_experiments(
    left: ExperimentRecord, right: ExperimentRecord
) -> ComparisonResult:
    """Report divergence only after verifying every declared matching prerequisite.

    Fingerprints come from trusted bounded capture, not user assertions. Matching
    fingerprints cannot authenticate fabricated records or rule out hidden inputs.
    """

    left = ExperimentRecord.model_validate(left)
    right = ExperimentRecord.model_validate(right)
    reasons: list[ComparisonReason] = []

    if left.experiment_id == right.experiment_id:
        reasons.append("same_experiment")
    if (left.target_id, left.scope_fingerprint, left.mode, left.cohort) != (
        right.target_id,
        right.scope_fingerprint,
        right.mode,
        right.cohort,
    ):
        reasons.append("context_mismatch")
    if (
        left.identity_fingerprint != right.identity_fingerprint
        and "context_mismatch" not in reasons
    ):
        reasons.append("context_mismatch")
    if (
        left.flag_ids != right.flag_ids
        or left.initial_state_id != right.initial_state_id
    ):
        reasons.append("selection_mismatch")
    if not left.baseline_verified or not right.baseline_verified:
        reasons.append("baseline_unverified")
    elif left.baseline_fingerprint != right.baseline_fingerprint:
        reasons.append("baseline_mismatch")
    for name, code in (
        ("workload_fingerprint", "workload_mismatch"),
        ("assertion_spec_fingerprint", "assertion_spec_mismatch"),
        ("invariant_spec_fingerprint", "invariant_spec_mismatch"),
    ):
        if getattr(left, name) != getattr(right, name):
            reasons.append(code)
    # Equal requests at different transition stages are not matched workloads.
    if (
        tuple(item.sequence for item in left.http_results)
        != tuple(item.sequence for item in right.http_results)
        and "workload_mismatch" not in reasons
    ):
        reasons.append("workload_mismatch")
    if not all(
        record.workload_completed and record.program_completed
        for record in (left, right)
    ):
        reasons.append("incomplete_execution")
    if not all(record.final_configuration_verified for record in (left, right)):
        reasons.append("final_configuration_unverified")
    elif left.final_state_id != right.final_state_id:
        reasons.append("final_configuration_mismatch")

    orders = [
        tuple(
            (item.flag_id, item.previous_value, item.new_value)
            for item in record.transitions
        )
        for record in (left, right)
    ]
    if Counter(orders[0]) != Counter(orders[1]):
        reasons.append("transition_set_mismatch")
    if orders[0] == orders[1]:
        reasons.append("same_transition_order")

    if any(
        not record.final_business_fingerprint
        or not record.invariants
        or any(result.outcome == "unevaluable" for result in record.invariants)
        or any(item.status != "confirmed" for item in record.transitions)
        or any(
            item.request_outcome != "response_received" for item in record.http_results
        )
        for record in (left, right)
    ):
        reasons.append("incomplete_business_evidence")
    contexts = [
        {
            result.invariant_id: (
                result.evaluation.model_dump_json(),
                tuple(sorted(check.check_id for check in result.checks)),
            )
            for result in record.invariants
        }
        for record in (left, right)
    ]
    if contexts[0] != contexts[1]:
        reasons.append("invariant_context_mismatch")

    identity = uuid5(
        NAMESPACE_URL,
        f"vultur-comparison-v1:{left.experiment_id}:{right.experiment_id}",
    )
    if reasons:
        return ComparisonResult(
            comparison_id=identity,
            left_id=left.experiment_id,
            right_id=right.experiment_id,
            comparable=False,
            status="incomparable",
            reasons=tuple(reasons),
        )

    left_checks, right_checks = _invariant_signature(left), _invariant_signature(right)
    different = tuple(
        sorted(name for name in left_checks if left_checks[name] != right_checks[name])
    )
    business_diverged = (
        left.final_business_fingerprint != right.final_business_fingerprint
    )
    # Compare stable HTTP outcomes, not noisy elapsed times. Workload positions
    # were matched above; operation IDs are report labels, not executable data.
    http_differences = tuple(
        a.operation_id
        for a, b in zip(left.http_results, right.http_results)
        if (a.status, a.code, a.status_code, a.failed_assertion_ids)
        != (b.status, b.code, b.status_code, b.failed_assertion_ids)
    )
    return ComparisonResult(
        comparison_id=identity,
        left_id=left.experiment_id,
        right_id=right.experiment_id,
        comparable=True,
        status="observed_divergence"
        if business_diverged or different or http_differences
        else "no_observed_divergence",
        different_invariant_ids=different,
        business_diverged=business_diverged,
        different_http_operation_ids=http_differences,
        http_diverged=bool(http_differences),
    )
