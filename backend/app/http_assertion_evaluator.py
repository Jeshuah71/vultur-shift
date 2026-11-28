"""Pure response comparisons; no HTTP transport or JSON decoding."""

from math import isfinite

from app.http_assertion_models import (
    ActualValueSummary,
    AssertionCode,
    AssertionResult,
)
from app.scenario_assertions import (
    MAX_EXPECTED_INTEGER,
    MIN_EXPECTED_INTEGER,
    PathSegment,
    ResponseExpectations,
    StatusAssertion,
)

_MISSING = object()
_UNAVAILABLE = object()


def _resolve_path(
    document: object,
    path: tuple[PathSegment, ...],
) -> object:
    """Traverse literal object keys and array indexes without expressions."""

    current = document
    for segment in path:
        # Exact type checks distinguish object key "0" from array index 0.
        # They also prevent treating Boolean True as integer index 1.
        if type(segment) is str and type(current) is dict:
            current = current.get(segment, _MISSING)
        elif type(segment) is int and type(current) is list:
            if not 0 <= segment < len(current):
                return _MISSING
            current = current[segment]
        else:
            return _MISSING

        if current is _MISSING:
            return _MISSING

    return current


def _summarize(value: object) -> ActualValueSummary:
    """Summarize selected JSON data without copying returned text."""

    if value is _MISSING:
        return ActualValueSummary(kind="missing")
    if value is None:
        return ActualValueSummary(kind="null")
    if type(value) is bool:
        return ActualValueSummary(kind="boolean", scalar=value)
    if type(value) is int:
        if MIN_EXPECTED_INTEGER <= value <= MAX_EXPECTED_INTEGER:
            return ActualValueSummary(kind="integer", scalar=value)
        return ActualValueSummary(kind="integer")
    if type(value) is float:
        if not isfinite(value):
            raise ValueError("Non-finite JSON numbers are unsupported")
        return ActualValueSummary(kind="number")
    if type(value) is str:
        return ActualValueSummary(kind="string", size=len(value))
    if type(value) is dict:
        return ActualValueSummary(kind="object", size=len(value))
    if type(value) is list:
        return ActualValueSummary(kind="array", size=len(value))
    raise ValueError("Unsupported JSON value type")


def evaluate_assertions(
    expectations: ResponseExpectations,
    *,
    status_code: int,
    document: object = _UNAVAILABLE,
) -> tuple[AssertionResult, ...]:
    """Evaluate validated expectations against bounded, decoded response data."""

    validated = ResponseExpectations.model_validate(expectations)
    if type(status_code) is not int or not 100 <= status_code <= 599:
        raise ValueError("A valid integer HTTP status is required")

    results: list[AssertionResult] = []

    for assertion in validated.assertions:
        code: AssertionCode

        if isinstance(assertion, StatusAssertion):
            actual = status_code
            code = (
                "matched"
                if status_code == assertion.expected
                else "status_mismatch"
            )
        else:
            if document is _UNAVAILABLE:
                raise ValueError("JSON assertions require a decoded document")

            actual = _resolve_path(document, assertion.path)
            if actual is _MISSING:
                code = "missing_value"
            elif type(actual) is not type(assertion.expected):
                code = "type_mismatch"
            elif actual != assertion.expected:
                code = "value_mismatch"
            else:
                code = "matched"

        results.append(AssertionResult(
            assertion_id=assertion.assertion_id,
            kind=assertion.kind,
            expected=assertion.expected,
            actual=_summarize(actual),
            code=code,
        ))

    return tuple(results)


# Missing and unavailable use distinct sentinels because None is valid JSON.
# An empty path selects the whole document, including a root JSON null.
#
# Inputs must be builtin JSON data from a bounded decoder. The later transport
# layer must reject malformed JSON and enforce limits while reading bytes.
# This evaluator neither downloads nor parses a response.
#
# HTTP 200 does not imply success: a JSON assertion can still fail.
# These comparisons are response assertions, not F15 business invariants

