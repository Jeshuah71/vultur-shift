"""Independent pairwise coverage verification; no external services"""
from dataclasses import dataclass

from app.state_generator import BooleanStateSpace

PairInteraction = tuple[tuple[int, bool], tuple[int, bool]]

@dataclass(frozen=True, slots=True)
class PairwiseCoverage:
    """Evidence calculated from actual feasible and selected configurations."""

    exhaustive_state_count: int
    feasible_state_count: int
    selected_state_count: int
    required_pairs: frozenset[PairInteraction]
    covered_pairs: frozenset[PairInteraction]

    @property
    def total_required_pairs(self) -> int:
        return len(self.required_pairs)

    @property
    def total_covered_pairs(self) -> int:
        return len(self.covered_pairs)

    @property
    def uncovered_pairs(self) -> tuple[PairInteraction, ...]:
        # Set difference finds required interactions absent from selected states.
        # Sorting gives callers a reproducible reporting order.
        return tuple(sorted(self.required_pairs - self.covered_pairs))

    @property
    def coverage_percentage(self) -> float | None:
        if not self.required_pairs:
            return None
        return 100.0 * len(self.covered_pairs) / len(self.required_pairs)

    @property
    def reduction_percentage(self) -> float:
        """Reduction compared with the full F05 Boolean state space."""
        return (
            100.0
            * (self.exhaustive_state_count - self.selected_state_count)
            / self.exhaustive_state_count
        )

    @property
    def feasible_reduction_percentage(self) -> float | None:
        """Separate filtering effects from reduction of feasible candidates."""
        if not self.feasible_state_count:
            return None
        return (
            100.0
            * (self.feasible_state_count - self.selected_state_count)
            / self.feasible_state_count
        )


def verify_pairwise_coverage(
    space: BooleanStateSpace,
    selected_state_ids: frozenset[str],
    *,
    included_state_ids: frozenset[str] | None = None,
) -> PairwiseCoverage:
    """Independently inspect every feasible state and selected interaction."""

    if type(space) is not BooleanStateSpace:
        raise ValueError("A BooleanStateSpace is required")

    plan = BooleanStateSpace(space.flag_ids, max_cases=space.max_cases)

    identifier_sets = (
        (selected_state_ids,)
        if included_state_ids is None
        else (selected_state_ids, included_state_ids)
    )
    for identifiers in identifier_sets:
        if (
            type(identifiers) is not frozenset
            or len(identifiers) > plan.state_count
            or any(type(identifier) is not str for identifier in identifiers)
        ):
            raise ValueError("State IDs must be bounded frozensets of strings")

    if included_state_ids is not None:
        if not selected_state_ids <= included_state_ids:
            raise ValueError("Selected states must belong to the feasible set")

    required: set[PairInteraction] = set()
    covered: set[PairInteraction] = set()
    seen_ids: set[str] = set()
    feasible_count = 0

    # This verifier deliberately uses indexed loops, not the combinations()
    # helper that the greedy selector will use.
    # For N candidates and n flags, verification takes O(N * n squared) time.
    for state in plan:
        state_id = state.state_id
        if state_id in seen_ids:
            raise ValueError("Duplicate state identifier")
        seen_ids.add(state_id)

        if included_state_ids is not None and state_id not in included_state_ids:
            continue

        feasible_count += 1
        selected = state_id in selected_state_ids
        assignments = state.assignments

        for left in range(len(assignments)):
            for right in range(left + 1, len(assignments)):
                interaction = (assignments[left], assignments[right])
                required.add(interaction)
                if selected:
                    covered.add(interaction)

    if included_state_ids is not None and not included_state_ids <= seen_ids:
        raise ValueError("An included state identifier was not found")
    if not selected_state_ids <= seen_ids:
        raise ValueError("A selected state identifier was not found")

    return PairwiseCoverage(
        exhaustive_state_count=plan.state_count,
        feasible_state_count=feasible_count,
        selected_state_count=len(selected_state_ids),
        required_pairs=frozenset(required),
        covered_pairs=frozenset(covered),
    )