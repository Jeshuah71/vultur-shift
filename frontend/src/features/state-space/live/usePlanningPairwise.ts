import { getPlanningPairwise } from '../../../api/planning'
import { useAsync, type AsyncState } from '../../../api/useAsync'
import { MAX_CASES, type ConstraintSet, type PairwiseResult } from '../../../types/stateSpace'
import { toConstraintSetBody, toPairwiseResult } from './convert'

/** F07 Pairwise Generator: POST /api/planning/pairwise (backend/app/planning_router.py). */
export function usePlanningPairwise(
  flagIds: readonly number[],
  constraints: ConstraintSet,
): AsyncState<PairwiseResult> & { reload: () => void } {
  return useAsync(
    async (signal) => {
      const response = await getPlanningPairwise(
        {
          flag_ids: [...flagIds],
          max_cases: MAX_CASES,
          max_selected_states: MAX_CASES,
          constraints: toConstraintSetBody(constraints),
        },
        signal,
      )
      return toPairwiseResult(response)
    },
    [flagIds.join(','), JSON.stringify(constraints)],
  )
}
