"""Bounded strict JSON decoding; no HTTP transport or response logging."""

import json
from math import isfinite
from typing import Literal

from app.scenario_http import MAX_RESPONSE_BYTES

MAX_JSON_DEPTH = 32
MAX_JSON_INTEGER_DIGITS = 128


class ResponseJsonError(Exception):
    """Expose a fixed code instead of parser messages or response content."""

    def __init__(
        self,
        code: Literal["invalid_json", "response_too_large"],
    ) -> None:
        self.code = code
        super().__init__(code)


def _validate_depth(text: str) -> None:
    """Check nesting before the JSON decoder constructs nested containers."""

    depth = 0
    inside_string = False
    escaped = False

    for character in text:
        if inside_string:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                inside_string = False
            continue

        if character == '"':
            inside_string = True
        elif character in "[{":
            depth += 1
            if depth > MAX_JSON_DEPTH:
                raise ValueError("JSON nesting exceeds the limit")
        elif character in "]}":
            depth -= 1
            if depth < 0:
                raise ValueError("Invalid JSON nesting")

    # This scanner only bounds nesting. The standard decoder still checks
    # complete syntax, matching brackets, escapes and unfinished strings.


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject ambiguous objects instead of silently retaining the last key."""

    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key")
        result[key] = value
    return result


def _parse_integer(text: str) -> int:
    if len(text.lstrip("-")) > MAX_JSON_INTEGER_DIGITS:
        raise ValueError("JSON integer exceeds the digit limit")
    return int(text)


def _parse_float(text: str) -> float:
    value = float(text)
    if not isfinite(value):
        raise ValueError("Non-finite JSON numbers are unsupported")
    return value


def _reject_constant(_text: str) -> object:
    # Python's decoder otherwise accepts NaN and Infinity extensions.
    # They are not valid JSON and must not become experimental evidence.
    raise ValueError("Non-standard JSON constant")


def decode_response_json(
    body: bytes,
    *,
    max_bytes: int = MAX_RESPONSE_BYTES,
) -> object:
    """Decode bounded UTF-8 JSON into builtin objects with fixed errors."""

    if type(max_bytes) is not int or not 1 <= max_bytes <= MAX_RESPONSE_BYTES:
        raise ValueError("Invalid JSON byte budget")
    if type(body) is not bytes:
        raise ResponseJsonError("invalid_json")
    if len(body) > max_bytes:
        raise ResponseJsonError("response_too_large")

    try:
        text = body.decode("utf-8", errors="strict")
        _validate_depth(text)
        return json.loads(
            text,
            object_pairs_hook=_unique_object,
            parse_int=_parse_integer,
            parse_float=_parse_float,
            parse_constant=_reject_constant,
        )
    except (UnicodeError, ValueError, RecursionError, OverflowError):
        # Parser exceptions can contain response text. Keep them out of
        # structured results and ordinary exception displays.
        raise ResponseJsonError("invalid_json") from None


# These limits complement the later streaming transport boundary.
# Checking len(body) here cannot prevent an HTTP client from downloading
# too much first. The transport must stop reading at its own byte limit.
#
# Validate the entire document, including data an assertion never visits.
# Duplicate keys, non-finite numbers and excessive nesting are invalid
# responses, not ordinary failed comparisons.
