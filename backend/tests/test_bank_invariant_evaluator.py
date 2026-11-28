"""Declared Bank rules evaluated from synthetic already-bound documents."""

import unittest
from copy import deepcopy

from pydantic import ValidationError
from test_bank_invariant_facts import fact_payload, transfer_fact
from test_bank_receipt_facts import receipt_payload

from app.bank_invariant_evaluator import (
    evaluate_bank_consistency,
    evaluate_bank_idempotency,
)
from app.scenario_http import HttpOperation
from app.scenario_invariants import BankConsistencyInvariant, IdempotencyInvariant


def retry_documents():
    before = fact_payload()
    before["transfers"] = [{**transfer_fact(), "status": "pending"}]
    return {
        "first_document": receipt_payload(),
        "retry_document": {**receipt_payload(), "replayed": True},
        "before_document": before,
        "after_document": deepcopy(before),
    }


def request_operation(identifier, *, amount=1000, context=None):
    return HttpOperation.model_validate(
        {
            "operation_id": identifier,
            "method": "POST",
            "path": "/transactions",
            "body_fields": [
                {"name": "source", "value": "alice"},
                {"name": "destination", "value": "bob"},
                {"name": "amount_cents", "value": amount},
                {"name": "idempotency_key", "value": "test-key"},
            ],
            "evaluation": context or {"kind": "environment"},
            "expectations": {
                "assertions": [
                    {"kind": "status", "assertion_id": "ok", "expected": 200}
                ]
            },
        }
    )


class BankInvariantEvaluatorTests(unittest.TestCase):
    def bank_rule(self, **overrides):
        return BankConsistencyInvariant.model_validate(
            {
                "invariant_id": "bank",
                "observation_operation_id": "observe",
                "expected_total_cents": 150000,
                **overrides,
            }
        )

    def retry_rule(self, **overrides):
        return IdempotencyInvariant.model_validate(
            {
                "invariant_id": "retry",
                "first_operation_id": "first",
                "before_retry_observation_id": "before",
                "retry_operation_id": "retry",
                "after_retry_observation_id": "after",
                **overrides,
            }
        )

    def evaluate_retry(self, documents=None, *, rule=None, first=None, retry=None):
        return evaluate_bank_idempotency(
            rule or self.retry_rule(),
            first_operation=first or request_operation("first"),
            retry_operation=retry or request_operation("retry"),
            **(documents or retry_documents()),
        )

    def test_selected_checks_do_not_require_unrelated_baseline(self) -> None:
        result = evaluate_bank_consistency(
            self.bank_rule(checks=["ledger_conservation"]), fact_payload()
        )
        self.assertEqual(result.outcome, "passed")
        self.assertEqual(
            tuple(c.check_id for c in result.checks), ("ledger_conservation",)
        )

    def test_default_checks_baseline_success_and_missing_evidence(self) -> None:
        result = evaluate_bank_consistency(
            self.bank_rule(), fact_payload(), baseline_document=fact_payload()
        )
        self.assertEqual(result.outcome, "passed")
        missing = evaluate_bank_consistency(self.bank_rule(), fact_payload())
        self.assertEqual(missing.outcome, "unevaluable")
        self.assertEqual(missing.checks[0].code, "missing_observation")

    def test_baseline_problem_and_null_remain_specific(self) -> None:
        for kwargs, code in (
            ({"baseline_document": None}, "null_value"),
            ({"baseline_problem": "context_mismatch"}, "context_mismatch"),
        ):
            result = evaluate_bank_consistency(
                self.bank_rule(), fact_payload(), **kwargs
            )
            self.assertEqual(result.checks[0].code, code)
            self.assertEqual(result.outcome, "unevaluable")
            self.assertTrue(all(c.outcome == "passed" for c in result.checks[1:]))

    def test_malformed_current_and_posting_violation(self) -> None:
        malformed = fact_payload()
        del malformed["ledger"]
        result = evaluate_bank_consistency(self.bank_rule(), malformed)
        self.assertTrue(all(c.code == "missing_field" for c in result.checks))
        current = fact_payload()
        current["transfers"] = [transfer_fact()]
        result = evaluate_bank_consistency(
            self.bank_rule(), current, baseline_document=fact_payload()
        )
        self.assertEqual(result.outcome, "violated")
        self.assertEqual(result.checks[-1].check_id, "transaction_postings")
        self.assertEqual(result.checks[-1].outcome, "violated")

    def test_idempotent_and_duplicate_pending_effects(self) -> None:
        self.assertEqual(self.evaluate_retry().outcome, "passed")
        documents = retry_documents()
        documents["retry_document"].update({"id": 2, "replayed": False})
        documents["after_document"]["transfers"].append(
            {**transfer_fact(2), "status": "pending"}
        )
        self.assertEqual(self.evaluate_retry(documents).outcome, "violated")

    def test_request_to_receipt_amount_and_boolean_integer_matching(self) -> None:
        first = request_operation("first", amount=2000)
        retry = request_operation("retry", amount=2000)
        self.assertEqual(
            self.evaluate_retry(first=first, retry=retry).outcome, "unevaluable"
        )
        documents = retry_documents()
        for field in ("first_document", "retry_document"):
            documents[field]["amount_cents"] = 1
        for field in ("before_document", "after_document"):
            documents[field]["transfers"][0]["amount"] = 1
        result = self.evaluate_retry(
            documents,
            first=request_operation("first", amount=True),
            retry=request_operation("retry", amount=True),
        )
        self.assertTrue(all(c.code == "context_mismatch" for c in result.checks))

    def test_different_requests_unsupported_route_and_context_mismatch(self) -> None:
        result = self.evaluate_retry(retry=request_operation("retry", amount=999))
        self.assertEqual(result.outcome, "unevaluable")
        first = request_operation("first").model_copy(update={"path": "/settle"})
        retry = request_operation("retry").model_copy(update={"path": "/settle"})
        result = self.evaluate_retry(first=first, retry=retry)
        self.assertTrue(all(c.code == "insufficient_evidence" for c in result.checks))
        context = {"kind": "identity", "cohort_id": "premium"}
        result = self.evaluate_retry(rule=self.retry_rule(evaluation=context))
        self.assertTrue(all(c.code == "context_mismatch" for c in result.checks))

    def test_controlled_cohort_labels_are_preserved_without_claiming_sdk_execution(
        self,
    ) -> None:
        context = {"kind": "identity", "cohort_id": "premium"}
        result = self.evaluate_retry(
            rule=self.retry_rule(evaluation=context),
            first=request_operation("first", context=context),
            retry=request_operation("retry", context=context),
        )
        self.assertEqual(result.outcome, "passed")
        self.assertEqual(result.evaluation.cohort_id, "premium")

    def test_null_documents_invalid_declarations_and_no_mutation(self) -> None:
        documents = retry_documents()
        saved = deepcopy(documents)
        result = self.evaluate_retry(documents)
        self.assertEqual(documents, saved)
        self.assertNotIn("test-key", result.model_dump_json())
        documents["first_document"] = None
        self.assertTrue(
            all(c.code == "null_value" for c in self.evaluate_retry(documents).checks)
        )
        invalid = self.bank_rule().model_copy(update={"checks": ("unknown",)})
        with self.assertRaises(ValidationError):
            evaluate_bank_consistency(invalid, fact_payload())


if __name__ == "__main__":
    unittest.main()
