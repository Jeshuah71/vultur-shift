"""Independent Bank conservation and baseline-relative reconciliation."""

from pydantic import ValidationError

from app.bank_invariant_facts import BankObservationFacts
from app.invariant_checks import (
    check_nonnegative,
    check_sum_equal,
    evaluated_check,
    unevaluable_check,
)
from app.invariant_primitives import InvariantInputError, bounded_sum
from app.invariant_results import InvariantCheckResult

BALANCE_CHECK_IDS = (
    "account_ledger_agreement",
    "balance_conservation",
    "cache_agreement",
    "ledger_conservation",
    "nonnegative_balances",
)


def _reconcile_accounts(
    current: BankObservationFacts,
    baseline: BankObservationFacts | None,
) -> InvariantCheckResult:
    """Derive expected balances from baseline balances and new postings."""

    check_id = "account_ledger_agreement"
    if baseline is None:
        return unevaluable_check(check_id, "missing_observation")

    try:
        before = BankObservationFacts.model_validate(baseline)
    except ValidationError:
        return unevaluable_check(check_id, "invalid_structure")

    before_accounts = {account.id: account for account in before.accounts}
    account_ids = {account.id for account in current.accounts}
    if set(before_accounts) != account_ids:
        return unevaluable_check(check_id, "context_mismatch")

    for observation in (before, current):
        if any(entry.account_id not in account_ids for entry in observation.ledger):
            return unevaluable_check(check_id, "invalid_structure")

    before_entries = {entry.id: entry for entry in before.ledger}
    current_entries = {entry.id: entry for entry in current.ledger}

    # Ledger history is append-only between resets. A missing or changed
    # baseline entry makes these observations unsuitable for this calculation.
    # Do not silently treat a reset or replaced history as an ordinary delta.
    for identifier, entry in before_entries.items():
        if current_entries.get(identifier) != entry:
            return unevaluable_check(check_id, "insufficient_evidence")

    # Index once: grouping new deltas takes O(ledger entries + accounts).
    deltas: dict[str, list[int]] = {
        account_id: [] for account_id in account_ids
    }
    for entry in current.ledger:
        if entry.id not in before_entries:
            deltas[entry.account_id].append(entry.delta)

    violations = 0
    try:
        for account in current.accounts:
            expected_balance = bounded_sum((
                before_accounts[account.id].balance_cents,
                *deltas[account.id],
            ))
            if account.balance_cents != expected_balance:
                violations += 1
    except InvariantInputError as error:
        return unevaluable_check(check_id, error.code)

    return evaluated_check(
        check_id,
        checked_items=len(current.accounts),
        violations=violations,
    )


def evaluate_bank_balance_checks(
    current: BankObservationFacts,
    *,
    expected_total_cents: object,
    baseline: BankObservationFacts | None = None,
) -> dict[str, InvariantCheckResult]:
    """Calculate independent checks from validated facts, not target verdicts."""

    try:
        facts = BankObservationFacts.model_validate(current)
    except ValidationError:
        return {
            check_id: unevaluable_check(check_id, "invalid_structure")
            for check_id in BALANCE_CHECK_IDS
        }

    # Facts were revalidated, so these are exact integers rather than
    # Boolean values that Python might otherwise compare equal to integers.
    cache_violations = 0
    for account in facts.accounts:
        cache_violations += int(
            account.cached_balance_cents != account.balance_cents
        )
        cache_violations += int(
            account.visible_balance_cents != account.balance_cents
        )

    return {
        "account_ledger_agreement": _reconcile_accounts(facts, baseline),
        "balance_conservation": check_sum_equal(
            "balance_conservation",
            tuple(account.balance_cents for account in facts.accounts),
            expected_total_cents,
        ),
        "cache_agreement": evaluated_check(
            "cache_agreement",
            checked_items=2 * len(facts.accounts),
            violations=cache_violations,
        ),
        "ledger_conservation": check_sum_equal(
            "ledger_conservation",
            tuple(entry.delta for entry in facts.ledger),
            0,
        ),
        "nonnegative_balances": check_nonnegative(
            "nonnegative_balances",
            tuple(account.balance_cents for account in facts.accounts),
        ),
    }


# Reconciliation asks:
# current balance == baseline balance + independently summed new ledger deltas?
#
# The defective Bank history updates Alice's balance but omits her debit.
# Her actual balance therefore disagrees with the ledger-derived expectation.
# Total account balances can still remain conserved: one check is insufficient.
#
# An empty ledger can conserve zero while a posted transfer has no postings.
# Posting completeness is a separate check implemented next.
#
# A usable baseline is required only for reconciliation. Other current-state
# checks can still produce independent evidence when a baseline is unavailable.
# No target-reported consistent/checks/ledger_balance_cents field is used.