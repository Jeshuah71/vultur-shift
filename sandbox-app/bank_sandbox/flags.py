"""No SDK, credentials, environment loading or network calls in mock mode."""

from collections.abc import Mapping
from typing import Protocol

from bank_sandbox.models import FLAG_NAMES


class FlagEvaluator(Protocol):
    """Boundary for a future adapter around a Flagsmith evaluated flag set.

    Fetch a complete evaluated set once per operation, then expose this method.
    A real adapter still needs verified SDK/identity/freshness contracts; merely
    matching this shape does not prove compatibility or authorize mutations.
    """

    def is_feature_enabled(self, feature_name: str) -> bool: ...


class MockFlagEvaluator:
    def __init__(self, values: Mapping[str, bool]) -> None:
        if set(values) != set(FLAG_NAMES):
            raise ValueError("Incomplete mock flags")
        if any(type(value) is not bool for value in values.values()):
            raise ValueError("Mock values must be Boolean")
        self._values = dict(values)

    def is_feature_enabled(self, feature_name: str) -> bool:
        # Unknown names fail explicitly instead of silently disabling a feature.
        return self._values[feature_name]


def evaluate_flags(evaluator: FlagEvaluator) -> dict[str, bool]:
    values = {name: evaluator.is_feature_enabled(name) for name in FLAG_NAMES}
    if any(type(value) is not bool for value in values.values()):
        raise ValueError("Evaluator must return Boolean values")
    return values
