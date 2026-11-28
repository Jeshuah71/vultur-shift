import { MAX_EDGES, type StateGraph, type StateTransition } from '../../../types/stateSpace'
import { generatePreviewStates, StateSpaceValidationError } from './stateGeneration'

/**
 * Client-side preview mirror of F06 (backend/app/graph_models.py,
 * backend/app/state_graph.py): one-flag-flip directed edges between
 * generated states. See stateGeneration.ts for why this is a preview, not a
 * reference implementation.
 */
export function buildPreviewGraph(
  flagIds: readonly number[],
  includedStateIds?: ReadonlySet<string>,
): StateGraph {
  const sortedIds = [...flagIds].sort((a, b) => a - b)
  const allStates = generatePreviewStates(sortedIds)

  const retained = includedStateIds
    ? allStates.filter((state) => includedStateIds.has(state.stateId))
    : allStates

  const nodes = new Map(retained.map((state) => [state.stateId, state]))

  // Mirrors backend/app/state_graph.py exactly: the full hypercube's edge
  // count is known in closed form (every neighbor exists), so that case can
  // be rejected before building anything. For a constrained subset, a
  // missing neighbor is common and the true edge count can be far below
  // retained*flagCount — checking the upper-bound estimate there would
  // reject graphs the backend would actually accept. Those are checked by
  // their real count after building adjacency, below.
  if (!includedStateIds) {
    const expectedEdges = retained.length * sortedIds.length
    if (expectedEdges > MAX_EDGES) {
      throw new StateSpaceValidationError(`Graph exceeds the edge budget (max ${MAX_EDGES})`)
    }
  }

  // Encode each state's assignments as a bit pattern for O(1) neighbor
  // lookup, the same technique the backend uses (XOR flips one bit).
  const codeToId = new Map<number, string>()
  for (const state of retained) {
    let code = 0
    state.assignments.forEach(([, value], index) => {
      if (value) code |= 1 << index
    })
    codeToId.set(code, state.stateId)
  }

  const adjacency = new Map<string, StateTransition[]>()
  for (const [code, sourceId] of codeToId) {
    const outgoing: StateTransition[] = []
    sortedIds.forEach((flagId, index) => {
      const neighborCode = code ^ (1 << index)
      const targetId = codeToId.get(neighborCode)
      if (targetId === undefined) return

      const previousValue = ((code >> index) & 1) === 1
      outgoing.push({
        edgeId: `${sourceId}->${targetId}`,
        sourceId,
        targetId,
        flagId,
        previousValue,
        newValue: !previousValue,
        status: 'possible',
      })
    })
    adjacency.set(sourceId, outgoing)
  }

  const actualEdgeCount = [...adjacency.values()].reduce((sum, outgoing) => sum + outgoing.length, 0)
  if (actualEdgeCount > MAX_EDGES) {
    throw new StateSpaceValidationError(`Graph exceeds the edge budget (max ${MAX_EDGES})`)
  }

  return { flagIds: sortedIds, nodes, adjacency }
}
