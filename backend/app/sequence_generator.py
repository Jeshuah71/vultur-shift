"""Bounded monotomic transition planning without configuration execution."""

from dataclasses import dataclass
from itertools import permutations
from math import factorial
from types import MappingProxyType
from typing import Literal

from app.graph_models import StateGraph, StateTransition
from app.sequence_models import CandidateSequence
from app.state_generator import (
    MAX_CASES,
    MAX_FLAGS,
    BooleanStateSpace,
    ConfigurationState,
)
from app.state_graph import build_state_graph

MAX_SEQUENCE_LENGTH = MAX_FLAGS
MAX_CANDIDATE_ORDERS = 1024


@dataclass(frozen=True, slots=True)
class SequenceGenerationResult:
    sequences: tuple[CandidateSequence, ...]
    candidate_order_count: int
    blocked_order_count: int

    @property
    def sequence_count(self) -> int:
        return len(self.sequences)

    @property
    def status(
        self,
    ) -> Literal["generated", "unchanged", "no_monotonic_path"]:
        if not self.sequences:
            return "no_monotonic_path"
        if self.sequences[0].transition_count == 0:
            return "unchanged"
        return "generated"


def _validate_graph(graph: StateGraph) -> StateGraph:
    """Accept canonical F06 builder outputs, including retained-state subsets."""

    if type(graph) is not StateGraph:
        raise ValueError("A StateGraph is required")

    plan = BooleanStateSpace(graph.flag_ids)

    # F06 freezes its dictionaries. Bound collection sizes before rebuilding.
    if (
        type(graph.nodes) is not MappingProxyType
        or type(graph.adjacency) is not MappingProxyType
        or len(graph.nodes) > MAX_CASES
        or len(graph.adjacency) != len(graph.nodes)
    ):
        raise ValueError("A bounded immutable F06 graph is required")

    for state_id, state in graph.nodes.items():
        if type(state) is not ConfigurationState:
            raise ValueError("Invalid graph state")

        if (
            type(state.assignments) is not tuple
            or len(state.assignments) != len(plan.flag_ids)
        ):
            raise ValueError("Invalid graph assignments")

        for assignment in state.assignments:
            if (
                type(assignment) is not tuple
                or len(assignment) != 2
                or type(assignment[0]) is not int
                or type(assignment[1]) is not bool
            ):
                raise ValueError("Graph assignments must be canonical Booleans")

        if state.state_id != state_id:
            raise ValueError("Graph state identifier does not match assignments")

    for outgoing in graph.adjacency.values():
        if type(outgoing) is not tuple or len(outgoing) > len(plan.flag_ids):
            raise ValueError("Invalid graph adjacency")

        for edge in outgoing:
            if (
                type(edge) is not StateTransition
                or type(edge.flag_id) is not int
                or type(edge.previous_value) is not bool
                or type(edge.new_value) is not bool
                or edge.status != "possible"
            ):
                raise ValueError("Invalid graph transition")

    # Reconstruct from validated F05/F06 contracts rather than trusting
    # manually constructed dataclasses, which do not validate annotations.
    canonical = build_state_graph(
        plan,
        included_state_ids=frozenset(graph.nodes),
    )
    if graph != canonical:
        raise ValueError("Graph does not match its canonical F06 representation")

    return canonical


def generate_transition_sequences(
    graph: StateGraph,
    initial_state_id: str,
    target_state_id: str,
    *,
    max_sequence_length: int = MAX_SEQUENCE_LENGTH,
    max_candidate_orders: int = MAX_CANDIDATE_ORDERS,
) -> SequenceGenerationResult:
    """Generate every permitted monotonic order within the requested budgets."""

    for budget, minimum, ceiling in (
        (max_sequence_length, 0, MAX_SEQUENCE_LENGTH),
        (max_candidate_orders, 1, MAX_CANDIDATE_ORDERS),
    ):
        if type(budget) is not int or not minimum <= budget <= ceiling:
            raise ValueError("Sequence budget is outside the allowed limits")

    if type(initial_state_id) is not str or type(target_state_id) is not str:
        raise ValueError("State identifiers must be strings")

    validated = _validate_graph(graph)

    if (
        initial_state_id not in validated.nodes
        or target_state_id not in validated.nodes
    ):
        raise ValueError("Initial and target states must exist in the graph")

    initial = validated.nodes[initial_state_id]
    target = validated.nodes[target_state_id]

    # Canonical F05 ordering makes this tuple independent of caller order.
    changed_flags = tuple(
        initial_flag
        for (initial_flag, initial_value), (_, target_value) in zip(
            initial.assignments,
            target.assignments,
            strict=True,
        )
        if initial_value != target_value
    )

    if len(changed_flags) > max_sequence_length:
        raise ValueError("Required changes exceed the sequence-length budget")

    # Permutations are all possible orders of the differing flags.
    # k! grows rapidly: 6! = 720, but 7! = 5040.
    # Reject combinatorial explosion before creating or visiting any orders.
    candidate_count = factorial(len(changed_flags))
    if candidate_count > max_candidate_orders:
        raise ValueError("Candidate orders exceed the sequence-count budget")

    # Hash maps locate an existing outgoing edge by its changed flag.
    outgoing_by_flag = {
        state_id: {edge.flag_id: edge for edge in outgoing}
        for state_id, outgoing in validated.adjacency.items()
    }

    sequences: list[CandidateSequence] = []
    blocked_count = 0

    # permutations is lazy: it yields one order at a time.
    # Input flags are sorted, so enumeration and output are deterministic.
    # Path traversal costs O(k! * k); storing results costs O(S * k),
    # where S is the number of successful candidate sequences.
    for order in permutations(changed_flags):
        current_id = initial_state_id
        transitions: list[StateTransition] = []

        for flag_id in order:
            edge = outgoing_by_flag[current_id].get(flag_id)
            if edge is None:
                # An excluded intermediate node blocks this activation order.
                blocked_count += 1
                break

            transitions.append(edge)
            current_id = edge.target_id
        else:
            # The loop's else runs only when no missing edge caused a break.
            if current_id != target_state_id:
                raise RuntimeError("Generated path did not reach its target")

            sequences.append(CandidateSequence(
                initial_state_id=initial_state_id,
                transitions=tuple(transitions),
            ))

    # For identical endpoints, permutations(()) yields one empty order:
    # one valid zero-transition plan, rather than an unreachable result.
    return SequenceGenerationResult(
        sequences=tuple(sequences),
        candidate_order_count=candidate_count,
        blocked_order_count=blocked_count,
    )

