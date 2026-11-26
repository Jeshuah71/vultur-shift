"""Deterministic greedy pairwise selection with independent verification"""

from dataclasses import dataclass, field
from itertools import combinations
from typing import Literal

from app.pairwise_coverage import (
    PairInteraction,
    PairwiseCoverage,
    verify_pairwise_coverage,
)
from app.state_generator import MAX_CASES, BooleanStateSpace, ConfigurationState


@dataclass(frozen=True, slots=True)
class PairwiseResult:
    selected_states: tuple[ConfigurationState, ...]
    coverage: PairwiseCoverage

    algorithm: Literal["deterministic_greedy_set_cover"] = field(
        default="deterministic_greedy_set_cover",
        init=False,
    )
    optimality: Literal["not_proven"] = field(
        default="not_proven",
        init=False,
    )


def generate_pairwise_suite(
    space: BooleanStateSpace,
    *,
    included_state_ids: frozenset[str] | None = None,
    max_selected_states: int = MAX_CASES,
) -> PairwiseResult:
    """Cover every feasible two-flag interaction without executing states."""

    if type(space) is not BooleanStateSpace:
        raise ValueError("A BooleanStateSpace is required")

    plan = BooleanStateSpace(space.flag_ids, max_cases=space.max_cases)

    if (
        type(max_selected_states) is not int
        or not 0 <= max_selected_states <= MAX_CASES
    ):
        raise ValueError("Selected-state budget is outside the allowed limits")

    # Independently establish the feasible universe and validate retained IDs.
    baseline = verify_pairwise_coverage(
        plan,
        frozenset(),
        included_state_ids=included_state_ids,
    )

    if baseline.feasible_state_count and max_selected_states == 0:
        raise ValueError("Selected-state budget cannot cover feasible states")

    candidates = tuple(
        state
        for state in plan
        if included_state_ids is None or state.state_id in included_state_ids
    )

    # Fewer than two flags have no pair interactions. Preserve all feasible
    # configurations rather than returning a misleading empty test suite.
    if len(plan.flag_ids) < 2:
        if len(candidates) > max_selected_states:
            raise ValueError("Selected-state budget cannot cover feasible states")
        selected = candidates
    else:
        # combinations chooses each unordered pair of distinct flag positions.
        # Each candidate covers one value interaction for every flag pair.
        pair_sets: tuple[frozenset[PairInteraction], ...] = tuple(
            frozenset(combinations(state.assignments, 2))
            for state in candidates
        )

        uncovered = set(baseline.required_pairs)
        remaining = list(range(len(candidates)))
        selected_indices: list[int] = []

        # Set cover: choose configurations whose interaction sets cover the
        # required universe. Greedy chooses the largest immediate gain.
        # For M candidates, P pairs per state and K selections, scoring costs
        # O(K * M * P); cached candidate interactions use O(M * P) space.
        while uncovered:
            if len(selected_indices) >= max_selected_states:
                raise ValueError("Selected-state budget cannot complete coverage")

            best_index: int | None = None
            best_gain = 0

            for index in remaining:
                # Intersection means interactions this candidate would newly cover.
                gain = len(pair_sets[index] & uncovered)

                # Strict > preserves the earliest F05 candidate on equal gains.
                # F05's canonical ordering therefore provides deterministic ties.
                if gain > best_gain:
                    best_index = index
                    best_gain = gain

            if best_index is None:
                raise RuntimeError("No candidate covers the remaining interactions")

            selected_indices.append(best_index)

            # Difference removes interactions now covered. Removing the candidate
            # prevents duplicate selections.
            uncovered.difference_update(pair_sets[best_index])
            remaining.remove(best_index)

        selected = tuple(candidates[index] for index in selected_indices)

    selected_ids = frozenset(state.state_id for state in selected)
    if len(selected_ids) != len(selected):
        raise RuntimeError("Duplicate selected states")

    # Recompute coverage from actual selected states using indexed loops.
    # Never report success solely from the greedy cache's bookkeeping.
    coverage = verify_pairwise_coverage(
        plan,
        selected_ids,
        included_state_ids=included_state_ids,
    )
    if coverage.uncovered_pairs:
        raise RuntimeError("Independent pairwise verification failed")

    return PairwiseResult(
        selected_states=selected,
        coverage=coverage,
    )