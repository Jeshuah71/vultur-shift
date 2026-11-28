"""Invariant report consistency without business algorithms or transport."""

import unittest
from itertools import product

from pydantic import ValidationError

from app.invariant_results import (
    MAX_CHECKED_ITEMS,
    MAX_INVARIANT_CHECKS,
    InvariantCheckResult,
    InvariantEvaluationResult,
)


class InvariantResultTests(unittest.TestCase):
    def check(self, outcome="passed", identifier="check") -> InvariantCheckResult:
        return InvariantCheckResult(
            check_id=identifier,
            outcome=outcome,
            code={
                "passed": "satisfied",
                "violated": "condition_violated",
                "unevaluable": "missing_field",
            }[outcome],
            checked_items=2,
            violations={"passed": 0, "violated": 1, "unevaluable": None}[outcome],
        )

    def test_valid_checks_and_round_trip(self) -> None:
        for outcome in ("passed", "violated", "unevaluable"):
            result = self.check(outcome)
            self.assertEqual(
                InvariantCheckResult.model_validate_json(result.model_dump_json()),
                result,
            )

    def test_code_and_count_contradictions_rejected(self) -> None:
        for update in (
            {"outcome": "passed", "code": "missing_field"},
            {"violations": 1},
            {"violations": None},
            {"violations": 3},
            {"checked_items": 0, "violations": 1},
        ):
            with self.subTest(update=update), self.assertRaises(ValidationError):
                InvariantCheckResult.model_validate(
                    {**self.check().model_dump(), **update}
                )
        with self.assertRaises(ValidationError):
            InvariantCheckResult.model_validate(
                {**self.check("violated").model_dump(), "violations": 0}
            )
        with self.assertRaises(ValidationError):
            InvariantCheckResult.model_validate(
                {**self.check("unevaluable").model_dump(), "violations": 0}
            )

    def test_strict_count_types_and_boundaries(self) -> None:
        for count in (0, MAX_CHECKED_ITEMS):
            InvariantCheckResult(
                check_id="a",
                outcome="passed",
                code="satisfied",
                checked_items=count,
                violations=0,
            )
        for field in ("checked_items", "violations"):
            for value in (True, False, "1", 1.0, -1, MAX_CHECKED_ITEMS + 1):
                with self.subTest(field=field), self.assertRaises(ValidationError):
                    InvariantCheckResult.model_validate(
                        {**self.check().model_dump(), field: value}
                    )

    def test_aggregate_precedence_oracle(self) -> None:
        for outcomes in product(("passed", "violated", "unevaluable"), repeat=3):
            checks = [self.check(outcome, str(i)) for i, outcome in enumerate(outcomes)]
            expected = (
                "unevaluable"
                if "unevaluable" in outcomes
                else "violated"
                if "violated" in outcomes
                else "passed"
            )
            for claimed in ("passed", "violated", "unevaluable"):
                if claimed == expected:
                    result = InvariantEvaluationResult(
                        invariant_id="rule", outcome=claimed, checks=checks
                    )
                    self.assertEqual(result.outcome, expected)
                else:
                    with self.assertRaises(ValidationError):
                        InvariantEvaluationResult(
                            invariant_id="rule", outcome=claimed, checks=checks
                        )

    def test_checks_limits_duplicates_and_iterator_rejection(self) -> None:
        checks = [self.check(identifier=str(i)) for i in range(MAX_INVARIANT_CHECKS)]
        InvariantEvaluationResult(invariant_id="rule", outcome="passed", checks=checks)

        def forbidden():
            raise AssertionError("Iterator must not be consumed")
            yield  # pragma: no cover

        for value in (
            [],
            None,
            {},
            "[]",
            forbidden(),
            checks + [self.check()],
            [self.check(), self.check()],
        ):
            with self.assertRaises(ValidationError):
                InvariantEvaluationResult(
                    invariant_id="rule", outcome="passed", checks=value
                )

    def test_identity_context_json_round_trip(self) -> None:
        result = InvariantEvaluationResult(
            invariant_id="rule",
            outcome="passed",
            checks=[self.check()],
            evaluation={"kind": "identity", "cohort_id": "premium"},
        )
        self.assertEqual(result.evaluation.cohort_id, "premium")
        self.assertEqual(
            InvariantEvaluationResult.model_validate_json(result.model_dump_json()),
            result,
        )

    def test_unknown_fields_and_immutable_nested_records(self) -> None:
        for field in ("raw_observation", "account_name", "command", "credentials"):
            with self.assertRaises(ValidationError):
                InvariantCheckResult.model_validate(
                    {**self.check().model_dump(), field: "synthetic-private"}
                )
        result = InvariantEvaluationResult(
            invariant_id="rule", outcome="passed", checks=[self.check()]
        )
        with self.assertRaises(ValidationError):
            result.checks[0].violations = 1
        with self.assertRaises(ValidationError):
            result.outcome = "violated"

    def test_bypass_revalidation(self) -> None:
        invalid = self.check().model_copy(update={"violations": True})
        with self.assertRaises(ValidationError):
            InvariantEvaluationResult(
                invariant_id="rule", outcome="passed", checks=[invalid]
            )


if __name__ == "__main__":
    unittest.main()
