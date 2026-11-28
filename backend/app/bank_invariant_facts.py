"""Immutable Bank-specific facts used by independent invariant checks."""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from app.scenario_assertions import AssertionId, ExpectedInteger, ObjectKey
from app.scenario_configuration import ScenarioModel
from app.state_generator import MAX_FLAG_ID

MAX_BANK_ACCOUNTS = 2
MAX_BANK_TRANSFERS = 1000
MAX_BANK_LEDGER_ENTRIES = 2000

RecordId = Annotated[int, Field(gt=0, le=MAX_FLAG_ID)]


class BankAccountFact(ScenarioModel):
    """Stored balances, excluding target-calculated ledger reconciliation."""

    id: ObjectKey
    balance_cents: ExpectedInteger
    cached_balance_cents: ExpectedInteger
    visible_balance_cents: ExpectedInteger

    # Negative balances remain representable: the nonnegative-balance
    # invariant must detect them rather than hide them during projection.
    # ledger_balance_cents is deliberately absent because the target
    # calculates it using the same application logic we must verify.


class BankTransferFact(ScenarioModel):
    """Transfer facts as exposed by the observation's transfers collection."""

    id: RecordId
    request_key: AssertionId = Field(repr=False)
    source: ObjectKey
    destination: ObjectKey
    amount: int = Field(ge=1, le=100000)
    status: Literal["pending", "posted"]

    # The actual observation uses "amount" in integer cents and
    # "request_key". Transfer receipts use different field names:
    # "amount_cents" and "idempotency_key".
    # Projection must respect the real schemas, not guess equivalent names.


class BankLedgerFact(ScenarioModel):
    """One recorded posting, without assuming it is a correct posting."""

    id: RecordId
    transfer_id: RecordId
    account_id: ObjectKey
    delta: ExpectedInteger
    schema_version: int = Field(ge=1, le=2)

    # A zero or incorrectly signed delta is still factual evidence.
    # Posting completeness checks will compare it with transfer facts.


class BankObservationFacts(ScenarioModel):
    """A validated immutable projection of the current bank-v1 observation."""

    fixture: Literal["bank-v1"]

    # The implemented bank-v1 fixture has exactly two accounts.
    # Empty/missing accounts cannot establish balance conservation.
    accounts: tuple[BankAccountFact, ...] = Field(
        min_length=MAX_BANK_ACCOUNTS,
        max_length=MAX_BANK_ACCOUNTS,
        repr=False,
    )
    transfers: tuple[BankTransferFact, ...] = Field(
        max_length=MAX_BANK_TRANSFERS,
        repr=False,
    )
    ledger: tuple[BankLedgerFact, ...] = Field(
        max_length=MAX_BANK_LEDGER_ENTRIES,
        repr=False,
    )

    @model_validator(mode="after")
    def canonicalize_records(self) -> Self:
        for field_name in ("accounts", "transfers", "ledger"):
            records = getattr(self, field_name)
            identifiers = tuple(record.id for record in records)

            if len(set(identifiers)) != len(identifiers):
                raise ValueError("Observation record identifiers must be unique")

            # Record order is not business meaning. Sorting stabilizes
            # reconciliation and before/after comparisons.
            ordered = tuple(sorted(records, key=lambda record: record.id))
            object.__setattr__(self, field_name, ordered)

        return self

    # Empty transfers and ledger are legitimate immediately after reset.
    # Unknown account/transfer references are retained for business checks;
    # they must not silently disappear during projection.
    #
    # These models contain only selected facts. A separate projection
    # function will validate raw collections and copy the required fields.
    # Direct raw observations include additional fields and are not inputs
    # to these strict models without that explicit projection.
    #
    # Opening balances are not exposed by /observe. Reconciliation must
    # use baseline account balances and independently calculated ledger
    # differences, not trust reported ledger_balance_cents or consistent.