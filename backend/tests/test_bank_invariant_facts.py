"""Immutable business projections, not target-reported correctness."""

import unittest

from pydantic import ValidationError

from app.bank_invariant_facts import (
    MAX_BANK_LEDGER_ENTRIES,
    MAX_BANK_TRANSFERS,
    BankAccountFact,
    BankLedgerFact,
    BankObservationFacts,
    BankTransferFact,
)


def fact_payload() -> dict:
    return {
        "fixture": "bank-v1",
        "accounts": (
            {
                "id": "bob",
                "balance_cents": 50000,
                "cached_balance_cents": 50000,
                "visible_balance_cents": 50000,
            },
            {
                "id": "alice",
                "balance_cents": 100000,
                "cached_balance_cents": 100000,
                "visible_balance_cents": 100000,
            },
        ),
        "transfers": (),
        "ledger": (),
    }


def transfer_fact(identifier: int = 1) -> dict:
    return {
        "id": identifier,
        "request_key": "test-key",
        "source": "alice",
        "destination": "bob",
        "amount": 1000,
        "status": "posted",
    }


def ledger_fact(identifier: int = 1) -> dict:
    return {
        "id": identifier,
        "transfer_id": 1,
        "account_id": "alice",
        "delta": -1000,
        "schema_version": 1,
    }


class BankInvariantFactTests(unittest.TestCase):
    def test_canonical_records_and_json_round_trip(self) -> None:
        payload = fact_payload()
        payload["transfers"] = (transfer_fact(2), transfer_fact(1))
        payload["ledger"] = (ledger_fact(2), ledger_fact(1))
        result = BankObservationFacts.model_validate(payload)
        self.assertEqual(tuple(a.id for a in result.accounts), ("alice", "bob"))
        self.assertEqual(tuple(t.id for t in result.transfers), (1, 2))
        self.assertEqual(tuple(e.id for e in result.ledger), (1, 2))
        self.assertEqual(
            BankObservationFacts.model_validate_json(result.model_dump_json()), result
        )

    def test_account_evidence_cannot_be_empty_or_incomplete(self) -> None:
        for accounts in (
            (),
            fact_payload()["accounts"][:1],
            fact_payload()["accounts"] + (fact_payload()["accounts"][0],),
        ):
            with self.assertRaises(ValidationError):
                BankObservationFacts.model_validate(
                    {**fact_payload(), "accounts": accounts}
                )
        self.assertEqual(BankObservationFacts.model_validate(fact_payload()).ledger, ())

    def test_duplicate_identifiers_rejected_in_every_collection(self) -> None:
        for field, records in (
            ("accounts", (fact_payload()["accounts"][0],) * 2),
            ("transfers", (transfer_fact(),) * 2),
            ("ledger", (ledger_fact(),) * 2),
        ):
            with self.assertRaises(ValidationError):
                BankObservationFacts.model_validate({**fact_payload(), field: records})

    def test_monetary_values_are_strict_and_negative_evidence_is_retained(self) -> None:
        account = fact_payload()["accounts"][0]
        self.assertEqual(
            BankAccountFact(**{**account, "balance_cents": -1}).balance_cents, -1
        )
        self.assertEqual(BankLedgerFact(**{**ledger_fact(), "delta": 0}).delta, 0)
        for value in (True, "1000", 1000.0, None, 1 << 63):
            for model, payload, field in (
                (BankAccountFact, account, "balance_cents"),
                (BankTransferFact, transfer_fact(), "amount"),
                (BankLedgerFact, ledger_fact(), "delta"),
            ):
                with self.assertRaises(ValidationError):
                    model.model_validate({**payload, field: value})

    def test_transfer_schema_and_bounded_amounts(self) -> None:
        for update in (
            {"amount": 0},
            {"amount": 100001},
            {"status": "unknown"},
            {"id": True},
            {"request_key": "a b"},
            {"amount_cents": 1000},
        ):
            with self.subTest(update=update), self.assertRaises(ValidationError):
                BankTransferFact.model_validate({**transfer_fact(), **update})
        self.assertNotIn("test-key", repr(BankTransferFact(**transfer_fact())))

    def test_collection_bounds(self) -> None:
        for field, limit, builder in (
            ("transfers", MAX_BANK_TRANSFERS, transfer_fact),
            ("ledger", MAX_BANK_LEDGER_ENTRIES, ledger_fact),
        ):
            records = tuple(builder(i + 1) for i in range(limit))
            result = BankObservationFacts.model_validate(
                {**fact_payload(), field: records}
            )
            self.assertEqual(len(getattr(result, field)), limit)
            with self.assertRaises(ValidationError):
                BankObservationFacts.model_validate(
                    {**fact_payload(), field: records + (builder(limit + 1),)}
                )

    def test_unknown_references_retained_but_calculated_fields_not_accepted(
        self,
    ) -> None:
        unknown = {**ledger_fact(), "account_id": "unknown", "transfer_id": 999}
        result = BankObservationFacts.model_validate(
            {**fact_payload(), "ledger": (unknown,)}
        )
        self.assertEqual(result.ledger[0].account_id, "unknown")
        for field in ("consistent", "checks", "opening_balances"):
            with self.assertRaises(ValidationError):
                BankObservationFacts.model_validate({**fact_payload(), field: True})
        with self.assertRaises(ValidationError):
            BankAccountFact.model_validate(
                {**fact_payload()["accounts"][0], "ledger_balance_cents": 50000}
            )

    def test_nested_bypass_aliasing_and_immutability(self) -> None:
        payload = fact_payload()
        result = BankObservationFacts.model_validate(payload)
        payload["accounts"][0]["balance_cents"] = 0
        self.assertEqual(result.accounts[1].balance_cents, 50000)
        with self.assertRaises(ValidationError):
            result.accounts[0].balance_cents = 0
        invalid = result.accounts[0].model_copy(update={"balance_cents": True})
        with self.assertRaises(ValidationError):
            BankObservationFacts.model_validate(
                {**result.model_dump(), "accounts": (invalid, result.accounts[1])}
            )


if __name__ == "__main__":
    unittest.main()
