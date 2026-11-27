"""Business invariant declarations; no invariant evaluation or execution."""

from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from app.scenario_assertions import AssertionId
from app.scenario_configuration import ScenarioModel
from app.scenario_identities import EnvironmentEvaluation, EvaluationContext

MAX_INVARIANTS = 16
MAX_BANK_CHECKS = 6
MAX_TOTAL_CENTS = (1 << 63) - 1

BankCheck = Literal[
    "balance_conservation",
    "ledger_conservation",
    "account_ledger_agreement",
    "transaction_postings",
    "cache_agreement",
    "nonnegative_balances",
]

DEFAULT_BANK_CHECKS: tuple[BankCheck, ...] = (
    "account_ledger_agreement",
    "balance_conservation",
    "cache_agreement",
    "ledger_conservation",
    "nonnegative_balances",
    "transaction_postings",
)


class InvariantModel(ScenarioModel):
    """Shared identity and evaluation context for a business rule."""

    invariant_id: AssertionId
    evaluation: EvaluationContext = Field(
        default_factory=EnvironmentEvaluation,
    )

    # An invariant's cohort must agree with its referenced observations.
    # The enclosing scenario will validate those cross-references.


class BankConsistencyInvariant(InvariantModel):
    """Declare banking rules evaluated from one observation response."""

    kind: Literal["bank_consistency"] = "bank_consistency"
    observation_operation_id: AssertionId
    expected_total_cents: int = Field(ge=0, le=MAX_TOTAL_CENTS)
    checks: tuple[BankCheck, ...] = Field(
        default=DEFAULT_BANK_CHECKS,
        min_length=1,
        max_length=MAX_BANK_CHECKS,
    )

    @field_validator("checks", mode="before")
    @classmethod
    def normalize_checks(cls, value: object) -> tuple[object, ...]:
        if type(value) not in (list, tuple):
            raise ValueError("Bank checks must be a list or tuple")
        if not 1 <= len(value) <= MAX_BANK_CHECKS:
            raise ValueError("Bank check count is outside allowed limits")
        return tuple(value)

    @model_validator(mode="after")
    def canonicalize_checks(self) -> Self:
        if len(set(self.checks)) != len(self.checks):
            raise ValueError("Bank checks must not be repeated")

        # Check order has no business meaning. Canonical ordering keeps
        # declarations deterministic for persistence and replay.
        object.__setattr__(self, "checks", tuple(sorted(self.checks)))
        return self

    # F15 must independently inspect accounts, transfers and ledger entries.
    # It must not accept the target's own "consistent" Boolean as proof.
    # Missing or malformed observation data must not produce a passing result.


class IdempotencyInvariant(InvariantModel):
    """Declare that retrying an operation must not repeat its side effects."""

    kind: Literal["idempotency"] = "idempotency"

    first_operation_id: AssertionId
    before_retry_observation_id: AssertionId
    retry_operation_id: AssertionId
    after_retry_observation_id: AssertionId

    @model_validator(mode="after")
    def reject_repeated_references(self) -> Self:
        references = (
            self.first_operation_id,
            self.before_retry_observation_id,
            self.retry_operation_id,
            self.after_retry_observation_id,
        )
        if len(set(references)) != len(references):
            raise ValueError("Idempotency requires four distinct operations")
        return self

    # Idempotency means a retry does not apply the business action twice.
    # A matching HTTP status alone cannot establish that property.
    #
    # Scenario composition must require this order:
    # first request -> observation -> retry -> observation.
    # It must also verify matching request data and evaluation contexts.
    # F15 will compare receipts and business state, not execute requests.


InvariantDeclaration = Annotated[
    BankConsistencyInvariant | IdempotencyInvariant,
    Field(discriminator="kind"),
]

