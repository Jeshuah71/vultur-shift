import { getPlanningSequences } from '../../../api/planning'
import { useAsync, type AsyncState } from '../../../api/useAsync'
import {
  MAX_CANDIDATE_ORDERS,
  MAX_CASES,
  MAX_EDGES,
  MAX_SEQUENCE_LENGTH,
  type ConstraintSet,
  type SequenceGenerationResult,
} from '../../../types/stateSpace'
import { toConstraintSetBody, toSequenceGenerationResult } from './convert'

/**
 * F09 Transition Generator: POST /api/planning/sequences
 * (backend/app/planning_router.py). `initialStateId`/`targetStateId` must
 * already be canonical backend state ids (see stateIdDisplay.ts's
 * isCanonicalBackendStateId) — callers should only mount this hook once both
 * are set and valid, the same "mount only when ready" pattern used
 * elsewhere (e.g. EnvironmentExplorerPage's drill-down sections), rather
 * than building that guard into the hook itself.
 */
export function usePlanningSequences(
  flagIds: readonly number[],
  constraints: ConstraintSet,
  initialStateId: string,
  targetStateId: string,
): AsyncState<SequenceGenerationResult> & { reload: () => void } {
  return useAsync(
    async (signal) => {
      const response = await getPlanningSequences(
        {
          flag_ids: [...flagIds],
          max_cases: MAX_CASES,
          max_nodes: MAX_CASES,
          max_edges: MAX_EDGES,
          constraints: toConstraintSetBody(constraints),
          initial_state_id: initialStateId,
          target_state_id: targetStateId,
          max_sequence_length: MAX_SEQUENCE_LENGTH,
          max_candidate_orders: MAX_CANDIDATE_ORDERS,
        },
        signal,
      )
      return toSequenceGenerationResult(response)
    },
    [flagIds.join(','), JSON.stringify(constraints), initialStateId, targetStateId],
  )
}
