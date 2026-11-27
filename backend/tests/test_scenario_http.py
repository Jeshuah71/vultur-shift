"""HTTP declaration validation without any network or request executor."""

import unittest

from pydantic import ValidationError

from app.scenario_http import (
    MAX_BODY_BYTES,
    MAX_BODY_FIELDS,
    MAX_OPERATION_TIMEOUT_SECONDS,
    MAX_RESPONSE_BYTES,
    BodyField,
    HttpOperation,
)


class ScenarioHttpTests(unittest.TestCase):
    def operation(self, **overrides: object) -> HttpOperation:
        return HttpOperation.model_validate({
            "operation_id": "transfer", "method": "POST", "path": "/transactions",
            "expectations": {"assertions": [
                {"kind": "status", "assertion_id": "ok", "expected": 200},
            ]}, **overrides,
        })

    def test_round_trip_and_canonical_body(self) -> None:
        body = [{"name": "source", "value": "alice"},
                {"name": "amount_cents", "value": 1000}]
        first = self.operation(body_fields=body)
        self.assertEqual(first, self.operation(body_fields=list(reversed(body))))
        self.assertEqual(list(first.body_object()), ["amount_cents", "source"])
        self.assertEqual(
            HttpOperation.model_validate_json(first.model_dump_json()), first
        )
        self.assertEqual(first.evaluation.kind, "environment")

    def test_path_and_method_restrictions(self) -> None:
        for path in ("https://example.com", "//evil", "/../reset", "/a%2fb",
                     "/observe?x=1", "/observe#x", "/a\\b", "/a//b", "/"):
            with self.subTest(path=path), self.assertRaises(ValidationError):
                self.operation(path=path)
        for method in ("DELETE", "PATCH", "get", "HEAD"):
            with self.assertRaises(ValidationError):
                self.operation(method=method)
        self.assertEqual(self.operation(method="GET", path="/observe").method, "GET")

    def test_get_body_and_duplicate_fields_rejected(self) -> None:
        fields = [{"name": "amount", "value": 1}]
        with self.assertRaises(ValidationError):
            self.operation(method="GET", body_fields=fields)
        with self.assertRaises(ValidationError):
            self.operation(body_fields=fields * 2)

    def test_actual_encoded_byte_boundary_and_escaping(self) -> None:
        # {"a":"...","b":"..."} has 15 bytes of JSON structure.
        fields = [{"name": "a", "value": "x" * 4096},
                  {"name": "b", "value": "x" * (MAX_BODY_BYTES - 15 - 4096)}]
        self.operation(body_fields=fields)
        fields[1]["value"] += "x"
        with self.assertRaises(ValidationError):
            self.operation(body_fields=fields)
        with self.assertRaises(ValidationError):
            self.operation(body_fields=[{"name": "a", "value": "é" * 1400}])

    def test_resource_limits_are_strict(self) -> None:
        for field, maximum in (("timeout_seconds", MAX_OPERATION_TIMEOUT_SECONDS),
                               ("max_response_bytes", MAX_RESPONSE_BYTES)):
            self.operation(**{field: 1})
            self.operation(**{field: maximum})
            for value in (0, maximum + 1, True, "1", 1.0):
                with self.subTest(field=field), self.assertRaises(ValidationError):
                    self.operation(**{field: value})
        fields = [{"name": f"a{i}", "value": i} for i in range(MAX_BODY_FIELDS + 1)]
        self.operation(body_fields=fields[:-1])
        with self.assertRaises(ValidationError):
            self.operation(body_fields=fields)

    def test_verification_requires_assertions_but_setup_can_omit_them(self) -> None:
        with self.assertRaises(ValidationError):
            self.operation(expectations={})
        self.operation(purpose="setup", expectations={})
        with self.assertRaises(ValidationError):
            self.operation(purpose="execute")

    def test_unknown_transport_and_execution_fields_rejected(self) -> None:
        for field in ("url", "headers", "command", "expression", "follow_redirects",
                      "authorized", "retries"):
            with self.subTest(field=field), self.assertRaises(ValidationError):
                self.operation(**{field: "synthetic"})
        for value in ({}, [], 1.5):
            with self.assertRaises(ValidationError):
                BodyField(name="a", value=value)

    def test_input_and_output_aliases_are_not_retained(self) -> None:
        fields = [{"name": "amount", "value": 1}]
        result = self.operation(body_fields=fields)
        fields[0]["value"] = 2
        body = result.body_object()
        body["amount"] = 3
        self.assertEqual(result.body_object(), {"amount": 1})
        with self.assertRaises(ValidationError):
            result.body_fields[0].value = 4

    def test_nested_bypass_and_non_collections_rejected(self) -> None:
        invalid = BodyField.model_construct(name="a", value={})
        with self.assertRaises(ValidationError):
            self.operation(body_fields=(invalid,))

        def forbidden():
            raise AssertionError("Iterator must not be consumed")
            yield  # pragma: no cover

        for value in (None, {}, "[]", forbidden()):
            with self.assertRaises(ValidationError):
                self.operation(body_fields=value)


if __name__ == "__main__":
    unittest.main()
