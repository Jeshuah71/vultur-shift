"""Validate Bank transfer receipts without trusting replay claims."""

from typing import Literal

from pydantic import Field, ValidationError

from app.bank_invariant_facts import RecordId
from app.invariant_primitives import (
    InvariantInputError,
    require_field,
    require_integer,
)
from app.scenario_assertions import AssertionId, ObjectKey
from app.scenario_configuration import ScenarioModel

MAX_RECEIPT_TEXT_LENGTH = 64


class BankReceiptFact(ScenarioModel):
    """Selected receipt fields from the actual Bank transaction response."""

    id: RecordId
    idempotency_key: AssertionId = Field(repr=False)
    source: ObjectKey
    destination: ObjectKey
    amount_cents: int = Field(ge=1, le=100000)
    status: Literal["pending", "posted"]
    replayed: bool

    # Receipt names differ from observation transfer rows:
    # idempotency_key -> request_key
    # amount_cents    -> amount
    #
    # A replayed=True claim is not proof of idempotency. The later check
    # must compare receipt identities and observed persistent effects.


def project_bank_receipt(document: object) -> BankReceiptFact:
    """Copy strict scalar receipt fields with fixed input-error codes."""

    selected: dict[str, object] = {}

    for name in ("idempotency_key", "source", "destination", "status"):
        value = require_field(document, name)
        if value is None:
            raise InvariantInputError("null_value")
        if type(value) is not str:
            raise InvariantInputError("invalid_type")
        if len(value) > MAX_RECEIPT_TEXT_LENGTH:
            raise InvariantInputError("resource_limit")
        selected[name] = value

    for name in ("id", "amount_cents"):
        selected[name] = require_integer(require_field(document, name))

    replayed = require_field(document, "replayed")
    if replayed is None:
        raise InvariantInputError("null_value")
    if type(replayed) is not bool:
        raise InvariantInputError("invalid_type")
    selected["replayed"] = replayed

    try:
        return BankReceiptFact.model_validate(selected)
    except ValidationError:
        raise InvariantInputError("invalid_structure") from None


# These are immutable internal facts, not public diagnostic results.
# Unknown extra response fields are not copied.
#
# Idempotency means repeating a request does not repeat its business effect.
# Matching HTTP statuses or replay markers alone cannot establish that.
#
# Pending receipts are valid: idempotent retries must also avoid creating
# duplicate pending transfers or reserving the same funds twice.
# This module performs no requests, retries, settlement or invariant checks.
