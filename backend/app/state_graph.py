"""Bounded Boolean graph construction without execution or external services."""

import re
from types import MappingProxyType

from app.graph_models import StateGraph, StateTransition
from app.state_generator import (
    MAX_CASES,
    MAX_FLAGS,
    BooleanStateSpace,
    ConfigurationState,
)

MAX_EDGES = MAX_CASES * MAX_FLAGS


def build_state_graph(
    space: BooleanStateSpace,
    *,
    included_state_ids: frozenset[str] | None = None,
    max_nodes: int = MAX_CASES,
    max_edges: int = MAX_EDGES,
) -> StateGraph:
    """Build possible one-flag transitions between retained F05 states."""

    if type(space) is not BooleanStateSpace:
        raise ValueError("A BooleanStateSpace is required")

    # Reconstruct a validated plan rather than trusting a possibly altered
    # object or accepting arbitrary externally constructed states.
    plan = BooleanStateSpace(space.flag_ids, max_cases=space.max_cases)

    for budget, ceiling in ((max_nodes, MAX_CASES), (max_edges, MAX_EDGES)):
        if type(budget) is not int or not 0 <= budget <= ceiling:
            raise ValueError("Graph budget is outside the allowed limits")

    if included_state_ids is not None:
        if type(included_state_ids) is not frozenset:
            raise ValueError("Included state IDs must be a frozenset")

    expected_nodes = (
        plan.state_count
        if included_state_ids is None
        else len(included_state_ids)
    )
    if expected_nodes > max_nodes:
        raise ValueError("Graph exceeds the node budget")

    if included_state_ids is not None and any(
        type(state_id) is not str
        or re.fullmatch(r"state-v1-[0-9a-f]{64}", state_id) is None
        for state_id in included_state_ids
    ):
        raise ValueError("Invalid included state identifier")

    flag_count = len(plan.flag_ids)

    # The full hypercube has a known edge count, so reject it before
    # generating nodes when its requested edge budget is insufficient.
    if included_state_ids is None and expected_nodes * flag_count > max_edges:
        raise ValueError("Graph exceeds the edge budget")

    if expected_nodes == 0:
        return StateGraph(
            flag_ids=plan.flag_ids,
            nodes=MappingProxyType({}),
            adjacency=MappingProxyType({}),
        )

    nodes: dict[str, ConfigurationState] = {}
    code_to_id: dict[int, str] = {}

    for state in plan:
        state_id = state.state_id
        if included_state_ids is not None and state_id not in included_state_ids:
            continue

        if state_id in nodes:
            raise ValueError("Duplicate state identifier")

        nodes[state_id] = state

        # Encode booleans as bits for fast internal neighbor lookup.
        # Public identifiers remain the existing F05 fingerprints.
        code = sum(
            int(value) << index
            for index, (_, value) in enumerate(state.assignments)
        )
        code_to_id[code] = state_id

    if len(nodes) != expected_nodes:
        raise ValueError("An included state identifier was not found")

    # Count actual retained edges before allocating transition objects.
    # This also permits disconnected subsets with an edge budget of zero.
    edge_count = sum(
        (code ^ (1 << index)) in code_to_id
        for code in code_to_id
        for index in range(flag_count)
    )
    if edge_count > max_edges:
        raise ValueError("Graph exceeds the edge budget")

    adjacency: dict[str, tuple[StateTransition, ...]] = {}

    for code, source_id in code_to_id.items():
        outgoing: list[StateTransition] = []

        for index, flag_id in enumerate(plan.flag_ids):
            # XOR flips exactly one bit: Hamming distance one.
            # Dictionary lookup skips neighbors excluded from the graph.
            target_id = code_to_id.get(code ^ (1 << index))
            if target_id is None:
                continue

            previous_value = bool(code & (1 << index))
            outgoing.append(StateTransition(
                source_id=source_id,
                target_id=target_id,
                flag_id=flag_id,
                previous_value=previous_value,
                new_value=not previous_value,
            ))

        adjacency[source_id] = tuple(outgoing)

    return StateGraph(
        flag_ids=plan.flag_ids,
        nodes=MappingProxyType(nodes),
        adjacency=MappingProxyType(adjacency),
    )