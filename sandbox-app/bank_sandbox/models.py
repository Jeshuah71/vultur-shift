"""Strict local HTTP contracts. All amounts are fictional integer cents."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

FlagName = Literal[
    "transaction_engine_v2",
    "ledger_schema_v2",
    "fraud_detection",
    "instant_transfers",
    "idempotency_guard",
    "balance_cache",
]
FLAG_NAMES: tuple[str, ...] = (
    "transaction_engine_v2",
    "ledger_schema_v2",
    "fraud_detection",
    "instant_transfers",
    "idempotency_guard",
    "balance_cache",
)


class StrictModel(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
    )


class FlagChange(StrictModel):
    name: FlagName
    enabled: bool


class Transfer(StrictModel):
    source: Literal["alice", "bob"]
    destination: Literal["alice", "bob"]
    amount_cents: int = Field(ge=1, le=100_000)
    idempotency_key: str = Field(
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
    )

    @model_validator(mode="after")
    def different_accounts(self) -> "Transfer":
        if self.source == self.destination:
            raise ValueError("Accounts must differ")
        return self
