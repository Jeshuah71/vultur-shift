"""Strict declarative response expectations, without HTTP execution."""

import unittest

from pydantic import ValidationError

from app.scenario_assertions import (
    MAX_ASSERTIONS,
    MAX_EXPECTED_INTEGER,
    MAX_EXPECTED_STRING_LENGTH,
    MAX_PATH_DEPTH,
    MIN_EXPECTED_INTEGER,
    JsonValueAssertion,
    ResponseExpectations,
    StatusAssertion,
)


class ScenarioAssertionTests(unittest.TestCase):
    def test_discriminator_selects_models_and_json_round_trips(self) -> None:
        result = ResponseExpectations.model_validate_json(
            '{"assertions":[{"kind":"status","assertion_id":"ok",'
            '"expected":200},{"kind":"json_value","assertion_id":"balance",'
            '"path":["accounts",0,"balance_cents"],"expected":99000}]}'
        )
        self.assertIsInstance(result.assertions[0], StatusAssertion)
        self.assertIsInstance(result.assertions[1], JsonValueAssertion)
        self.assertEqual(result.assertions[1].path, ("accounts", 0, "balance_cents"))
        self.assertEqual(
            ResponseExpectations.model_validate_json(result.model_dump_json()), result
        )

    def test_unknown_missing_tags_and_fields_rejected(self) -> None:
        for item in (
            {"assertion_id": "a", "expected": 200},
            {"kind": "expression", "assertion_id": "a", "expected": 200},
            {"kind": "status", "assertion_id": "a"},
            {"kind": "json_value", "assertion_id": "a", "path": []},
            {"kind": "status", "assertion_id": "a", "expected": 200,
             "command": "synthetic"},
        ):
            with self.subTest(item=item), self.assertRaises(ValidationError):
                ResponseExpectations(assertions=[item])

    def test_scalar_types_preserved_and_non_scalars_rejected(self) -> None:
        for value in (None, True, False, 0, 1, "1", "", MIN_EXPECTED_INTEGER,
                      MAX_EXPECTED_INTEGER):
            item = JsonValueAssertion(assertion_id="a", path=[], expected=value)
            restored = JsonValueAssertion.model_validate_json(item.model_dump_json())
            self.assertIs(type(restored.expected), type(value))
            self.assertEqual(restored.expected, value)
        for value in (1.0, float("nan"), float("inf"), [], {},
                      MIN_EXPECTED_INTEGER - 1, MAX_EXPECTED_INTEGER + 1,
                      "x" * (MAX_EXPECTED_STRING_LENGTH + 1)):
            with self.subTest(type=type(value)), self.assertRaises(ValidationError):
                JsonValueAssertion(assertion_id="a", path=[], expected=value)

    def test_paths_are_bounded_literal_segments(self) -> None:
        for path in ([], ["key", "0", 0, 1000], ["a"] * MAX_PATH_DEPTH):
            item = JsonValueAssertion(assertion_id="a", path=path, expected=None)
            self.assertEqual(item.path, tuple(path))
        for path in (["a"] * (MAX_PATH_DEPTH + 1), [True], [-1], [1001], [1.0],
                     [""], ["*"], ["$.accounts"], ["x" * 65], "accounts", {}, None):
            with self.subTest(path=path), self.assertRaises(ValidationError):
                JsonValueAssertion(assertion_id="a", path=path, expected=None)

    def test_status_and_identifiers_are_strict(self) -> None:
        for status in (100, 200, 599):
            self.assertEqual(
                StatusAssertion(assertion_id="a", expected=status).expected, status
            )
        for status in (True, "200", 200.0, 99, 600, None):
            with self.subTest(status=status), self.assertRaises(ValidationError):
                StatusAssertion(assertion_id="a", expected=status)
        for identifier in ("", "a b", "a.b", "x" * 65, 1):
            with self.subTest(identifier=identifier), self.assertRaises(
                ValidationError
            ):
                StatusAssertion(assertion_id=identifier, expected=200)

    def test_duplicate_ids_and_definitions_rejected(self) -> None:
        first = {"kind": "status", "assertion_id": "a", "expected": 200}
        for second in ({**first, "expected": 201}, {**first, "assertion_id": "b"}):
            with self.assertRaises(ValidationError):
                ResponseExpectations(assertions=[first, second])
        item = {"kind": "json_value", "assertion_id": "a", "path": ["a"],
                "expected": None}
        with self.assertRaises(ValidationError):
            ResponseExpectations(assertions=[item, {**item, "assertion_id": "b"}])
        result = ResponseExpectations(assertions=[
            {**item, "assertion_id": str(i), "expected": value}
            for i, value in enumerate((True, 1, "1", None))
        ])
        self.assertEqual(len(result.assertions), 4)

    def test_collection_limits_and_iterators_not_consumed(self) -> None:
        self.assertEqual(ResponseExpectations().assertions, ())
        items = [
            {"kind": "status", "assertion_id": str(i), "expected": 100 + i}
            for i in range(MAX_ASSERTIONS + 1)
        ]
        self.assertEqual(
            len(ResponseExpectations(assertions=items[:-1]).assertions), MAX_ASSERTIONS
        )

        def forbidden():
            raise AssertionError("Must not consume iterators")
            yield  # pragma: no cover

        for value in (items, None, {}, "[]", forbidden()):
            with self.assertRaises(ValidationError):
                ResponseExpectations(assertions=value)
        with self.assertRaises(ValidationError):
            JsonValueAssertion(assertion_id="a", path=forbidden(), expected=1)

    def test_aliasing_immutability_and_nested_revalidation(self) -> None:
        path = ["a"]
        payload = {"kind": "json_value", "assertion_id": "a", "path": path,
                   "expected": True}
        result = ResponseExpectations(assertions=[payload])
        path.append("b")
        self.assertEqual(result.assertions[0].path, ("a",))
        with self.assertRaises(ValidationError):
            result.assertions[0].expected = False
        with self.assertRaises(ValidationError):
            result.assertions = ()
        invalid = StatusAssertion.model_construct(assertion_id="a", expected=True)
        with self.assertRaises(ValidationError):
            ResponseExpectations(assertions=(invalid,))


if __name__ == "__main__":
    unittest.main()
