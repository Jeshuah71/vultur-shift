"""Measured retry effects against real private temporary Bank storage."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.bank_idempotency_checks import evaluate_bank_idempotency_checks
from app.bank_observation_projection import project_bank_observation
from app.bank_receipt_facts import project_bank_receipt


class BankIdempotencyCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(
            patch("socket.socket.connect", side_effect=AssertionError("No network"))
        )
        root = Path(__file__).resolve().parents[2]
        with patch("sys.path", [str(root / "sandbox-app"), *sys.path]):
            from bank_sandbox.models import FlagChange, Transfer
            from bank_sandbox.store import BankStore
        self.FlagChange = FlagChange
        self.Transfer = Transfer
        self.store = BankStore(
            Path(self.enterContext(TemporaryDirectory(prefix="vultur-f15-retry-")))
            / "bank.sqlite3"
        )
        self.request = Transfer(
            source="alice",
            destination="bob",
            amount_cents=1000,
            idempotency_key="test-key",
        )

    def evidence(self, *, guard=True, instant=False, settle_before_observation=False):
        self.store.change_flag(self.FlagChange(name="idempotency_guard", enabled=guard))
        self.store.change_flag(
            self.FlagChange(name="instant_transfers", enabled=instant)
        )
        first = self.store.transfer(self.request)
        if settle_before_observation:
            self.store.settle()
        before = self.store.observe()
        retry = self.store.transfer(self.request)
        after = self.store.observe()
        return {
            "first_receipt": project_bank_receipt(first),
            "retry_receipt": project_bank_receipt(retry),
            "before": project_bank_observation(before),
            "after": project_bank_observation(after),
        }

    def test_pending_idempotent_retry_passes(self) -> None:
        evidence = self.evidence()
        results = evaluate_bank_idempotency_checks(**evidence)
        self.assertTrue(all(r.outcome == "passed" for r in results.values()))
        self.assertEqual(evidence["first_receipt"].status, "pending")

    def test_posted_idempotent_retry_passes(self) -> None:
        results = evaluate_bank_idempotency_checks(**self.evidence(instant=True))
        self.assertTrue(all(r.outcome == "passed" for r in results.values()))

    def test_pending_duplicates_detected_without_ledger_or_balance_changes(
        self,
    ) -> None:
        results = evaluate_bank_idempotency_checks(**self.evidence(guard=False))
        self.assertEqual(results["unchanged_accounts"].outcome, "passed")
        self.assertEqual(results["unchanged_ledger"].outcome, "passed")
        self.assertEqual(results["unchanged_transfers"].outcome, "violated")
        self.assertEqual(results["same_transfer_identity"].outcome, "violated")

    def test_posted_duplicate_effects_are_detected(self) -> None:
        results = evaluate_bank_idempotency_checks(
            **self.evidence(guard=False, instant=True)
        )
        for check_id in (
            "same_transfer_identity",
            "unchanged_accounts",
            "unchanged_transfers",
            "unchanged_ledger",
        ):
            self.assertEqual(results[check_id].outcome, "violated")

    def test_forged_replay_claim_cannot_hide_duplicate(self) -> None:
        evidence = self.evidence(guard=False)
        evidence["retry_receipt"] = evidence["retry_receipt"].model_copy(
            update={"replayed": True}
        )
        results = evaluate_bank_idempotency_checks(**evidence)
        self.assertEqual(results["unchanged_transfers"].outcome, "violated")

    def test_missing_evidence_is_unevaluable(self) -> None:
        evidence = self.evidence()
        for field in evidence:
            results = evaluate_bank_idempotency_checks(**{**evidence, field: None})
            self.assertTrue(
                all(r.code == "missing_observation" for r in results.values())
            )

    def test_missing_or_conflicting_transfer_evidence_never_passes(self) -> None:
        evidence = self.evidence()
        for field in ("before", "after"):
            changed = evidence[field].model_copy(update={"transfers": ()})
            results = evaluate_bank_idempotency_checks(**{**evidence, field: changed})
            self.assertTrue(
                all(r.code == "insufficient_evidence" for r in results.values())
            )
        for update in ({"amount_cents": 999}, {"status": "posted"}):
            changed = evidence["first_receipt"].model_copy(update=update)
            results = evaluate_bank_idempotency_checks(
                **{**evidence, "first_receipt": changed}
            )
            self.assertTrue(all(r.outcome == "unevaluable" for r in results.values()))

    def test_settlement_between_first_receipt_and_before_observation_is_allowed(
        self,
    ) -> None:
        evidence = self.evidence(settle_before_observation=True)
        self.assertEqual(evidence["first_receipt"].status, "pending")
        self.assertEqual(evidence["retry_receipt"].status, "posted")
        results = evaluate_bank_idempotency_checks(**evidence)
        self.assertTrue(all(r.outcome == "passed" for r in results.values()))

    def test_bypass_and_account_context_are_revalidated(self) -> None:
        evidence = self.evidence()
        changed = evidence["first_receipt"].model_copy(update={"amount_cents": True})
        results = evaluate_bank_idempotency_checks(
            **{**evidence, "first_receipt": changed}
        )
        self.assertTrue(all(r.code == "invalid_structure" for r in results.values()))
        facts = evidence["after"]
        account = facts.accounts[0].model_copy(update={"id": "other"})
        changed = facts.model_copy(update={"accounts": (account, facts.accounts[1])})
        results = evaluate_bank_idempotency_checks(**{**evidence, "after": changed})
        self.assertTrue(all(r.code == "context_mismatch" for r in results.values()))

    def test_deterministic_results_and_no_mutation(self) -> None:
        evidence = self.evidence(instant=True)
        saved = {key: value.model_dump_json() for key, value in evidence.items()}
        result = evaluate_bank_idempotency_checks(**evidence)
        self.assertEqual(evaluate_bank_idempotency_checks(**evidence), result)
        self.assertEqual(
            {key: value.model_dump_json() for key, value in evidence.items()}, saved
        )
        self.assertNotIn("test-key", repr(result))

    def test_earlier_duplicates_are_not_claimed_to_be_repaired(self) -> None:
        self.store.transfer(self.request)
        self.store.transfer(self.request)
        evidence = self.evidence(guard=True)
        self.assertEqual(len(evidence["before"].transfers), 2)
        results = evaluate_bank_idempotency_checks(**evidence)
        self.assertTrue(all(r.outcome == "passed" for r in results.values()))
        self.assertEqual(len(evidence["after"].transfers), 2)


if __name__ == "__main__":
    unittest.main()
