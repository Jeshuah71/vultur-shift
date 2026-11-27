"""Real temporary SQLite and in-process HTTP; never contact external services."""

import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from bank_sandbox.demo import TRANSFER, demonstrate
from bank_sandbox.flags import MockFlagEvaluator, evaluate_flags
from bank_sandbox.main import MAX_BODY_BYTES, create_app
from bank_sandbox.models import FLAG_NAMES, FlagChange, Transfer
from bank_sandbox.store import MAX_TRANSACTIONS, BankError, BankStore


class BankTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = TemporaryDirectory(prefix="vultur-bank-test-")
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / "bank.sqlite3"
        # Catch accidental SDK/network integrations introduced in future edits.
        self.network = patch(
            "socket.socket.connect", side_effect=AssertionError("No network")
        )
        self.network.start()
        self.addCleanup(self.network.stop)
        self.client = self.enterContext(
            TestClient(
                create_app(self.path),
                base_url="http://127.0.0.1:8003",
            )
        )

    def flag(self, name: str, enabled: bool = True) -> dict[str, Any]:
        response = self.client.post("/flags", json={"name": name, "enabled": enabled})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def observation(self) -> dict[str, Any]:
        response = self.client.get("/observe")
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_deterministic_reset_and_private_database(self) -> None:
        baseline = self.observation()
        self.assertTrue(baseline["consistent"])
        self.assertEqual(sum(a["balance_cents"] for a in baseline["accounts"]), 150_000)
        self.assertEqual(baseline["flags"], dict.fromkeys(FLAG_NAMES, False))
        self.flag("instant_transfers")
        self.client.post("/transactions", json=TRANSFER).raise_for_status()
        self.assertEqual(self.client.post("/reset", json={}).json(), baseline)
        self.assertEqual(self.client.post("/reset", json={}).json(), baseline)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_immediate_transfer_and_balanced_ledger(self) -> None:
        self.flag("instant_transfers")
        receipt = self.client.post("/transactions", json=TRANSFER).json()
        self.assertEqual(receipt["status"], "posted")
        state = self.observation()
        self.assertEqual(
            [a["balance_cents"] for a in state["accounts"]], [99_000, 51_000]
        )
        self.assertEqual([e["delta"] for e in state["ledger"]], [-1000, 1000])
        self.assertTrue(all(state["checks"].values()))

    def test_pending_reservations_and_repeatable_settlement(self) -> None:
        request = {**TRANSFER, "amount_cents": 50_000}
        for key in ("one", "two"):
            response = self.client.post(
                "/transactions", json={**request, "idempotency_key": key}
            )
            self.assertEqual(response.json()["status"], "pending")
        self.assertEqual(
            self.client.post("/transactions", json=TRANSFER).status_code, 409
        )
        self.assertEqual(self.observation()["ledger"], [])
        self.flag("instant_transfers")
        # Pending reservations must also protect funds against instant transfers.
        self.assertEqual(
            self.client.post("/transactions", json=TRANSFER).status_code, 409
        )
        result = self.client.post("/settle", json={}).json()
        self.assertEqual(result["settled"], 2)
        self.assertTrue(result["observation"]["consistent"])
        self.assertEqual(self.client.post("/settle", json={}).json()["settled"], 0)

    def test_idempotency_replays_without_side_effects_and_conflicts(self) -> None:
        self.flag("idempotency_guard")
        self.flag("instant_transfers")
        first = self.client.post("/transactions", json=TRANSFER).json()
        baseline = self.observation()
        repeated = self.client.post("/transactions", json=TRANSFER).json()
        self.assertEqual(first["id"], repeated["id"])
        self.assertFalse(first["replayed"])
        self.assertTrue(repeated["replayed"])
        self.assertEqual(self.observation(), baseline)
        conflict = self.client.post(
            "/transactions", json={**TRANSFER, "amount_cents": 1001}
        )
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(conflict.json()["detail"], "idempotency_conflict")
        self.assertEqual(self.observation(), baseline)

    def test_pending_replay_after_settlement_and_reopen(self) -> None:
        self.flag("idempotency_guard")
        first = self.client.post("/transactions", json=TRANSFER).json()
        self.assertEqual(first["status"], "pending")
        self.assertTrue(
            self.client.post("/transactions", json=TRANSFER).json()["replayed"]
        )
        self.client.post("/settle", json={}).raise_for_status()
        store = BankStore(self.path)
        receipt = store.transfer(Transfer(**TRANSFER))
        self.assertTrue(receipt["replayed"])
        self.assertEqual(receipt["status"], "posted")
        self.assertEqual(len(store.observe()["transfers"]), 1)

    def test_disabled_idempotency_exposes_duplicate_processing(self) -> None:
        self.flag("instant_transfers")
        for _ in range(2):
            self.client.post("/transactions", json=TRANSFER).raise_for_status()
        state = self.observation()
        self.assertEqual(len(state["transfers"]), 2)
        self.assertEqual(state["accounts"][0]["balance_cents"], 98_000)
        self.assertTrue(state["consistent"])

    def test_fraud_and_engine_limits_reject_without_mutation(self) -> None:
        baseline = self.observation()
        too_large = self.client.post(
            "/transactions", json={**TRANSFER, "amount_cents": 60_000}
        )
        self.assertEqual(too_large.json()["detail"], "engine_transfer_limit")
        self.assertEqual(self.observation(), baseline)
        self.flag("transaction_engine_v2")
        self.flag("fraud_detection")
        baseline = self.observation()
        blocked = self.client.post(
            "/transactions", json={**TRANSFER, "amount_cents": 20_001}
        )
        self.assertEqual(blocked.json()["detail"], "synthetic_fraud_rejected")
        self.assertEqual(self.observation(), baseline)
        self.flag("fraud_detection", False)
        self.assertEqual(
            self.client.post(
                "/transactions",
                json={
                    **TRANSFER,
                    "amount_cents": 60_000,
                },
            ).status_code,
            200,
        )

    def test_cache_stays_consistent_across_flag_changes(self) -> None:
        self.flag("instant_transfers")
        self.client.post("/transactions", json=TRANSFER).raise_for_status()
        for enabled in (True, False, True):
            state = self.flag("balance_cache", enabled)
            self.assertTrue(state["checks"]["cache_agreement"])
            for account in state["accounts"]:
                self.assertEqual(
                    account["visible_balance_cents"], account["balance_cents"]
                )

    def test_history_demo_proves_durable_divergence_from_same_baseline(self) -> None:
        result = demonstrate(Path(self.temporary.name))
        self.assertTrue(result["same_baseline"])
        self.assertTrue(result["same_final_flags"])
        self.assertTrue(result["divergent_persistent_ledger"])
        safe, unsafe = (result[name]["outcome"] for name in ("safe", "unsafe"))
        self.assertEqual(safe["accounts"][0]["balance_cents"], 99_000)
        self.assertEqual(unsafe["accounts"][0]["balance_cents"], 99_000)
        self.assertEqual(len(safe["ledger"]), 2)
        self.assertEqual(len(unsafe["ledger"]), 1)
        self.assertFalse(unsafe["checks"]["ledger_conservation"])
        self.assertFalse(unsafe["checks"]["account_ledger_agreement"])
        self.assertFalse(unsafe["checks"]["transaction_postings"])

    def test_flag_rollback_does_not_repair_ledger_reset_does(self) -> None:
        baseline = self.observation()
        for name in ("transaction_engine_v2", "ledger_schema_v2", "instant_transfers"):
            self.flag(name)
        self.client.post("/transactions", json=TRANSFER).raise_for_status()
        for name in FLAG_NAMES:
            self.flag(name, False)
        state = self.observation()
        self.assertEqual(state["flags"], baseline["flags"])
        self.assertFalse(state["consistent"])
        self.assertEqual(self.client.post("/reset", json={}).json(), baseline)

    def test_defect_not_present_in_each_static_configuration_from_fresh_start(
        self,
    ) -> None:
        # Activating schema before engine is the supported initialization path.
        for engine, schema in (
            (False, False),
            (True, False),
            (False, True),
            (True, True),
        ):
            with self.subTest(engine=engine, schema=schema):
                self.client.post("/reset", json={}).raise_for_status()
                self.flag("ledger_schema_v2", schema)
                self.flag("transaction_engine_v2", engine)
                self.flag("instant_transfers")
                self.client.post("/transactions", json=TRANSFER).raise_for_status()
                self.assertTrue(self.observation()["consistent"])

    def test_invalid_payloads_redacted_and_no_mutation(self) -> None:
        baseline = self.observation()
        for changes in (
            {"amount_cents": 0},
            {"amount_cents": -1},
            {"amount_cents": True},
            {"amount_cents": 1.5},
            {"amount_cents": "1000"},
            {"amount_cents": 100_001},
            {"source": "unknown"},
            {"destination": "alice"},
            {"idempotency_key": ""},
            {"idempotency_key": "x" * 65},
            {"management_key": "synthetic-private"},
        ):
            with self.subTest(changes=changes):
                response = self.client.post(
                    "/transactions", json={**TRANSFER, **changes}
                )
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json(), {"detail": "invalid_request"})
                self.assertEqual(self.observation(), baseline)
        for payload in (
            {"name": "unknown", "enabled": True},
            {"name": "balance_cache", "enabled": 1},
        ):
            self.assertEqual(self.client.post("/flags", json=payload).status_code, 422)
        malformed = self.client.post(
            "/transactions",
            content=b'{"secret":',
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(malformed.json(), {"detail": "invalid_request"})

    def test_browser_host_content_type_and_body_guards(self) -> None:
        baseline = self.observation()
        for endpoint in ("/reset", "/flags", "/transactions", "/settle"):
            with self.subTest(endpoint=endpoint):
                for headers in (
                    {"Origin": "https://attacker.invalid"},
                    {"Origin": "null"},
                    {"Sec-Fetch-Site": "cross-site"},
                    {"Host": "attacker.invalid:8003"},
                ):
                    self.assertEqual(
                        self.client.post(
                            endpoint, json={}, headers=headers
                        ).status_code,
                        403,
                    )
                self.assertEqual(
                    self.client.post(endpoint, content="{}").status_code, 415
                )
                response = self.client.post(
                    endpoint,
                    content=b"x" * (MAX_BODY_BYTES + 1),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(response.status_code, 413)
        self.assertEqual(self.observation(), baseline)
        self.assertEqual(
            self.client.get("/observe", headers={"Host": "evil.invalid"}).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/reset",
                json={},
                headers={
                    "Origin": "http://localhost:8003",
                },
            ).status_code,
            200,
        )

    def test_atomic_rollback_when_ledger_insert_fails(self) -> None:
        self.flag("instant_transfers")
        baseline = self.observation()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "CREATE TRIGGER reject_ledger BEFORE INSERT ON ledger "
                "BEGIN SELECT RAISE(ABORT, 'synthetic internal error'); END"
            )
        response = self.client.post("/transactions", json=TRANSFER)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": "sandbox_storage_unavailable"})
        self.assertEqual(self.observation(), baseline)

    def test_parallel_idempotency_serializes_across_store_instances(self) -> None:
        self.flag("idempotency_guard")
        self.flag("instant_transfers")

        def submit(_: int) -> dict[str, Any]:
            return BankStore(self.path).transfer(Transfer(**TRANSFER))

        with ThreadPoolExecutor(max_workers=2) as pool:
            receipts = list(pool.map(submit, range(2)))
        self.assertEqual({r["id"] for r in receipts}, {1})
        self.assertEqual(sum(not r["replayed"] for r in receipts), 1)
        self.assertEqual(len(self.observation()["ledger"]), 2)

    def test_transaction_capacity_and_replay_at_capacity(self) -> None:
        self.flag("idempotency_guard")
        self.client.post("/transactions", json=TRANSFER).raise_for_status()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executemany(
                "INSERT INTO transfers(request_key,source,destination,amount,status) "
                "VALUES (?, 'alice', 'bob', 1, 'pending')",
                [(f"capacity-{i}",) for i in range(MAX_TRANSACTIONS - 1)],
            )
        self.assertTrue(
            self.client.post("/transactions", json=TRANSFER).json()["replayed"]
        )
        response = self.client.post(
            "/transactions",
            json={
                **TRANSFER,
                "idempotency_key": "over-capacity",
            },
        )
        self.assertEqual(response.status_code, 429)

    def test_refuses_unrelated_database_and_symlink(self) -> None:
        other = Path(self.temporary.name) / "unrelated.sqlite3"
        with closing(sqlite3.connect(other)) as db, db:
            db.execute("CREATE TABLE important (value TEXT)")
            db.execute("INSERT INTO important VALUES ('preserved')")
        other.chmod(0o600)
        with self.assertRaisesRegex(BankError, "not_a_bank_database"):
            BankStore(other)
        with closing(sqlite3.connect(other)) as db, db:
            self.assertEqual(
                db.execute("SELECT value FROM important").fetchone()[0], "preserved"
            )
        linked = Path(self.temporary.name) / "linked.sqlite3"
        linked.symlink_to(self.path)
        with self.assertRaisesRegex(BankError, "unsafe_database"):
            BankStore(linked)

    def test_evaluator_contract_and_model_bypass_revalidation(self) -> None:
        values = dict.fromkeys(FLAG_NAMES, False)
        self.assertEqual(evaluate_flags(MockFlagEvaluator(values)), values)
        with self.assertRaises(ValueError):
            MockFlagEvaluator({})
        with self.assertRaises(ValueError):
            MockFlagEvaluator({**values, "balance_cache": 1})

        class FakeSdkFlagSet:
            def is_feature_enabled(self, feature_name: str) -> bool:
                return feature_name == "fraud_detection"

        self.assertTrue(evaluate_flags(FakeSdkFlagSet())["fraud_detection"])
        store = BankStore(self.path)
        with self.assertRaises(ValidationError):
            store.change_flag(FlagChange.model_construct(name="unknown", enabled=True))
        with self.assertRaises(ValidationError):
            store.transfer(Transfer.model_construct(**{**TRANSFER, "amount_cents": -1}))

    def test_concurrent_pending_reservations_prevent_overdraft(self) -> None:
        self.flag("transaction_engine_v2")

        def submit(index: int) -> str:
            try:
                BankStore(self.path).transfer(
                    Transfer(
                        **{
                            **TRANSFER,
                            "amount_cents": 60_000,
                            "idempotency_key": f"competing-{index}",
                        }
                    )
                )
                return "accepted"
            except BankError as error:
                return error.code

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(submit, range(2)))
        self.assertCountEqual(outcomes, ["accepted", "insufficient_funds"])
        state = self.observation()
        self.assertEqual(len(state["transfers"]), 1)
        self.assertTrue(state["consistent"])
        settled = self.client.post("/settle", json={}).json()
        self.assertTrue(settled["observation"]["consistent"])

    def test_credit_failure_rolls_back_already_inserted_debit(self) -> None:
        self.flag("instant_transfers")
        baseline = self.observation()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "CREATE TRIGGER reject_credit BEFORE INSERT ON ledger "
                "WHEN NEW.delta > 0 BEGIN SELECT RAISE(ABORT, 'credit failed'); END"
            )
        response = self.client.post("/transactions", json=TRANSFER)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.observation(), baseline)

    def test_duplicate_headers_and_streamed_body_rejected(self) -> None:
        baseline = self.observation()
        for headers in (
            [("Host", "127.0.0.1:8003"), ("Host", "evil.invalid")],
            [("Origin", "http://localhost:8003"), ("Origin", "https://evil.invalid")],
            [("Content-Type", "application/json"), ("Content-Type", "text/plain")],
        ):
            response = self.client.post("/reset", json={}, headers=headers)
            self.assertIn(response.status_code, (403, 415))

        def chunks():
            yield b" " * (MAX_BODY_BYTES // 2)
            yield b" " * (MAX_BODY_BYTES // 2)
            yield b"x"

        response = self.client.post(
            "/reset",
            content=chunks(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 413)
        self.assertEqual(self.observation(), baseline)

    def test_pending_settlement_uses_current_schema_not_retroactive_fraud(self) -> None:
        response = self.client.post(
            "/transactions",
            json={
                **TRANSFER,
                "amount_cents": 30_000,
            },
        )
        self.assertEqual(response.json()["status"], "pending")
        self.flag("fraud_detection")
        result = self.client.post("/settle", json={}).json()
        self.assertEqual(result["settled"], 1)
        self.assertTrue(result["observation"]["consistent"])
        self.client.post("/reset", json={}).raise_for_status()
        self.client.post("/transactions", json=TRANSFER).raise_for_status()
        self.flag("transaction_engine_v2")
        self.flag("ledger_schema_v2")
        result = self.client.post("/settle", json={}).json()
        self.assertFalse(result["observation"]["consistent"])


if __name__ == "__main__":
    unittest.main()
