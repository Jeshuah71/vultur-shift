"""Independent retry-effect checks using receipts and observed Bank facts."""

from pydantic import ValidationError

from app.bank_invariant_facts import BankObservationFacts
from app.bank_receipt_facts import BankReceiptFact
from app.invariant_checks import (
    check_integer_equal,
    evaluated_check,
    unevaluable_check,
)
from app.invariant_results import InvariantCheckResult, InvariantCode

IDEMPOTENCY_CHECK_IDS = (
    "same_transfer_identity",
    "same_request_details",
    "unchanged_accounts",
    "unchanged_transfers",
    "unchanged_ledger",
)


def _unavailable_results(
    code: InvariantCode,
) -> dict[str, InvariantCheckResult]:
    return {
        check_id: unevaluable_check(check_id, code)
        for check_id in IDEMPOTENCY_CHECK_IDS
    }


def _receipt_details(
    receipt: BankReceiptFact,
) -> tuple[str, str, int, str]:
    return (
        receipt.source,
        receipt.destination,
        receipt.amount_cents,
        receipt.idempotency_key,
    )


def _receipt_supported(
    receipt: BankReceiptFact,
    observation: BankObservationFacts,
) -> bool:
    """Require a corresponding observed transfer, not just a claimed ID."""

    transfer = next(
        (
            candidate
            for candidate in observation.transfers
            if candidate.id == receipt.id
        ),
        None,
    )
    if transfer is None:
        return False

    details = (
        transfer.source,
        transfer.destination,
        transfer.amount,
        transfer.request_key,
    )
    if details != _receipt_details(receipt):
        return False

    # A pending receipt may be observed after settlement. A posted receipt
    # cannot legitimately correspond to an observed pending transfer.
    return (
        receipt.status == transfer.status
        or (
            receipt.status == "pending"
            and transfer.status == "posted"
        )
    )


def evaluate_bank_idempotency_checks(
    *,
    first_receipt: BankReceiptFact | None,
    retry_receipt: BankReceiptFact | None,
    before: BankObservationFacts | None,
    after: BankObservationFacts | None,
) -> dict[str, InvariantCheckResult]:
    """Compare evidence around one retry, without performing that retry."""

    if any(value is None for value in (
        first_receipt, retry_receipt, before, after
    )):
        return _unavailable_results("missing_observation")

    try:
        first = BankReceiptFact.model_validate(first_receipt)
        retry = BankReceiptFact.model_validate(retry_receipt)
        prior = BankObservationFacts.model_validate(before)
        current = BankObservationFacts.model_validate(after)
    except ValidationError:
        return _unavailable_results("invalid_structure")

    if {account.id for account in prior.accounts} != {
        account.id for account in current.accounts
    }:
        return _unavailable_results("context_mismatch")

    if (
        not _receipt_supported(first, prior)
        or not _receipt_supported(retry, current)
    ):
        return _unavailable_results("insufficient_evidence")

    results = {
        "same_transfer_identity": check_integer_equal(
            "same_transfer_identity",
            retry.id,
            first.id,
        ),
    }

    # All facts were revalidated and canonically ordered. Structural equality
    # is safe here: numeric fields cannot contain Boolean impostors.
    comparisons = (
        ("same_request_details", _receipt_details(first) == _receipt_details(retry)),
        ("unchanged_accounts", prior.accounts == current.accounts),
        ("unchanged_transfers", prior.transfers == current.transfers),
        ("unchanged_ledger", prior.ledger == current.ledger),
    )
    for check_id, matches in comparisons:
        results[check_id] = evaluated_check(
            check_id,
            checked_items=1,
            violations=int(not matches),
        )

    return results


# Replayed=True is deliberately not accepted as proof. A target could claim
# replay while still creating a second transfer or posting extra ledger rows.
#
# Pending duplicate transfers are detected by unchanged_transfers even when
# accounts and ledger have not changed yet. Reservations derive from those
# pending transfer facts in the actual sandbox implementation.
#
# These checks cover changes in observed business facts around the retry,
# not every possible internal side effect or all earlier transaction history.
#
# The enclosing F15 service must bind receipts/observations to declared
# operations, request data, target and evaluation context. These helpers
# cannot establish chronology or provenance from business facts alone.
