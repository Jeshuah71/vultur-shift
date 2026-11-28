"""Project raw Bank observations into independent immutable business facts."""

from pydantic import ValidationError

from app.bank_invariant_facts import (
    MAX_BANK_ACCOUNTS,
    MAX_BANK_LEDGER_ENTRIES,
    MAX_BANK_TRANSFERS,
    BankAccountFact,
    BankLedgerFact,
    BankObservationFacts,
    BankTransferFact,
)
from app.invariant_primitives import (
    InvariantInputError,
    require_collection,
    require_field,
    require_integer,
)
from app.scenario_configuration import ScenarioModel

MAX_FACT_TEXT_LENGTH = 64

# These are fixed schema definitions, not user-supplied expressions.
# Only fields actually exposed by the Bank observation are selected.
_FACT_SPECS = (
    (
        "accounts",
        BankAccountFact,
        ("id",),
        ("balance_cents", "cached_balance_cents", "visible_balance_cents"),
        MAX_BANK_ACCOUNTS,
        MAX_BANK_ACCOUNTS,
    ),
    (
        "transfers",
        BankTransferFact,
        ("request_key", "source", "destination", "status"),
        ("id", "amount"),
        0,
        MAX_BANK_TRANSFERS,
    ),
    (
        "ledger",
        BankLedgerFact,
        ("account_id",),
        ("id", "transfer_id", "delta", "schema_version"),
        0,
        MAX_BANK_LEDGER_ENTRIES,
    ),
)


def _read_text(record: object, name: str) -> str:
    """Read bounded text without coercion or input-bearing errors."""

    value = require_field(record, name)
    if value is None:
        raise InvariantInputError("null_value")
    if type(value) is not str:
        raise InvariantInputError("invalid_type")
    if len(value) > MAX_FACT_TEXT_LENGTH:
        raise InvariantInputError("resource_limit")
    return value


def _project_record(
    record: object,
    model: type[ScenarioModel],
    text_fields: tuple[str, ...],
    integer_fields: tuple[str, ...],
) -> ScenarioModel:
    """Copy only selected immutable scalar fields into a strict fact model."""

    selected: dict[str, object] = {}

    for name in text_fields:
        selected[name] = _read_text(record, name)
    for name in integer_fields:
        selected[name] = require_integer(require_field(record, name))

    return model.model_validate(selected)


def project_bank_observation(document: object) -> BankObservationFacts:
    """Validate bounded decoded JSON without trusting reported consistency."""

    projected: dict[str, object] = {
        "fixture": _read_text(document, "fixture"),
    }

    try:
        for (
            collection_name,
            model,
            text_fields,
            integer_fields,
            minimum,
            maximum,
        ) in _FACT_SPECS:
            records = require_collection(
                require_field(document, collection_name),
                min_items=minimum,
                max_items=maximum,
            )
            projected[collection_name] = tuple(
                _project_record(
                    record,
                    model,
                    text_fields,
                    integer_fields,
                )
                for record in records
            )

        return BankObservationFacts.model_validate(projected)

    except ValidationError:
        # Pydantic errors can contain rejected values. Convert structural
        # failures to a fixed code rather than returning those details.
        raise InvariantInputError("invalid_structure") from None


# Missing fields, nulls, invalid numeric types and resource errors retain
# their specific InvariantInputError codes from the shared primitives.
#
# Unknown extra response fields are ignored rather than copied. In particular,
# checks, consistent and ledger_balance_cents are never correctness evidence.
#
# Every retained value is validated and copied into frozen fact models.
# Later mutations of the original JSON cannot change these business facts.
#
# Inputs are bounded decoded documents from F14, not arbitrary recursive data.
# This function performs no HTTP, arithmetic checks or banking operations.
# Its output stays internal; public invariant results contain bounded counts.
