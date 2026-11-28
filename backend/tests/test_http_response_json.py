"""Bounded response decoding without HTTP or raw parser error disclosure."""

import json
import unittest

from app.http_response_json import (
    MAX_JSON_DEPTH,
    MAX_JSON_INTEGER_DIGITS,
    ResponseJsonError,
    decode_response_json,
)
from app.scenario_http import MAX_RESPONSE_BYTES


class HttpResponseJsonTests(unittest.TestCase):
    def invalid(self, body: bytes, code: str = "invalid_json") -> None:
        with self.assertRaises(ResponseJsonError) as caught:
            decode_response_json(body)
        self.assertEqual(caught.exception.code, code)
        self.assertEqual(str(caught.exception), code)
        self.assertTrue(
            caught.exception.__context__ is None
            or caught.exception.__suppress_context__
        )

    def test_nested_values_root_scalars_and_exact_types(self) -> None:
        value = {"nested": [None, True, 1, 1.5, "é"]}
        self.assertEqual(decode_response_json(json.dumps(value).encode()), value)
        for body, expected in (
            (b"null", None),
            (b"true", True),
            (b"1", 1),
            (b"1.5", 1.5),
            (b'"hello"', "hello"),
        ):
            result = decode_response_json(body)
            self.assertEqual(result, expected)
            self.assertIs(type(result), type(expected))

    def test_malformed_json_and_invalid_utf8(self) -> None:
        for body in (
            b"",
            b" ",
            b'{"a":}',
            b"[}",
            b"[1",
            b"1 2",
            b'{"a":1,}',
            b'"unterminated',
            b'"\xff"',
            b"\xef\xbb\xbf{}",
        ):
            with self.subTest(body=body):
                self.invalid(body)

    def test_duplicate_keys_including_escaped_and_nested(self) -> None:
        for body in (
            b'{"a":1,"a":2}',
            b'{"a":1,"\\u0061":2}',
            b'{"ok":true,"unvisited":{"a":1,"a":2}}',
        ):
            self.invalid(body)

    def test_nonfinite_numbers_rejected_anywhere(self) -> None:
        for body in (
            b"NaN",
            b"Infinity",
            b"-Infinity",
            b"1e9999",
            b'{"ok":1,"unvisited":[NaN]}',
        ):
            self.invalid(body)

    def test_depth_boundary_and_quoted_brackets(self) -> None:
        result = decode_response_json(
            b"[" * MAX_JSON_DEPTH + b"0" + b"]" * MAX_JSON_DEPTH
        )
        for _ in range(MAX_JSON_DEPTH):
            result = result[0]
        self.assertEqual(result, 0)
        self.invalid(b"[" * (MAX_JSON_DEPTH + 1) + b"0" + b"]" * (MAX_JSON_DEPTH + 1))
        text = '[{]}\\"' * 100
        self.assertEqual(decode_response_json(json.dumps(text).encode()), text)

    def test_integer_digit_limits_both_signs(self) -> None:
        digits = "9" * MAX_JSON_INTEGER_DIGITS
        for sign in ("", "-"):
            self.assertEqual(
                decode_response_json((sign + digits).encode()), int(sign + digits)
            )
            self.invalid((sign + digits + "9").encode())

    def test_exact_byte_boundary_and_lower_budget(self) -> None:
        body = b'"' + b"x" * (MAX_RESPONSE_BYTES - 2) + b'"'
        self.assertEqual(len(decode_response_json(body)), MAX_RESPONSE_BYTES - 2)
        self.invalid(body + b" ", "response_too_large")
        self.assertEqual(decode_response_json(b"null", max_bytes=4), None)
        with self.assertRaises(ResponseJsonError) as caught:
            decode_response_json(b"null", max_bytes=3)
        self.assertEqual(caught.exception.code, "response_too_large")

    def test_invalid_body_and_budget_types(self) -> None:
        for body in (None, "{}", bytearray(b"{}")):
            with self.assertRaises(ResponseJsonError):
                decode_response_json(body)
        for budget in (0, -1, MAX_RESPONSE_BYTES + 1, True, 1.0, "1"):
            with self.assertRaises(ValueError):
                decode_response_json(b"{}", max_bytes=budget)

    def test_parser_error_display_does_not_expose_response(self) -> None:
        with self.assertRaises(ResponseJsonError) as caught:
            decode_response_json(b'{"synthetic-private-response":')
        self.assertNotIn("synthetic-private-response", repr(caught.exception))
        self.assertEqual(str(caught.exception), "invalid_json")


if __name__ == "__main__":
    unittest.main()
