"""Pure bounded data and integer operations for invariant evaluators."""

from typing import get_args

from app.invariant_results import InvariantCode
from app.scenario_assertions import (
    MAX_EXPECTED_INTEGER,
    MIN_EXPECTED_INTEGER,
)

MAX_AGGREGATE_ITEMS = 4096


class InvariantInputError(Exception):
    """Report unusable evidence through a fixed, non-sensitive code."""

    def __init__(self, code: InvariantCode) -> None:
        if (
            code not in get_args(InvariantCode)
            or code in {"satisfied", "condition_violated"}
        ):
            raise ValueError("Invalid invariant input error code")
        self.code = code
        super().__init__(code)


def require_integer(value: object) -> int:
    """Accept exact signed-64-bit integers, never coerced numeric values."""

    if value is None:
        raise InvariantInputError("null_value")
    if type(value) is not int:
        # bool inherits from int in Python. isinstance(True, int) would
        # accept it, so monetary operands require an exact type check.
        raise InvariantInputError("invalid_type")
    if not MIN_EXPECTED_INTEGER <= value <= MAX_EXPECTED_INTEGER:
        raise InvariantInputError("arithmetic_limit")
    return value


def require_collection(
    value: object,
    *,
    min_items: int = 0,
    max_items: int = MAX_AGGREGATE_ITEMS,
) -> tuple[object, ...]:
    """Validate and snapshot a finite collection before processing it."""

    if (
        type(max_items) is not int
        or not 0 <= max_items <= MAX_AGGREGATE_ITEMS
        or type(min_items) is not int
        or not 0 <= min_items <= max_items
    ):
        raise ValueError("Invalid invariant collection budget")

    if value is None:
        raise InvariantInputError("null_value")
    if type(value) not in (list, tuple):
        raise InvariantInputError("invalid_type")
    if len(value) > max_items:
        raise InvariantInputError("resource_limit")
    if len(value) < min_items:
        raise InvariantInputError("insufficient_evidence")

    # Never consume arbitrary iterators or callbacks. Copy only after
    # checking the size, so callers cannot expand the processing budget.
    return tuple(value)


def require_field(record: object, name: str) -> object:
    """Read a literal field while preserving missing versus explicit null."""

    if type(name) is not str:
        raise ValueError("A literal field name is required")
    if record is None:
        raise InvariantInputError("null_value")
    if type(record) is not dict:
        raise InvariantInputError("invalid_type")
    if name not in record:
        raise InvariantInputError("missing_field")

    # Return a present None unchanged. The operand-specific validator
    # decides whether null is meaningful or makes the check unevaluable.
    return record[name]


def bounded_sum(
    values: object,
    *,
    max_items: int = MAX_AGGREGATE_ITEMS,
) -> int:
    """Sum bounded integer evidence exactly, without floating-point rounding."""

    items = require_collection(values, max_items=max_items)
    total = 0

    for value in items:
        total += require_integer(value)

    # Python integers do not silently overflow. With at most 4096 bounded
    # operands, this accumulator also has a small, mathematically bounded
    # size. Check the final result rather than each intermediate total:
    # valid cancellation should not depend on input ordering.
    return require_integer(total)


def bounded_difference(left: object, right: object) -> int:
    """Subtract exact operands and reject an out-of-range result."""

    result = require_integer(left) - require_integer(right)
    return require_integer(result)


# Pure functions do not mutate observations, access storage or perform I/O.
# The same evidence and budgets produce the same result or fixed error.
#
# An empty sum is mathematically zero. That does not mean every empty
# business dataset is valid: a banking adapter must require account evidence,
# while an empty ledger can be legitimate immediately after reset.
#
# Integer cents preserve monetary precision. Floating-point values are
# rejected rather than rounded or silently converted.

