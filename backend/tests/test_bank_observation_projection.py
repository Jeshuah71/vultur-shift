"""Independent selected facts from raw synthetic Bank observations."""

import sys
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from test_bank_invariant_facts import fact_payload, ledger_fact, transfer_fact

from app.bank_observation_projection import project_bank_observation
from app.invariant_primitives import InvariantInputError


class BankObservationProjectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(
            patch("socket.socket.connect", side_effect=AssertionError("No network"))
        )

    def error(self, payload, code) -> None:
        with self.assertRaises(InvariantInputError) as caught:
            project_bank_observation(payload)
        self.assertEqual(caught.exception.code, code)
        self.assertEqual(str(caught.exception), code)

    def test_selects_facts_and_ignores_target_claims(self) -> None:
        payload = fact_payload()
        expected = project_bank_observation(payload)
        payload["consistent"] = False
        payload["checks"] = {"balance_conservation": False}
        payload["accounts"][0]["ledger_balance_cents"] = -99999
        self.assertEqual(project_bank_observation(payload), expected)

    def test_missing_fields_at_every_level(self) -> None:
        for field in ("fixture", "accounts", "transfers", "ledger"):
            payload = fact_payload()
            del payload[field]
            self.error(payload, "missing_field")
        for collection, record, field in (
            ("accounts", fact_payload()["accounts"][0], "balance_cents"),
            ("transfers", transfer_fact(), "amount"),
            ("ledger", ledger_fact(), "delta"),
        ):
            payload = fact_payload()
            record = deepcopy(record)
            del record[field]
            if collection == "accounts":
                payload[collection] = (record, payload[collection][1])
            else:
                payload[collection] = (record,)
            self.error(payload, "missing_field")

    def test_null_and_invalid_types_remain_distinct(self) -> None:
        for field in ("fixture", "accounts", "transfers", "ledger"):
            self.error({**fact_payload(), field: None}, "null_value")
        for value, code in (
            (None, "null_value"),
            (True, "invalid_type"),
            (1.5, "invalid_type"),
            ("1", "invalid_type"),
            (1 << 63, "arithmetic_limit"),
        ):
            payload = fact_payload()
            payload["accounts"][0]["balance_cents"] = value
            self.error(payload, code)
        self.error([], "invalid_type")
        self.error(None, "null_value")

    def test_empty_and_oversized_collections(self) -> None:
        projected = project_bank_observation(fact_payload())
        self.assertEqual(projected.transfers, ())
        self.assertEqual(projected.ledger, ())
        self.error({**fact_payload(), "accounts": []}, "insufficient_evidence")
        self.error({**fact_payload(), "accounts": [None] * 3}, "resource_limit")
        self.error({**fact_payload(), "transfers": [None] * 1001}, "resource_limit")
        self.error({**fact_payload(), "ledger": [None] * 2001}, "resource_limit")

    def test_invalid_structure_and_duplicate_ids(self) -> None:
        for record in (
            {**transfer_fact(), "amount": 0},
            {**transfer_fact(), "amount": 100001},
            {**transfer_fact(), "status": "unknown"},
        ):
            self.error({**fact_payload(), "transfers": [record]}, "invalid_structure")
        self.error(
            {**fact_payload(), "ledger": [ledger_fact(), ledger_fact()]},
            "invalid_structure",
        )
        self.error({**fact_payload(), "fixture": "unknown"}, "invalid_structure")

    def test_text_types_lengths_and_raw_error_redaction(self) -> None:
        for value, code in (
            (None, "null_value"),
            (True, "invalid_type"),
            ("x" * 65, "resource_limit"),
            ("invalid name", "invalid_structure"),
        ):
            self.error(
                {
                    **fact_payload(),
                    "transfers": [
                        {**transfer_fact(), "request_key": value},
                    ],
                },
                code,
            )
        with self.assertRaises(InvariantInputError) as caught:
            project_bank_observation({**fact_payload(), "fixture": "synthetic-private"})
        self.assertNotIn("synthetic-private", repr(caught.exception))

    def test_snapshot_does_not_retain_mutable_input_records(self) -> None:
        payload = fact_payload()
        payload["transfers"] = [transfer_fact()]
        projected = project_bank_observation(payload)
        payload["accounts"][0]["balance_cents"] = 0
        payload["transfers"][0]["amount"] = 2
        payload["transfers"].clear()
        self.assertEqual(projected.accounts[1].balance_cents, 50000)
        self.assertEqual(projected.transfers[0].amount, 1000)

    def test_arbitrary_iterators_are_not_consumed(self) -> None:
        def forbidden():
            raise AssertionError("Must not consume iterators")
            yield  # pragma: no cover

        self.error({**fact_payload(), "ledger": forbidden()}, "invalid_type")

    def test_real_matched_bank_demo_observations(self) -> None:
        root = Path(__file__).resolve().parents[2]
        with patch("sys.path", [str(root / "sandbox-app"), *sys.path]):
            from bank_sandbox.demo import demonstrate
        with TemporaryDirectory(prefix="vultur-f15-projection-") as temporary:
            result = demonstrate(Path(temporary))
        safe = project_bank_observation(result["safe"]["outcome"])
        unsafe = project_bank_observation(result["unsafe"]["outcome"])
        self.assertEqual(len(safe.ledger), 2)
        self.assertEqual(len(unsafe.ledger), 1)
        self.assertEqual(
            project_bank_observation(result["safe"]["baseline"]),
            project_bank_observation(result["unsafe"]["baseline"]),
        )
        tampered = deepcopy(result["unsafe"]["outcome"])
        tampered["consistent"] = True
        tampered["checks"] = {key: True for key in tampered["checks"]}
        for account in tampered["accounts"]:
            account["ledger_balance_cents"] = account["balance_cents"]
        self.assertEqual(project_bank_observation(tampered), unsafe)


if __name__ == "__main__":
    unittest.main()
