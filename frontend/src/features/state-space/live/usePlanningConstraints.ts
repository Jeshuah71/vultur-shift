import { getPlanningConstraints } from '../../../api/planning'
import { useAsync, type AsyncState } from '../../../api/useAsync'
import { MAX_CASES, type ConstraintResult, type ConstraintSet } from '../../../types/stateSpace'
import { toConstraintSetBody, toConstraintResult } from './convert'

/** F08 Constraint Engine: POST /api/planning/constraints (backend/app/planning_router.py). */
export function usePlanningConstraints(
  flagIds: readonly number[],
  constraints: ConstraintSet,
): AsyncState<ConstraintResult> & { reload: () => void } {
  return useAsync(
    async (signal) => {
      const response = await getPlanningConstraints(
        { flag_ids: [...flagIds], max_cases: MAX_CASES, constraints: toConstraintSetBody(constraints) },
        signal,
      )
      return toConstraintResult(response)
    },
    [flagIds.join(','), JSON.stringify(constraints)],
  )
}
