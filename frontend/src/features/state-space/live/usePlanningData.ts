import { getPlanningGraph, getPlanningStates } from '../../../api/planning'
import { useAsync, type AsyncState } from '../../../api/useAsync'
import { MAX_CASES, MAX_EDGES, type ConstraintSet, type StateGraph } from '../../../types/stateSpace'
import { toConstraintSetBody, toStateGraph } from './convert'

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
 * selection and constraint declaration. Both requests share one
 * AbortSignal; useAsync aborts it whenever `flagIds`/`constraints` changes
 * again before a response arrives or the component unmounts, so a
 * superseded selection never has its (possibly contradictory) results
 * applied to the UI.
 *
 * `constraints` is forwarded to /graph (not /states — F05 state generation
 * has no notion of constraints, only F06 graph construction does) so the
 * live graph is filtered exactly the same way the Constraints tab's preview
 * graph already is — "ensure graph, pairwise and sequence requests share
 * the same constraint declarations."
 *
 * Budgets are passed explicitly at their documented hard ceilings
 * (MAX_CASES/MAX_EDGES from stateSpace.ts, which mirror the backend's own
 * state_generator.py/state_graph.py constants) rather than omitted — the
 * selector already caps the user at MAX_FLAGS flags, so these requests never
 * actually need less than the ceiling, but passing them explicitly keeps the
 * request body self-documenting.
 */
export function usePlanningData(
  flagIds: readonly number[],
  constraints: ConstraintSet,
): AsyncState<LivePlanningData> & { reload: () => void } {
  return useAsync(
    async (signal) => {
      const constraintsBody = toConstraintSetBody(constraints)
      const statesBody = { flag_ids: [...flagIds], max_cases: MAX_CASES }
      const [statesResponse, graphResponse] = await Promise.all([
        getPlanningStates(statesBody, signal),
        getPlanningGraph(
          { ...statesBody, max_nodes: MAX_CASES, max_edges: MAX_EDGES, constraints: constraintsBody },
          signal,
        ),
      ])

      return {
        stateCount: statesResponse.state_count,
        graph: toStateGraph(graphResponse),
        nodeCount: graphResponse.node_count,
        edgeCount: graphResponse.edge_count,
      }
    },
    [flagIds.join(','), JSON.stringify(constraints)],
  )
}
