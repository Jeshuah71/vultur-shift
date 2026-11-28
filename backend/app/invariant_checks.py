"""Pure reusable invariant comparisons; no application-specific fields."""

from app.invariant_primitives import (
    InvariantInputError,
    bounded_sum,
    require_collection,
    require_integer,
)
from app.invariant_results import (
    MAX_INVARIANT_CHECKS,
    InvariantCheckResult,
    InvariantCode,
    InvariantEvaluationResult,
)
from app.scenario_identities import EvaluationContext


def evaluated_check(
    check_id: str,
    *,
    checked_items: int,
    violations: int,
) -> InvariantCheckResult:
    """Build a consistent result from completed business comparisons."""

    return InvariantCheckResult(
        check_id=check_id,
        outcome="passed" if violations == 0 else "violated",
        code="satisfied" if violations == 0 else "condition_violated",
        checked_items=checked_items,
        violations=violations,
    )


def unevaluable_check(
    check_id: str,
    code: InvariantCode,
) -> InvariantCheckResult:
    """Record insufficient evidence without inventing a violation count."""

    return InvariantCheckResult(
        check_id=check_id,
        outcome="unevaluable",
        code=code,
        checked_items=0,
        violations=None,
    )


def check_integer_equal(
    check_id: str,
    actual: object,
    expected: object,
) -> InvariantCheckResult:
    """Compare exact bounded integers, rejecting Boolean numeric impostors."""

    try:
        left = require_integer(actual)
        right = require_integer(expected)
    except InvariantInputError as error:
        return unevaluable_check(check_id, error.code)

    return evaluated_check(
        check_id,
        checked_items=1,
        violations=int(left != right),
    )


def check_sum_equal(
    check_id: str,
    values: object,
    expected: object,
) -> InvariantCheckResult:
    """Aggregate exactly, then compare once against the declared total."""

    try:
        total = bounded_sum(values)
        expected_total = require_integer(expected)
    except InvariantInputError as error:
        return unevaluable_check(check_id, error.code)

    return check_integer_equal(check_id, total, expected_total)


def check_nonnegative(
    check_id: str,
    values: object,
) -> InvariantCheckResult:
    """Evaluate each integer only after validating the complete collection."""

    try:
        items = require_collection(values)
        integers = tuple(require_integer(value) for value in items)
    except InvariantInputError as error:
        return unevaluable_check(check_id, error.code)

    # Counting our own Boolean comparison results is intentional.
    # This differs from accepting an untrusted Boolean as a money operand.
    violations = sum(value < 0 for value in integers)
    return evaluated_check(
        check_id,
        checked_items=len(integers),
        violations=violations,
    )


def combine_checks(
    invariant_id: str,
    evaluation: EvaluationContext,
    checks: object,
) -> InvariantEvaluationResult:
    """Combine bounded validated checks using conservative precedence."""

    items = require_collection(
        checks,
        min_items=1,
        max_items=MAX_INVARIANT_CHECKS,
    )
    validated = tuple(
        InvariantCheckResult.model_validate(item) for item in items
    )

    if any(check.outcome == "unevaluable" for check in validated):
        outcome = "unevaluable"
    elif any(check.outcome == "violated" for check in validated):
        outcome = "violated"
    else:
        outcome = "passed"

    return InvariantEvaluationResult(
        invariant_id=invariant_id,
        evaluation=evaluation,
        outcome=outcome,
        checks=validated,
    )


# These are deterministic pure checks: no storage, HTTP, clock or mutation.
# They calculate from supplied evidence rather than trust a target's verdict.
#
# Empty sums and empty nonnegative comparisons have mathematical meanings.
# Application adapters must separately require sufficient business evidence.
#
# Missing/invalid operands produce unevaluable results, never successful ones.
# Banking-specific code will supply ledger deltas and account balances;
# these reusable functions do not know those field names or business schemas.


