import { getPlanningGraph, getPlanningStates } from '../../../api/planning'
import { useAsync, type AsyncState } from '../../../api/useAsync'
import { MAX_CASES, MAX_EDGES, type StateGraph } from '../../../types/stateSpace'
import { toStateGraph } from './convert'

export interface LivePlanningData {
  /** From POST /api/planning/states — the authoritative F05 count for this selection. */
  stateCount: number
  /** From POST /api/planning/graph, converted to the shared internal shape. */
  graph: StateGraph
  nodeCount: number
  edgeCount: number
}

/**
 * Calls the two real, implemented planning endpoints
 * (backend/app/planning_router.py) in parallel for the current flag
 * selection. Both requests share one AbortSignal; useAsync aborts it
 * whenever `flagIds` changes again before a response arrives or the
 * component unmounts, so a superseded selection never has its (possibly
 * contradictory) results applied to the UI.
 *
 * Budgets are passed explicitly at their documented hard ceilings
 * (MAX_CASES/MAX_EDGES from stateSpace.ts, which mirror the backend's own
 * state_generator.py/state_graph.py constants) rather than omitted — the
 * selector already caps the user at MAX_FLAGS flags, so these requests never
 * actually need less than the ceiling, but passing them explicitly keeps the
 * request body self-documenting and matches the example payloads this
 * integration was specified against.
 */
export function usePlanningData(
  flagIds: readonly number[],
): AsyncState<LivePlanningData> & { reload: () => void } {
  return useAsync(
    async (signal) => {
      const body = { flag_ids: [...flagIds], max_cases: MAX_CASES }
      const [statesResponse, graphResponse] = await Promise.all([
        getPlanningStates(body, signal),
        getPlanningGraph({ ...body, max_nodes: MAX_CASES, max_edges: MAX_EDGES }, signal),
      ])

      return {
        stateCount: statesResponse.state_count,
        graph: toStateGraph(graphResponse),
        nodeCount: graphResponse.node_count,
        edgeCount: graphResponse.edge_count,
      }
    },
    [flagIds.join(',')],
  )
}
