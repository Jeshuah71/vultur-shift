"""Independently reconstruct required postings from Bank transfer facts."""

from collections import Counter

from pydantic import ValidationError

from app.bank_invariant_facts import BankLedgerFact, BankObservationFacts
from app.invariant_checks import evaluated_check, unevaluable_check
from app.invariant_results import InvariantCheckResult


def evaluate_bank_posting_check(
    observation: BankObservationFacts,
) -> InvariantCheckResult:
    """Detect missing, duplicate, orphan and incorrect transfer postings."""

    check_id = "transaction_postings"

    try:
        facts = BankObservationFacts.model_validate(observation)
    except ValidationError:
        return unevaluable_check(check_id, "invalid_structure")

    account_ids = {account.id for account in facts.accounts}
    transfer_ids = {transfer.id for transfer in facts.transfers}

    # Build one index rather than rescan the complete ledger for every
    # transfer. Each ledger entry belongs to exactly one indexed group.
    by_transfer: dict[int, list[BankLedgerFact]] = {}
    for entry in facts.ledger:
        by_transfer.setdefault(entry.transfer_id, []).append(entry)

    violations = 0

    for transfer in facts.transfers:
        entries = by_transfer.get(transfer.id, [])

        # A Counter is a multiset: it records multiplicity as well as values.
        # A plain set could hide duplicate debit/credit postings.
        actual = Counter(
            (entry.account_id, entry.delta) for entry in entries
        )

        if transfer.status == "posted":
            expected = Counter((
                (transfer.source, -transfer.amount),
                (transfer.destination, transfer.amount),
            ))
        else:
            # Pending transfers reserve funds but must not yet post entries.
            expected = Counter()

        valid_parties = (
            transfer.source in account_ids
            and transfer.destination in account_ids
            and transfer.source != transfer.destination
        )

        if not valid_parties or actual != expected:
            violations += 1

    # Entries referencing no observed transfer cannot disappear from the
    # calculation. Count each orphan entry as an additional failed check.
    orphan_count = sum(
        len(entries)
        for transfer_id, entries in by_transfer.items()
        if transfer_id not in transfer_ids
    )
    violations += orphan_count

    return evaluated_check(
        check_id,
        checked_items=len(facts.transfers) + orphan_count,
        violations=violations,
    )


# Required postings come from transfer facts, not the target's checks flag:
# posted Alice->Bob 1000 requires Alice -1000 and Bob +1000, exactly once.
#
# A balanced ledger can still be wrong: duplicate debit/credit pairs sum to
# zero but fail this multiset comparison. Wrong accounts also fail.
#
# Empty transfers plus an empty ledger have no posting obligations.
# A posted transfer plus an empty ledger is a genuine violation.
#
# Model bounds cap this calculation at 1000 transfers and 2000 entries.
# Indexing and comparisons use O(transfers + ledger entries) work/storage.
# Results contain counts, not account identities or request keys.
