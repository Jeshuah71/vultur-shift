"""Observed directed-edge coverage, never inferred from generated candidates."""

from typing import Literal

from app.experiment_models import ExperimentRecord
from app.graph_models import StateGraph
from app.scenario_configuration import ScenarioModel
from app.state_generator import BooleanStateSpace
from app.state_graph import build_state_graph

MAX_COVERAGE_EXPERIMENTS = 1024


class TransitionCoverage(ScenarioModel):
    denominator: int
    possible_edge_ids: tuple[str, ...]
    attempted_edge_ids: tuple[str, ...]
    confirmed_edge_ids: tuple[str, ...]
    passed_edge_ids: tuple[str, ...]
    failed_edge_ids: tuple[str, ...]
    uncertain_edge_ids: tuple[str, ...]
    untested_edge_ids: tuple[str, ...]
    confirmed_percentage: float | None
    attempted_percentage: float | None
    experiment_count: int
    attribution: Literal["explicit_downstream_checkpoint_not_edge_causation"] = (
        "explicit_downstream_checkpoint_not_edge_causation"
    )


def summarize_transition_coverage(
    graph: StateGraph,
    records: tuple[ExperimentRecord, ...],
) -> TransitionCoverage:
    """Aggregate sets of actual evidence with the exact supplied graph denominator.

    An edge may appear in both passed and failed contexts. Confirmation means
    observed effective configuration, not business success. Only explicit
    downstream checkpoint labels contribute passed/failed experimental evidence.
    """

    if type(graph) is not StateGraph or type(records) is not tuple:
        raise ValueError("A canonical graph and bounded record tuple are required")
    if len(records) > MAX_COVERAGE_EXPERIMENTS:
        raise ValueError("Coverage experiment budget exceeded")
    canonical = build_state_graph(
        BooleanStateSpace(graph.flag_ids), included_state_ids=frozenset(graph.nodes)
    )
    supplied = {edge.edge_id: edge for edge in graph.iter_edges()}
    possible = {edge.edge_id: edge for edge in canonical.iter_edges()}
    if (
        supplied != possible
        or graph.flag_ids != canonical.flag_ids
        or dict(graph.nodes) != dict(canonical.nodes)
        or dict(graph.adjacency) != dict(canonical.adjacency)
    ):
        raise ValueError("Coverage graph is not canonical")

    selected = tuple(ExperimentRecord.model_validate(record) for record in records)
    if len({record.experiment_id for record in selected}) != len(selected):
        raise ValueError("Coverage experiment identities must be unique")
    if any(record.flag_ids != canonical.flag_ids for record in selected):
        raise ValueError("Coverage experiment selection does not match graph")
    if selected and any(
        (
            record.scope_fingerprint,
            record.target_id,
            record.cohort,
            record.mode,
            record.identity_fingerprint,
        )
        != (
            selected[0].scope_fingerprint,
            selected[0].target_id,
            selected[0].cohort,
            selected[0].mode,
            selected[0].identity_fingerprint,
        )
        for record in selected
    ):
        raise ValueError("Coverage requires one target/scope/cohort context")

    attempted: set[str] = set()
    confirmed: set[str] = set()
    passed: set[str] = set()
    failed: set[str] = set()
    uncertain: set[str] = set()
    for record in selected:
        for item in record.transitions:
            edge = possible.get(item.edge_id)
            if edge is None or (item.flag_id, item.previous_value, item.new_value) != (
                edge.flag_id,
                edge.previous_value,
                edge.new_value,
            ):
                raise ValueError("Recorded transition is not in coverage graph")
            attempted.add(item.edge_id)
            if item.status == "confirmed":
                confirmed.add(item.edge_id)
                if item.observation == "passed":
                    if (
                        not record.invariants
                        or not record.workload_completed
                        or not record.program_completed
                        or any(
                            result.outcome != "passed" for result in record.invariants
                        )
                        or any(
                            result.status != "completed"
                            for result in record.http_results
                        )
                    ):
                        raise ValueError(
                            "Passed checkpoint lacks passing invariant evidence"
                        )
                    passed.add(item.edge_id)
                elif item.observation == "failed":
                    if not any(
                        result.outcome == "violated" for result in record.invariants
                    ) and not any(
                        result.status == "assertion_failed"
                        for result in record.http_results
                    ):
                        raise ValueError("Failed checkpoint lacks failure evidence")
                    failed.add(item.edge_id)
            else:
                # Attempt recorded before dispatch is unresolved until readback;
                # do not silently classify interrupted attempts as no effect.
                uncertain.add(item.edge_id)
    denominator = len(possible)
    return TransitionCoverage(
        denominator=denominator,
        possible_edge_ids=tuple(sorted(possible)),
        attempted_edge_ids=tuple(sorted(attempted)),
        confirmed_edge_ids=tuple(sorted(confirmed)),
        passed_edge_ids=tuple(sorted(passed)),
        failed_edge_ids=tuple(sorted(failed)),
        uncertain_edge_ids=tuple(sorted(uncertain)),
        untested_edge_ids=tuple(sorted(set(possible) - attempted)),
        confirmed_percentage=100.0 * len(confirmed) / denominator
        if denominator
        else None,
        attempted_percentage=100.0 * len(attempted) / denominator
        if denominator
        else None,
        experiment_count=len(selected),
    )
