import type { ConfigurationState, StateGraph, StateTransition } from '../../../types/stateSpace'
import type { PlanningGraphResponse, PlanningStateResponse } from '../../../types/planning'

/**
 * Converts the backend's real wire response (snake_case, see
 * src/types/planning.ts) into the same internal shapes the preview engine
 * produces (src/types/stateSpace.ts), so ConfigurationGraph,
 * NodeDetailsPanel and ConfigurationStateTable render identically regardless
 * of whether their data came from POST /api/planning/graph or the local
 * preview — no UI component needs to know which source it's looking at.
 *
 * Canonical ids are used verbatim: a backend state_id/edge_id is never
 * recomputed or reformatted here, satisfying "use canonical identifiers
 * returned by the backend" — this is purely a field-name/shape translation.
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
