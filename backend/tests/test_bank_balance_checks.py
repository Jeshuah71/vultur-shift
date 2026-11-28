"""Conservation and reconciliation from facts, never target verdicts."""

import sys
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from test_bank_invariant_facts import fact_payload, ledger_fact

from app.bank_balance_checks import evaluate_bank_balance_checks
from app.bank_observation_projection import project_bank_observation


class BankBalanceCheckTests(unittest.TestCase):
    def evaluate(self, current, baseline=None, expected=150000):
        return evaluate_bank_balance_checks(
            current, expected_total_cents=expected, baseline=baseline
        )

    def test_reset_facts_pass_all_checks(self) -> None:
        facts = project_bank_observation(fact_payload())
        results = self.evaluate(facts, facts)
        self.assertTrue(all(result.outcome == "passed" for result in results.values()))
        self.assertEqual(results["account_ledger_agreement"].checked_items, 2)

    def test_real_matched_histories_independently_expose_ledger_defect(self) -> None:
        root = Path(__file__).resolve().parents[2]
        with patch("sys.path", [str(root / "sandbox-app"), *sys.path]):
            from bank_sandbox.demo import demonstrate
        with patch("socket.socket.connect", side_effect=AssertionError("No network")):
            with TemporaryDirectory(prefix="vultur-f15-balances-") as temporary:
                demonstration = demonstrate(Path(temporary))
        for name in ("safe", "unsafe"):
            raw = deepcopy(demonstration[name]["outcome"])
            raw["consistent"] = True
            raw["checks"] = {key: True for key in raw["checks"]}
            for account in raw["accounts"]:
                account["ledger_balance_cents"] = account["balance_cents"]
            baseline = project_bank_observation(demonstration[name]["baseline"])
            results = self.evaluate(project_bank_observation(raw), baseline)
            self.assertEqual(results["balance_conservation"].outcome, "passed")
            self.assertEqual(results["cache_agreement"].outcome, "passed")
            expected = "passed" if name == "safe" else "violated"
            self.assertEqual(results["ledger_conservation"].outcome, expected)
            self.assertEqual(results["account_ledger_agreement"].outcome, expected)

    def test_baseline_missing_invalid_or_account_context_mismatched(self) -> None:
        facts = project_bank_observation(fact_payload())
        self.assertEqual(
            self.evaluate(facts)["account_ledger_agreement"].code, "missing_observation"
        )
        invalid = facts.model_copy(update={"accounts": ()})
        self.assertEqual(
            self.evaluate(facts, invalid)["account_ledger_agreement"].code,
            "invalid_structure",
        )
        payload = fact_payload()
        payload["accounts"][0]["id"] = "other"
        other = project_bank_observation(payload)
        self.assertEqual(
            self.evaluate(facts, other)["account_ledger_agreement"].code,
            "context_mismatch",
        )
        self.assertEqual(self.evaluate(facts)["ledger_conservation"].outcome, "passed")

    def test_missing_or_changed_baseline_ledger_is_not_silently_subtracted(
        self,
    ) -> None:
        payload = fact_payload()
        payload["ledger"] = [ledger_fact()]
        before = project_bank_observation(payload)
        current = project_bank_observation(fact_payload())
        self.assertEqual(
            self.evaluate(current, before)["account_ledger_agreement"].code,
            "insufficient_evidence",
        )
        payload["ledger"][0]["delta"] = -2
        current = project_bank_observation(payload)
        self.assertEqual(
            self.evaluate(current, before)["account_ledger_agreement"].code,
            "insufficient_evidence",
        )

    def test_unknown_account_posting_reconciliation_is_unevaluable(self) -> None:
        payload = fact_payload()
        payload["ledger"] = [{**ledger_fact(), "account_id": "unknown"}]
        baseline = project_bank_observation(fact_payload())
        result = self.evaluate(project_bank_observation(payload), baseline)
        self.assertEqual(result["account_ledger_agreement"].code, "invalid_structure")

    def test_negative_balances_and_cache_disagreements(self) -> None:
        payload = fact_payload()
        payload["accounts"][0]["balance_cents"] = -1
        payload["accounts"][0]["cached_balance_cents"] = 1
        payload["accounts"][0]["visible_balance_cents"] = 2
        results = self.evaluate(project_bank_observation(payload))
        self.assertEqual(results["nonnegative_balances"].violations, 1)
        self.assertEqual(results["cache_agreement"].violations, 2)
        self.assertEqual(results["balance_conservation"].outcome, "violated")

    def test_arithmetic_limits_and_invalid_expected_total(self) -> None:
        payload = fact_payload()
        payload["accounts"][1]["balance_cents"] = (1 << 63) - 1
        baseline = project_bank_observation(payload)
        payload["ledger"] = [{**ledger_fact(), "delta": 1}]
        results = self.evaluate(project_bank_observation(payload), baseline)
        self.assertEqual(results["account_ledger_agreement"].code, "arithmetic_limit")
        self.assertEqual(results["balance_conservation"].code, "arithmetic_limit")
        normal = project_bank_observation(fact_payload())
        self.assertEqual(
            self.evaluate(normal, expected=True)["balance_conservation"].code,
            "invalid_type",
        )

    def test_current_bypass_is_revalidated(self) -> None:
        facts = project_bank_observation(fact_payload())
        invalid = facts.model_copy(update={"accounts": ()})
        results = self.evaluate(invalid, facts)
        self.assertTrue(
            all(result.outcome == "unevaluable" for result in results.values())
        )

    def test_nonempty_baseline_additions_reconcile_and_order_is_irrelevant(
        self,
    ) -> None:
        before = fact_payload()
        before["ledger"] = [
            ledger_fact(),
            {**ledger_fact(2), "account_id": "bob", "delta": 1000},
        ]
        before["accounts"][0]["balance_cents"] = 51000
        before["accounts"][1]["balance_cents"] = 99000
        after = deepcopy(before)
        after["ledger"] += [
            {**ledger_fact(3), "delta": -2000},
            {**ledger_fact(4), "account_id": "bob", "delta": 2000},
        ]
        after["accounts"][0]["balance_cents"] = 53000
        after["accounts"][1]["balance_cents"] = 97000
        baseline = project_bank_observation(before)
        current = project_bank_observation(after)
        result = self.evaluate(current, baseline)["account_ledger_agreement"]
        self.assertEqual(result.outcome, "passed")
        after["ledger"].reverse()
        self.assertEqual(
            self.evaluate(project_bank_observation(after), baseline)[
                "account_ledger_agreement"
            ],
            result,
        )


if __name__ == "__main__":
    unittest.main()
