import type {
  CandidateSequence,
  ConfigurationState,
  ConstraintResult,
  ConstraintSet,
  PairInteraction,
  PairwiseResult,
  SequenceGenerationResult,
  StateGraph,
  StateTransition,
} from '../../../types/stateSpace'
import type {
  PlanningCandidateSequenceResponse,
  PlanningConstraintResponse,
  PlanningConstraintSetBody,
  PlanningGraphResponse,
  PlanningPairInteraction,
  PlanningPairwiseResponse,
  PlanningSequenceResponse,
  PlanningStateResponse,
} from '../../../types/planning'

/**
 * Converts the backend's real wire responses (snake_case, see
 * src/types/planning.ts) into the same internal shapes the preview engine
 * produces (src/types/stateSpace.ts), so ConfigurationGraph,
 * NodeDetailsPanel, ConfigurationStateTable, PairwiseCoveragePanel,
 * ConstraintResultSummary and TransitionSequencePanel's shared sequence view
 * all render identically regardless of whether their data came from a
 * POST /api/planning/* call or the local preview — no UI component needs to
 * know which source it's looking at.
 *
 * Canonical ids are used verbatim throughout: a backend state_id/edge_id/
 * sequence_id is never recomputed or reformatted here, satisfying "use
 * canonical identifiers returned by the backend" — this is purely a
 * field-name/shape translation.
 */
export function toConfigurationState(response: PlanningStateResponse): ConfigurationState {
  return {
    stateId: response.state_id,
    assignments: response.assignments,
  }
}

export function toStateGraph(response: PlanningGraphResponse): StateGraph {
  const nodes = new Map<string, ConfigurationState>()
  const adjacency = new Map<string, StateTransition[]>()

  for (const node of response.nodes) {
    nodes.set(node.state_id, toConfigurationState(node))
    adjacency.set(node.state_id, [])
  }

  for (const edge of response.edges) {
    // Preserve direction exactly as returned: source_id's outgoing list,
    // never target_id's — an edge is never treated as bidirectional.
    const outgoing = adjacency.get(edge.source_id)
    if (!outgoing) continue // Defensive only: the backend should never emit an edge whose source isn't in `nodes`.

    outgoing.push({
      edgeId: edge.edge_id,
      sourceId: edge.source_id,
      targetId: edge.target_id,
      flagId: edge.flag_id,
      previousValue: edge.previous_value,
      newValue: edge.new_value,
      status: edge.status,
    })
  }

  return { flagIds: response.flag_ids, nodes, adjacency }
}

/**
 * Outbound: the Constraints tab's declaration (camelCase) into the wire
 * shape every request body that accepts `constraints` expects. An empty
 * rule set converts to `{rules: []}`, which backend/app/planning_router.py
 * treats identically to omitting the field (both mean "unrestricted").
 */
export function toConstraintSetBody(constraints: ConstraintSet): PlanningConstraintSetBody {
  return {
    rules: constraints.rules.map((rule) => ({
      rule_id: rule.ruleId,
      kind: rule.kind,
      conditions: rule.conditions.map((condition) => ({
        flag_id: condition.flagId,
        value: condition.value,
      })),
    })),
  }
}

function toPairInteraction(pair: PlanningPairInteraction): PairInteraction {
  return [pair[0], pair[1]]
}

/** F07: inbound PairwiseResponse -> the same PairwiseResult PairwiseCoveragePanel already renders. */
export function toPairwiseResult(response: PlanningPairwiseResponse): PairwiseResult {
  const coverage = response.coverage
  return {
    selectedStates: response.selected_states.map(toConfigurationState),
    coverage: {
      exhaustiveStateCount: coverage.exhaustive_state_count,
      feasibleStateCount: coverage.feasible_state_count,
      selectedStateCount: coverage.selected_state_count,
      requiredPairs: coverage.required_pairs.map(toPairInteraction),
      coveredPairs: coverage.covered_pairs.map(toPairInteraction),
      uncoveredPairs: coverage.uncovered_pairs.map(toPairInteraction),
      coveragePercentage: coverage.coverage_percentage,
      reductionPercentage: coverage.reduction_percentage,
      feasibleReductionPercentage: coverage.feasible_reduction_percentage,
    },
    algorithm: response.algorithm,
    optimality: response.optimality,
  }
}

/** F08: inbound ConstraintResponse -> the same ConstraintResult ConstraintResultSummary already renders. */
export function toConstraintResult(response: PlanningConstraintResponse): ConstraintResult {
  return {
    evaluations: response.evaluations.map((row) => ({
      state: toConfigurationState(row.state),
      satisfiedConstraints: row.satisfied_constraints,
      violatedConstraints: row.violated_constraints,
      isValid: row.is_valid,
    })),
    feasibleStateIds: new Set(response.feasible_state_ids),
    feasiblePairs: response.feasible_pairs.map(toPairInteraction),
    impossiblePairs: response.impossible_pairs.map(toPairInteraction),
  }
}

function toCandidateSequence(response: PlanningCandidateSequenceResponse): CandidateSequence {
  return {
    initialStateId: response.initial_state_id,
    targetStateId: response.target_state_id,
    stateIds: response.state_ids,
    status: response.status,
    sequenceId: response.sequence_id,
    transitions: response.transitions.map((edge) => ({
      edgeId: edge.edge_id,
      sourceId: edge.source_id,
      targetId: edge.target_id,
      flagId: edge.flag_id,
      previousValue: edge.previous_value,
      newValue: edge.new_value,
      status: edge.status,
    })),
  }
}

/** F09: inbound SequenceResponse -> the same SequenceGenerationResult the sequence view already renders. */
export function toSequenceGenerationResult(response: PlanningSequenceResponse): SequenceGenerationResult {
  return {
    sequences: response.sequences.map(toCandidateSequence),
    candidateOrderCount: response.candidate_order_count,
    blockedOrderCount: response.blocked_order_count,
    status: response.status,
  }
}
