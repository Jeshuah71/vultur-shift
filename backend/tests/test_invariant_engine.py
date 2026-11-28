"""Integration tests for scenario-level invariant evaluation."""

import json
import unittest
from copy import deepcopy
from dataclasses import replace
from unittest.mock import patch
from uuid import UUID

from test_bank_invariant_facts import fact_payload, ledger_fact, transfer_fact
from test_invariant_evidence import evidence_for

from app.invariant_engine import (
    baseline_observation_operation,
    evaluate_scenario_invariants,
)
from app.scenario_bank_fixtures import BANK_FLAG_NAMES, build_bank_scenarios
from app.scenario_http import HttpOperation
from app.target_registry import TargetRegistry
from app.targets import TargetRegistration


class InvariantEngineTests(unittest.TestCase):
    """Connect scenario declarations with independent business checks."""

    def setUp(self) -> None:
        # These tests evaluate captured evidence without network execution.
        self.enterContext(
            patch(
                "socket.socket.connect",
                side_effect=AssertionError("Network access is forbidden"),
            )
        )

        self.registry = TargetRegistry()

        self.target = self.registry.register(
            TargetRegistration(
                name="Bank",
                base_url="http://127.0.0.1:8003",
                reset={"path": "/reset"},
                observation={"path": "/observe"},
            )
        )

        # Synthetic IDs are sufficient for declaration-level tests.
        self.flag_ids = {
            name: index + 1
            for index, name in enumerate(BANK_FLAG_NAMES)
        }

        self.schema_first, self.engine_first = build_bank_scenarios(
            self.target,
            self.flag_ids,
        )

    def baseline_document(self) -> dict:
        """Construct a decoded observation of the initial Bank state."""

        # A JSON round trip converts fixture tuples into JSON arrays.
        document = json.loads(json.dumps(fact_payload()))

        document["flags"] = {
            name: False for name in BANK_FLAG_NAMES
        }

        return document

    def final_document(self, *, defective: bool = False) -> dict:
        """Represent matched workloads with different ledger outcomes."""

        document = self.baseline_document()

        document["flags"] = {
            name: True for name in BANK_FLAG_NAMES
        }

        balances = {
            "alice": 99000,
            "bob": 51000,
        }

        for account in document["accounts"]:
            balance = balances[account["id"]]

            account["balance_cents"] = balance
            account["cached_balance_cents"] = balance
            account["visible_balance_cents"] = balance

        document["transfers"] = [
            {
                **transfer_fact(),
                "request_key": "demo-transfer",
            }
        ]

        debit = {
            **ledger_fact(1),
            "schema_version": 2,
        }

        credit = {
            **ledger_fact(2),
            "account_id": "bob",
            "delta": 1000,
            "schema_version": 1 if defective else 2,
        }

        # Both histories have identical balances and final flags.
        # Only the defective history omits the debit posting.
        document["ledger"] = (
            [credit] if defective else [debit, credit]
        )

        return document

    def capture_baseline(self, scenario, document=None):
        """Bind baseline evidence to the reserved sequence slot zero."""

        if document is None:
            document = self.baseline_document()

        return evidence_for(
            baseline_observation_operation(scenario),
            document,
            sequence=0,
            target_id=self.target.id,
        )

    def capture_final(self, scenario, document, *, status_code=200):
        """Locate the declared observation and its actual program slot."""

        for index, step in enumerate(scenario.program.steps):
            if (
                isinstance(step, HttpOperation)
                and step.operation_id == "observe-final"
            ):
                return evidence_for(
                    step,
                    document,
                    sequence=index + 1,
                    status_code=status_code,
                    target_id=self.target.id,
                )

        raise AssertionError("Scenario has no final observation")

    def evaluate(self, scenario, document):
        """Evaluate one scenario from controlled observation evidence."""

        return evaluate_scenario_invariants(
            scenario,
            evidence={
                "observe-final": self.capture_final(
                    scenario,
                    document,
                )
            },
            baseline_evidence=self.capture_baseline(scenario),
        )[0]

    def test_schema_first_invariants_pass(self) -> None:
        result = self.evaluate(
            self.schema_first,
            self.final_document(),
        )

        self.assertEqual(result.outcome, "passed")

        self.assertTrue(
            all(check.outcome == "passed" for check in result.checks)
        )

    def test_engine_first_detects_missing_debit(self) -> None:
        result = self.evaluate(
            self.engine_first,
            self.final_document(defective=True),
        )

        self.assertEqual(result.outcome, "violated")

        checks = {
            check.check_id: check.outcome
            for check in result.checks
        }

        self.assertEqual(
            checks["ledger_conservation"],
            "violated",
        )

        self.assertEqual(
            checks["account_ledger_agreement"],
            "violated",
        )

        self.assertEqual(
            checks["transaction_postings"],
            "violated",
        )

    def test_missing_observation_is_not_a_pass(self) -> None:
        result = evaluate_scenario_invariants(
            self.schema_first,
            evidence={},
            baseline_evidence=self.capture_baseline(self.schema_first),
        )[0]

        self.assertEqual(result.outcome, "unevaluable")

        self.assertTrue(
            all(
                check.code == "missing_observation"
                for check in result.checks
            )
        )

    def test_wrong_sequence_is_rejected(self) -> None:
        evidence = self.capture_final(
            self.schema_first,
            self.final_document(),
        )

        evidence = replace(
            evidence,
            sequence=evidence.sequence - 1,
        )

        result = evaluate_scenario_invariants(
            self.schema_first,
            evidence={"observe-final": evidence},
            baseline_evidence=self.capture_baseline(self.schema_first),
        )[0]

        self.assertEqual(result.outcome, "unevaluable")

        self.assertTrue(
            all(
                check.code == "context_mismatch"
                for check in result.checks
            )
        )

    def test_wrong_target_is_rejected(self) -> None:
        evidence = self.capture_final(
            self.schema_first,
            self.final_document(),
        )

        wrong_result = evidence.execution.result.model_copy(
            update={"target_id": UUID(int=99)}
        )

        evidence = replace(
            evidence,
            execution=replace(
                evidence.execution,
                result=wrong_result,
            ),
        )

        result = evaluate_scenario_invariants(
            self.schema_first,
            evidence={"observe-final": evidence},
            baseline_evidence=self.capture_baseline(self.schema_first),
        )[0]

        self.assertEqual(result.outcome, "unevaluable")

        self.assertTrue(
            all(
                check.code == "context_mismatch"
                for check in result.checks
            )
        )

    def test_missing_baseline_prevents_reconciliation(self) -> None:
        result = evaluate_scenario_invariants(
            self.schema_first,
            evidence={
                "observe-final": self.capture_final(
                    self.schema_first,
                    self.final_document(),
                )
            },
        )[0]

        self.assertEqual(result.outcome, "unevaluable")

        checks = {
            check.check_id: check
            for check in result.checks
        }

        self.assertEqual(
            checks["account_ledger_agreement"].code,
            "missing_observation",
        )

    def test_failed_baseline_verification(self) -> None:
        document = self.baseline_document()
        document["flags"]["transaction_engine_v2"] = True

        result = evaluate_scenario_invariants(
            self.schema_first,
            evidence={
                "observe-final": self.capture_final(
                    self.schema_first,
                    self.final_document(),
                )
            },
            baseline_evidence=self.capture_baseline(
                self.schema_first,
                document,
            ),
        )[0]

        self.assertEqual(result.outcome, "unevaluable")

        checks = {
            check.check_id: check
            for check in result.checks
        }

        self.assertEqual(
            checks["account_ledger_agreement"].code,
            "insufficient_evidence",
        )

    def test_failed_http_assertion_retains_business_evidence(self) -> None:
        evidence = self.capture_final(
            self.engine_first,
            self.final_document(defective=True),
            status_code=201,
        )

        self.assertEqual(
            evidence.execution.result.status,
            "assertion_failed",
        )

        result = evaluate_scenario_invariants(
            self.engine_first,
            evidence={"observe-final": evidence},
            baseline_evidence=self.capture_baseline(self.engine_first),
        )[0]

        # An HTTP assertion failure does not erase valid business evidence.
        self.assertEqual(result.outcome, "violated")

    def test_undeclared_operation_is_rejected(self) -> None:
        evidence = self.capture_final(
            self.schema_first,
            self.final_document(),
        )

        with self.assertRaisesRegex(
            ValueError,
            "undeclared operation",
        ):
            evaluate_scenario_invariants(
                self.schema_first,
                evidence={"unknown-operation": evidence},
            )

    def test_evaluation_is_deterministic_and_non_mutating(self) -> None:
        document = self.final_document(defective=True)
        original = deepcopy(document)

        first = self.evaluate(self.engine_first, document)
        second = self.evaluate(self.engine_first, document)

        self.assertEqual(first, second)
        self.assertEqual(document, original)

        # Results expose business diagnostics, not private raw records.
        self.assertNotIn(
            "demo-transfer",
            first.model_dump_json(),
        )


if __name__ == "__main__":
    unittest.main()