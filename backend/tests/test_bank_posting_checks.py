"""Posting obligations reconstructed independently from transfer facts."""

import sys
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from test_bank_invariant_facts import fact_payload, ledger_fact, transfer_fact

from app.bank_observation_projection import project_bank_observation
from app.bank_posting_checks import evaluate_bank_posting_check


class BankPostingCheckTests(unittest.TestCase):
    def payload(self):
        payload = fact_payload()
        payload["transfers"] = [transfer_fact()]
        payload["ledger"] = [
            ledger_fact(),
            {**ledger_fact(2), "account_id": "bob", "delta": 1000},
        ]
        return payload

    def evaluate(self, payload):
        return evaluate_bank_posting_check(project_bank_observation(payload))

    def test_complete_posting_and_empty_obligations(self) -> None:
        result = self.evaluate(self.payload())
        self.assertEqual(
            (result.outcome, result.checked_items, result.violations), ("passed", 1, 0)
        )
        result = self.evaluate(fact_payload())
        self.assertEqual((result.outcome, result.checked_items), ("passed", 0))

    def test_missing_debit_credit_or_all_postings(self) -> None:
        for retained in (
            [],
            self.payload()["ledger"][:1],
            self.payload()["ledger"][1:],
        ):
            payload = self.payload()
            payload["ledger"] = retained
            result = self.evaluate(payload)
            self.assertEqual((result.outcome, result.violations), ("violated", 1))

    def test_balanced_duplicate_pairs_do_not_disappear_as_set_members(self) -> None:
        payload = self.payload()
        payload["ledger"] += [
            ledger_fact(3),
            {**ledger_fact(4), "account_id": "bob", "delta": 1000},
        ]
        self.assertEqual(sum(row["delta"] for row in payload["ledger"]), 0)
        self.assertEqual(self.evaluate(payload).outcome, "violated")

    def test_wrong_accounts_amounts_and_zero_delta(self) -> None:
        for update in (
            {"account_id": "bob"},
            {"account_id": "unknown"},
            {"delta": -999},
            {"delta": 0},
            {"delta": 1000},
        ):
            payload = self.payload()
            payload["ledger"][0].update(update)
            self.assertEqual(self.evaluate(payload).outcome, "violated")

    def test_invalid_transfer_parties_fail_even_when_pending(self) -> None:
        for update in ({"source": "unknown"}, {"destination": "alice"}):
            payload = self.payload()
            payload["transfers"][0].update({"status": "pending", **update})
            payload["ledger"] = []
            self.assertEqual(self.evaluate(payload).outcome, "violated")

    def test_pending_transfers_must_have_no_postings(self) -> None:
        payload = self.payload()
        payload["transfers"][0]["status"] = "pending"
        self.assertEqual(self.evaluate(payload).outcome, "violated")
        payload["ledger"] = []
        self.assertEqual(self.evaluate(payload).outcome, "passed")

    def test_orphans_are_counted_not_ignored(self) -> None:
        payload = self.payload()
        payload["ledger"] += [
            {**ledger_fact(3), "transfer_id": 999},
            {**ledger_fact(4), "transfer_id": 999},
        ]
        result = self.evaluate(payload)
        self.assertEqual(
            (result.outcome, result.checked_items, result.violations),
            ("violated", 3, 2),
        )
        payload["transfers"] = []
        result = self.evaluate(payload)
        self.assertEqual((result.checked_items, result.violations), (4, 4))

    def test_order_independence_no_mutation_and_bypass_revalidation(self) -> None:
        payload = self.payload()
        saved = deepcopy(payload)
        result = self.evaluate(payload)
        self.assertEqual(payload, saved)
        payload["ledger"].reverse()
        self.assertEqual(self.evaluate(payload), result)
        facts = project_bank_observation(payload)
        invalid = facts.model_copy(update={"accounts": ()})
        self.assertEqual(evaluate_bank_posting_check(invalid).outcome, "unevaluable")

    def test_actual_demo_posting_completeness(self) -> None:
        root = Path(__file__).resolve().parents[2]
        with patch("sys.path", [str(root / "sandbox-app"), *sys.path]):
            from bank_sandbox.demo import demonstrate
        with patch("socket.socket.connect", side_effect=AssertionError("No network")):
            with TemporaryDirectory(prefix="vultur-f15-postings-") as temporary:
                result = demonstrate(Path(temporary))
        self.assertEqual(self.evaluate(result["safe"]["outcome"]).outcome, "passed")
        failed = self.evaluate(result["unsafe"]["outcome"])
        self.assertEqual((failed.outcome, failed.violations), ("violated", 1))


if __name__ == "__main__":
    unittest.main()
