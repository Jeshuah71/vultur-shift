"""Exercise real SQLite CAS without sockets or Flagsmith operations."""

import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch

from pydantic import ValidationError

from bank_sandbox.models import FLAG_NAMES, FlagChange, Transfer
from bank_sandbox.store import BankError, BankStore


class ConditionalFlagTests(unittest.TestCase):
    def setUp(self):
        temporary = self.enterContext(TemporaryDirectory(prefix="vultur-cas-test-"))
        self.path = Path(temporary) / "bank.sqlite3"
        self.store = BankStore(self.path)
        self.enterContext(
            patch("socket.socket.connect", side_effect=AssertionError("No network"))
        )

    def enable(self, name):
        return self.store.compare_and_set_flag(
            FlagChange(name=name, enabled=True),
            expected_enabled=False,
        )

    def test_pristine_reset_preserves_baseline_and_refuses_used_bank(self):
        before = self.store.observe()
        self.assertEqual(self.store.reset_if_pristine(), before)
        self.enable("ledger_schema_v2")
        changed = self.store.observe()
        with self.assertRaises(BankError):
            self.store.reset_if_pristine()
        self.assertEqual(self.store.observe(), changed)
        self.store.reset()
        self.store.transfer(
            Transfer(
                source="alice",
                destination="bob",
                amount_cents=1,
                idempotency_key="prior",
            )
        )
        used = self.store.observe()
        with self.assertRaises(BankError):
            self.store.reset_if_pristine()
        self.assertEqual(self.store.observe(), used)

    def test_pristine_reset_cannot_erase_a_competing_flag_write(self):
        barrier = Barrier(2, timeout=5)
        other = BankStore(self.path)

        def reset():
            barrier.wait()
            try:
                self.store.reset_if_pristine()
                return "reset"
            except BankError as error:
                return error.code

        def write():
            barrier.wait()
            other.compare_and_set_flag(
                FlagChange(name="ledger_schema_v2", enabled=True),
                expected_enabled=False,
            )
            return "written"

        with ThreadPoolExecutor(max_workers=2) as pool:
            reset_future = pool.submit(reset)
            write_future = pool.submit(write)
            self.assertIn(
                reset_future.result(timeout=5), {"reset", "baseline_conflict"}
            )
            self.assertEqual(write_future.result(timeout=5), "written")
        self.assertTrue(self.store.observe()["flags"]["ledger_schema_v2"])

    def test_pristine_reset_refuses_corrupt_account_baseline(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE accounts SET cached=cached-1 WHERE id='alice'")
            db.commit()
        with self.assertRaises(BankError):
            self.store.reset_if_pristine()

    def test_success_noop_and_fresh_reopen(self):
        self.enable("ledger_schema_v2")
        result = self.enable("transaction_engine_v2")
        self.assertEqual(result["writer_schema"], 2)
        self.assertEqual(BankStore(self.path).observe(), result)
        same = self.store.compare_and_set_flag(
            FlagChange(name="transaction_engine_v2", enabled=True),
            expected_enabled=True,
        )
        self.assertEqual(same, result)
        self.store.compare_and_set_flag(
            FlagChange(name="transaction_engine_v2", enabled=False),
            expected_enabled=True,
        )
        self.assertFalse(self.store.observe()["flags"]["transaction_engine_v2"])

    def test_conflict_leaves_everything_unchanged(self):
        before = self.store.observe()
        with self.assertRaises(BankError) as caught:
            self.store.compare_and_set_flag(
                FlagChange(name="transaction_engine_v2", enabled=True),
                expected_enabled=True,
            )
        self.assertEqual(caught.exception.code, "configuration_conflict")
        self.assertEqual(self.store.observe(), before)

    def test_strict_values_and_bypass_model_revalidation(self):
        before = self.store.observe()
        for expected in (0, 1, "false", None):
            with (
                self.subTest(expected=expected),
                self.assertRaises(BankError) as caught,
            ):
                self.store.compare_and_set_flag(
                    FlagChange(name="transaction_engine_v2", enabled=True),
                    expected_enabled=expected,
                )
            self.assertEqual(caught.exception.code, "invalid_flag_expectation")
        with self.assertRaises(ValidationError):
            self.store.compare_and_set_flag(
                FlagChange.model_construct(name="unknown", enabled=True),
                expected_enabled=False,
            )
        self.assertEqual(self.store.observe(), before)

    def test_writer_failure_rolls_back_flag_and_metadata(self):
        before = self.store.observe()
        # The trigger fails AFTER the flag UPDATE, exercising real rollback.
        with closing(sqlite3.connect(self.path)) as db:
            db.execute(
                "CREATE TRIGGER reject_writer BEFORE UPDATE ON metadata "
                "BEGIN SELECT RAISE(ABORT, 'injected'); END"
            )
            db.commit()
        with self.assertRaises(sqlite3.IntegrityError):
            self.enable("transaction_engine_v2")
        self.assertEqual(BankStore(self.path).observe(), before)

    def test_invalid_stored_value_is_not_coerced(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE flags SET enabled=2 WHERE name='transaction_engine_v2'")
            db.commit()
        with self.assertRaises(BankError) as caught:
            self.enable("transaction_engine_v2")
        self.assertEqual(caught.exception.code, "invalid_flag_state")

    def test_competing_connections_only_one_wins(self):
        other = BankStore(self.path)
        barrier = Barrier(2, timeout=5)

        def attempt(store):
            barrier.wait()
            try:
                store.compare_and_set_flag(
                    FlagChange(name="transaction_engine_v2", enabled=True),
                    expected_enabled=False,
                )
                return "changed"
            except BankError as error:
                return error.code

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(attempt, (self.store, other)))
        self.assertCountEqual(outcomes, ("changed", "configuration_conflict"))
        self.assertTrue(self.store.observe()["flags"]["transaction_engine_v2"])

    def test_matched_cas_histories_preserve_persistent_defect(self):
        outcomes = []
        baselines = []
        for first_two in (
            ("ledger_schema_v2", "transaction_engine_v2"),
            ("transaction_engine_v2", "ledger_schema_v2"),
        ):
            store = BankStore(self.path.with_name(first_two[0] + ".sqlite3"))
            baselines.append(store.observe())
            for name in (*first_two, *FLAG_NAMES[2:]):
                store.compare_and_set_flag(
                    FlagChange(name=name, enabled=True), expected_enabled=False
                )
            store.transfer(
                Transfer(
                    source="alice",
                    destination="bob",
                    amount_cents=1000,
                    idempotency_key="matched",
                )
            )
            outcomes.append(BankStore(store.path).observe())
        safe, unsafe = outcomes
        self.assertEqual(baselines[0], baselines[1])
        self.assertEqual(safe["flags"], unsafe["flags"])

        def balances(observation):
            return [(a["id"], a["balance_cents"]) for a in observation["accounts"]]

        self.assertEqual(balances(safe), balances(unsafe))
        self.assertEqual(sum(row["delta"] for row in safe["ledger"]), 0)
        self.assertEqual(sum(row["delta"] for row in unsafe["ledger"]), 1000)
        self.assertEqual((len(safe["ledger"]), len(unsafe["ledger"])), (2, 1))


if __name__ == "__main__":
    unittest.main()
