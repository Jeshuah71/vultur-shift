"""Receipt schema and safe projection without trusting replay metadata."""

import unittest

from pydantic import ValidationError

from app.bank_receipt_facts import BankReceiptFact, project_bank_receipt
from app.invariant_primitives import InvariantInputError


def receipt_payload() -> dict:
    return {
        "id": 1,
        "idempotency_key": "test-key",
        "source": "alice",
        "destination": "bob",
        "amount_cents": 1000,
        "status": "pending",
        "replayed": False,
    }


class BankReceiptFactTests(unittest.TestCase):
    def error(self, payload, code):
        with self.assertRaises(InvariantInputError) as caught:
            project_bank_receipt(payload)
        self.assertEqual(caught.exception.code, code)
        self.assertEqual(str(caught.exception), code)

    def test_actual_fields_and_json_round_trip(self) -> None:
        result = project_bank_receipt(receipt_payload())
        self.assertEqual(result.idempotency_key, "test-key")
        self.assertEqual(result.amount_cents, 1000)
        self.assertEqual(
            BankReceiptFact.model_validate_json(result.model_dump_json()), result
        )
        self.assertNotIn("test-key", repr(result))

    def test_missing_fields_and_observation_names_are_not_substitutes(self) -> None:
        for field in receipt_payload():
            payload = receipt_payload()
            del payload[field]
            self.error(payload, "missing_field")
        payload = receipt_payload()
        payload["amount"] = payload.pop("amount_cents")
        self.error(payload, "missing_field")
        payload = receipt_payload()
        payload["request_key"] = payload.pop("idempotency_key")
        self.error(payload, "missing_field")

    def test_null_at_every_field(self) -> None:
        for field in receipt_payload():
            self.error({**receipt_payload(), field: None}, "null_value")

    def test_strict_integer_boolean_and_text_types(self) -> None:
        for field in ("id", "amount_cents"):
            for value in (True, 1.0, "1"):
                self.error({**receipt_payload(), field: value}, "invalid_type")
        for value in (0, 1, "true"):
            self.error({**receipt_payload(), "replayed": value}, "invalid_type")
        for field in ("idempotency_key", "source", "destination", "status"):
            self.error({**receipt_payload(), field: 1}, "invalid_type")

    def test_amount_ids_structure_and_text_budgets(self) -> None:
        for update in (
            {"amount_cents": 0},
            {"amount_cents": 100001},
            {"id": 0},
            {"status": "unknown"},
            {"source": "a b"},
        ):
            self.error({**receipt_payload(), **update}, "invalid_structure")
        self.error({**receipt_payload(), "amount_cents": 1 << 63}, "arithmetic_limit")
        self.error({**receipt_payload(), "idempotency_key": "x" * 65}, "resource_limit")
        for amount in (1, 100000):
            self.assertEqual(
                project_bank_receipt(
                    {**receipt_payload(), "amount_cents": amount}
                ).amount_cents,
                amount,
            )

    def test_pending_posted_and_replay_values_are_preserved_not_verdicts(self) -> None:
        for status in ("pending", "posted"):
            for replayed in (False, True):
                result = project_bank_receipt(
                    {**receipt_payload(), "status": status, "replayed": replayed}
                )
                self.assertEqual((result.status, result.replayed), (status, replayed))

    def test_copy_extra_fields_and_immutability(self) -> None:
        payload = {**receipt_payload(), "extra": "synthetic-private"}
        result = project_bank_receipt(payload)
        payload["amount_cents"] = 1
        self.assertEqual(result.amount_cents, 1000)
        self.assertNotIn("synthetic-private", result.model_dump_json())
        with self.assertRaises(ValidationError):
            result.amount_cents = 1

    def test_bad_root_and_fixed_error_display(self) -> None:
        self.error(None, "null_value")
        self.error([], "invalid_type")
        with self.assertRaises(InvariantInputError) as caught:
            project_bank_receipt({**receipt_payload(), "status": "synthetic-private"})
        self.assertNotIn("synthetic-private", repr(caught.exception))


if __name__ == "__main__":
    unittest.main()
