"""Invariant schemas only: no business evaluator or network execution."""

import unittest
from itertools import combinations

from pydantic import TypeAdapter, ValidationError

from app.scenario_invariants import (
    DEFAULT_BANK_CHECKS,
    MAX_TOTAL_CENTS,
    BankConsistencyInvariant,
    IdempotencyInvariant,
    InvariantDeclaration,
)


class ScenarioInvariantTests(unittest.TestCase):
    def bank(self, **overrides: object) -> BankConsistencyInvariant:
        return BankConsistencyInvariant.model_validate({
            "invariant_id": "bank", "observation_operation_id": "observe",
            "expected_total_cents": 150000, **overrides,
        })

    def retry(self, **overrides: object) -> IdempotencyInvariant:
        return IdempotencyInvariant.model_validate({
            "invariant_id": "retry", "first_operation_id": "first",
            "before_retry_observation_id": "before", "retry_operation_id": "second",
            "after_retry_observation_id": "after", **overrides,
        })

    def test_bank_defaults_and_canonical_round_trip(self) -> None:
        result = self.bank()
        self.assertEqual(result.checks, DEFAULT_BANK_CHECKS)
        self.assertEqual(result.evaluation.kind, "environment")
        self.assertEqual(
            self.bank(checks=list(reversed(DEFAULT_BANK_CHECKS))), result
        )
        self.assertEqual(
            BankConsistencyInvariant.model_validate_json(result.model_dump_json()),
            result,
        )

    def test_invalid_checks_and_collection_shapes(self) -> None:
        self.bank(checks=["ledger_conservation"])
        for checks in ([], ["unknown"], ["ledger_conservation"] * 2,
                       ["ledger_conservation"] * 7, "ledger_conservation", {}, None):
            with self.subTest(checks=checks), self.assertRaises(ValidationError):
                self.bank(checks=checks)

        def forbidden():
            raise AssertionError("Iterator must not be consumed")
            yield  # pragma: no cover

        with self.assertRaises(ValidationError):
            self.bank(checks=forbidden())

    def test_total_is_required_and_strictly_bounded(self) -> None:
        for total in (0, MAX_TOTAL_CENTS):
            self.assertEqual(self.bank(expected_total_cents=total).expected_total_cents,
                             total)
        for total in (-1, MAX_TOTAL_CENTS + 1, True, 150000.0, "150000", None):
            with self.subTest(total=total), self.assertRaises(ValidationError):
                self.bank(expected_total_cents=total)
        with self.assertRaises(ValidationError):
            BankConsistencyInvariant(invariant_id="a", observation_operation_id="b")

    def test_all_pairs_of_repeated_idempotency_references_rejected(self) -> None:
        fields = ("first_operation_id", "before_retry_observation_id",
                  "retry_operation_id", "after_retry_observation_id")
        self.retry()
        for left, right in combinations(fields, 2):
            with self.subTest(left=left, right=right), self.assertRaises(
                ValidationError
            ):
                self.retry(**{left: "same", right: "same"})

    def test_union_selection_and_invalid_tags(self) -> None:
        adapter = TypeAdapter(InvariantDeclaration)
        for result in (self.bank(), self.retry()):
            self.assertEqual(adapter.validate_json(result.model_dump_json()), result)
        for payload in ({}, {"kind": "expression"},
                        {"kind": "bank_consistency", "invariant_id": "a"}):
            with self.assertRaises(ValidationError):
                adapter.validate_python(payload)

    def test_unknown_fields_and_invalid_references_rejected(self) -> None:
        for field in ("expression", "command", "callback", "authorized"):
            with self.assertRaises(ValidationError):
                self.bank(**{field: "synthetic"})
            with self.assertRaises(ValidationError):
                self.retry(**{field: "synthetic"})
        for identifier in ("", "a b", "x" * 65, True, 1):
            with self.assertRaises(ValidationError):
                self.bank(observation_operation_id=identifier)
            with self.assertRaises(ValidationError):
                self.retry(first_operation_id=identifier)

    def test_identity_context_aliasing_and_immutability(self) -> None:
        checks = ["transaction_postings", "ledger_conservation"]
        result = self.bank(checks=checks,
                           evaluation={"kind": "identity", "cohort_id": "premium"})
        checks.clear()
        self.assertEqual(result.checks, ("ledger_conservation", "transaction_postings"))
        self.assertEqual(result.evaluation.cohort_id, "premium")
        with self.assertRaises(ValidationError):
            result.expected_total_cents = 0
        with self.assertRaises(ValidationError):
            result.evaluation.cohort_id = "other"

    def test_bypass_constructed_models_revalidated(self) -> None:
        invalid = BankConsistencyInvariant.model_construct(
            invariant_id="bank", observation_operation_id="observe",
            expected_total_cents=True,
        )
        with self.assertRaises(ValidationError):
            TypeAdapter(InvariantDeclaration).validate_python(invalid)
        invalid_retry = self.retry().model_copy(update={"retry_operation_id": "first"})
        with self.assertRaises(ValidationError):
            IdempotencyInvariant.model_validate(invalid_retry)


if __name__ == "__main__":
    unittest.main()
