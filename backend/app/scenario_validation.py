"""Validate complete scenario declarations without network or execution."""

from dataclasses import dataclass

from app.graph_models import StateTransition
from app.scenario_http import HttpOperation
from app.scenario_identities import IdentityEvaluation
from app.scenario_invariant_validation import validate_invariant_references
from app.scenario_models import ScenarioDefinition
from app.scenario_steps import ConfigurationStep
from app.sequence_models import CandidateSequence
from app.state_generator import BooleanStateSpace, ConfigurationState
from app.state_graph import build_state_graph
from app.target_registry import TargetRegistry, TargetRegistryError

# Initial workload policy supports the existing Bank Sandbox only.
# This is server-owned policy, not a list supplied by scenario input.
BANK_WORKLOAD_OPERATIONS: frozenset[tuple[str, str]] = frozenset({
    ("GET", "/health"),
    ("POST", "/transactions"),
    ("POST", "/settle"),
})


@dataclass(frozen=True, slots=True)
class ScenarioValidationResult:
    """Validated declaration and planning data, never an execution token."""

    scenario: ScenarioDefinition
    configuration_sequence: CandidateSequence
    final_configuration: ConfigurationState


def validate_scenario(
    declaration: ScenarioDefinition,
    registry: TargetRegistry,
) -> ScenarioValidationResult:
    """Revalidate structure, references, target binding and ordered changes."""

    # Revalidate even model instances: model_copy/model_construct can bypass
    # normal validation. Internal conversion helpers are not trust boundaries.
    scenario = ScenarioDefinition.model_validate(declaration)

    try:
        registered = registry.get(scenario.target.target_id)
    except TargetRegistryError:
        raise ValueError("Scenario target is not registered") from None

    if registered.registration != scenario.target.registration:
        raise ValueError("Scenario target does not match its registration")

    registration = registered.registration
    if registration.reset.path == registration.observation.path:
        raise ValueError("Reset and observation paths must be distinct")

    cohorts = {
        identity.cohort_id for identity in scenario.identities.identities
    }

    for invariant in scenario.invariants:
        context = invariant.evaluation
        if isinstance(context, IdentityEvaluation):
            if context.cohort_id not in cohorts:
                raise ValueError("Invariant references an undeclared cohort")

    initial = scenario.baseline.configuration.to_state()
    current_values = dict(initial.assignments)

    # Reuse F05/F06 validation, fingerprints and canonical graph edges.
    # Building the graph stays within existing 10-flag/1024-state ceilings.
    space = BooleanStateSpace(tuple(current_values))
    graph = build_state_graph(space)
    current = graph.nodes[initial.state_id]
    transitions: list[StateTransition] = []
    verification_count = 0

    for step in scenario.program.steps:
        if isinstance(step, ConfigurationStep):
            change = step.change

            if change.flag_id not in current_values:
                raise ValueError("Transition references an undeclared flag")
            if current_values[change.flag_id] is not change.previous_value:
                raise ValueError("Transition previous value breaks continuity")

            # Find the existing directed one-flag edge. No update is sent.
            edge = next(
                (
                    candidate
                    for candidate in graph.adjacency[current.state_id]
                    if candidate.flag_id == change.flag_id
                    and candidate.new_value is change.new_value
                ),
                None,
            )
            if edge is None:
                raise ValueError("Transition has no matching Boolean graph edge")

            transitions.append(edge)
            current_values[change.flag_id] = change.new_value
            current = graph.nodes[edge.target_id]
            continue

        # Structural validation guarantees this union member is HTTP.
        if not isinstance(step, HttpOperation):
            raise ValueError("Unknown scenario step")

        context = step.evaluation
        if isinstance(context, IdentityEvaluation):
            if context.cohort_id not in cohorts:
                raise ValueError("Operation references an undeclared cohort")

        # Reset occurs only at the declared baseline boundary. Mock /flags
        # cannot be used to bypass explicit configuration-transition steps.
        if step.path in {registration.reset.path, "/flags"}:
            raise ValueError("Operation bypasses a scenario control boundary")

        operation = (step.method, step.path)
        observation = ("GET", registration.observation.path)
        if (
            operation != observation
            and operation not in BANK_WORKLOAD_OPERATIONS
        ):
            raise ValueError("HTTP operation is outside the Bank workload policy")

        if step.purpose == "verification":
            verification_count += 1

    if verification_count == 0:
        raise ValueError("Scenario requires a verification HTTP operation")

    validate_invariant_references(scenario)

    # CandidateSequence preserves configuration-change order using existing
    # graph edges. HTTP interleaving remains in scenario.program.steps.
    sequence = CandidateSequence(
        initial_state_id=initial.state_id,
        transitions=tuple(transitions),
    )
    return ScenarioValidationResult(
        scenario=scenario,
        configuration_sequence=sequence,
        final_configuration=current,
    )

    # Validation is not authorization or experimentally verified safety.
    # The future executor must independently enforce F29-F32 at use time.
    # Identity declarations do not establish cohort-safe sandbox execution.
    
    